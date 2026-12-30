"""Turn the Groove MIDI Dataset into patterns.

    python -m fletcher_training.prepare_patterns data/groove/groove data/patterns

Writes, to the second folder:

- train.jsonl and validation.jsonl: one pattern per line, with the performance it comes from.
- performances.csv: every performance looked at, and why it was left out if it was.
- report.json: the counts.

Each performance is cut once for every length from 1 to 8 bars. Patterns of one length never
overlap, but the same bar is in patterns of different lengths, so choose lengths when sampling.
The test split is sealed: it is counted, and its music is never opened.
"""

import argparse
import csv
import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import mido
import numpy as np
from fletcher.pattern import MOST_BARS, STEPS_PER_BAR, Hit, Pattern, Voice

from fletcher_training.feel import CLEARLY_TRIPLET, triplet_score

SPLITS = ("train", "validation")
SEALED = "test"
LENGTHS = range(1, MOST_BARS + 1)
STEPS_PER_BEAT = STEPS_PER_BAR // 4

# The dataset's drum notes, including rims, edges and the hi-hat pedal.
_NOTES: dict[Voice, tuple[int, ...]] = {
    "kick": (36,),
    "snare": (37, 38, 40),
    "closed hi-hat": (22, 42, 44),
    "open hi-hat": (26, 46),
    "low tom": (43, 58),
    "mid tom": (45, 47),
    "high tom": (48, 50),
    "crash": (49, 52, 55, 57),
    "ride": (51, 53, 59),
}
VOICES = {note: voice for voice, notes in _NOTES.items() for note in notes}


@dataclass(frozen=True)
class Strike:
    """A hit at its place in the whole performance, in steps, with microtiming included."""

    at: float
    voice: Voice
    velocity: int


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Turn the Groove MIDI Dataset into patterns.")
    parser.add_argument("dataset", type=Path, help="the folder with info.csv")
    parser.add_argument("output", type=Path, help="where to write the patterns")
    options = parser.parse_args(arguments)
    if not (options.dataset / "info.csv").exists():
        parser.error(f"there is no info.csv in {options.dataset}")

    report = prepare(options.dataset, options.output)
    print(json.dumps(report, indent=2))


def prepare(dataset: Path, output: Path) -> dict:
    with open(dataset / "info.csv", newline="", encoding="utf-8") as file:
        rows = sorted(csv.DictReader(file), key=lambda row: row["id"])
    output.mkdir(parents=True, exist_ok=True)

    report = {}
    performances = []
    for split in SPLITS:
        chosen = [row for row in rows if row["split"] == split]
        left_out, lengths, used_bars = Counter(), Counter(), 0
        with open(output / f"{split}.jsonl", "w", newline="\n", encoding="utf-8") as file:
            for row in chosen:
                strikes, score, reason = _look_at(dataset, row)
                bars = 0 if reason else _full_bars(strikes)
                performances.append(
                    {
                        "performance": row["id"],
                        "split": split,
                        "style": row["style"],
                        "bars": bars,
                        "triplet_score": "" if score is None else f"{score:.3f}",
                        "left_out": reason,
                    }
                )
                if reason:
                    left_out[reason] += 1
                    continue
                used_bars += bars
                for first_bar, pattern in _cut(strikes, bars, float(row["bpm"])):
                    lengths[pattern.bars] += 1
                    line = {
                        "performance": row["id"],
                        "first_bar": first_bar,
                        "style": row["style"],
                        "pattern": pattern.model_dump(),
                    }
                    file.write(json.dumps(line, separators=(",", ":")) + "\n")
        report[split] = {
            "performances": len(chosen),
            "used": len(chosen) - left_out.total(),
            "left out": dict(sorted(left_out.items())),
            "bars": used_bars,
            "patterns": {str(length): lengths[length] for length in LENGTHS},
        }
    report[SEALED] = {
        "performances": sum(row["split"] == SEALED for row in rows),
        "sealed": True,
    }

    with open(output / "performances.csv", "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(
            file,
            ["performance", "split", "style", "bars", "triplet_score", "left_out"],
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(performances)
    with open(output / "report.json", "w", newline="\n", encoding="utf-8") as file:
        file.write(json.dumps(report, indent=2) + "\n")
    return report


def _look_at(dataset: Path, row: dict) -> tuple[list[Strike], float | None, str]:
    """The strikes, the triplet score, and why the performance is left out, or an empty string."""
    if row["time_signature"] != "4-4":
        return [], None, "not in 4/4"
    if row["beat_type"] != "beat":
        return [], None, "fill"
    strikes = _read(dataset / row["midi_filename"])
    if _full_bars(strikes) == 0:
        return strikes, None, "no full bar"
    score = triplet_score(np.array([s.at % STEPS_PER_BEAT / STEPS_PER_BEAT for s in strikes]))
    return strikes, score, "triplet feel" if score > CLEARLY_TRIPLET else ""


def _read(path: Path) -> list[Strike]:
    midi = mido.MidiFile(path)
    ticks_per_step = midi.ticks_per_beat / STEPS_PER_BEAT
    now, strikes = 0, []
    for message in mido.merge_tracks(midi.tracks):
        now += message.time
        if message.type == "note_on" and message.velocity > 0:
            strikes.append(Strike(now / ticks_per_step, VOICES[message.note], message.velocity))
    return sorted(strikes, key=lambda strike: (strike.at, strike.voice))


def _step(strike: Strike) -> int:
    """The nearest step. Exactly halfway counts as early for the next one."""
    return int(np.floor(strike.at + 0.5))


def _full_bars(strikes: list[Strike]) -> int:
    """How many bars were played to their last beat. Most performances stop on a final hit."""
    if not strikes:
        return 0
    bars, step = divmod(max(_step(strike) for strike in strikes), STEPS_PER_BAR)
    return bars + (step >= STEPS_PER_BAR - STEPS_PER_BEAT)


def _cut(strikes: list[Strike], bars: int, tempo: float):
    """Yield (first bar, counted from 1; pattern). Patterns with an empty bar are skipped."""
    by_bar: list[list[Strike]] = [[] for _ in range(bars)]
    for strike in strikes:
        bar = _step(strike) // STEPS_PER_BAR
        if bar < bars:
            by_bar[bar].append(strike)
    for length in LENGTHS:
        for first in range(0, bars - length + 1, length):
            chosen = by_bar[first : first + length]
            if not all(chosen):
                continue
            hits = tuple(
                Hit(
                    voice=strike.voice,
                    step=_step(strike) - first * STEPS_PER_BAR,
                    microtiming=round(strike.at - _step(strike), 4),
                    velocity=strike.velocity,
                )
                for bar in chosen
                for strike in bar
            )
            yield first + 1, Pattern(tempo=tempo, bars=length, hits=hits)


if __name__ == "__main__":
    main()
