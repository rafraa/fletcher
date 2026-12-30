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
import math
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field, fields
from pathlib import Path

import mido
import numpy as np
from fletcher.pattern import MOST_BARS, STEPS_PER_BAR, Hit, Pattern, Voice

from fletcher_training.triplets import CLEARLY_TRIPLET, triplet_score

SPLITS = ("train", "validation")
SEALED = "test"
TRIPLET = "triplet grid"
LENGTHS = range(1, MOST_BARS + 1)
STEPS_PER_BEAT = STEPS_PER_BAR // 4
# Two hits of one voice closer than this are one strike heard twice, for example by the head and
# the rim. The gaps in real flams are longer: half of all repeated hits are over 49 ms apart.
DOUBLE_HIT = 0.015  # seconds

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
class PlayedHit:
    """A hit at its place in the whole performance, in steps, with microtiming included."""

    at: float
    voice: Voice
    velocity: int

    @property
    def step(self) -> int:
        """The nearest step. Exactly halfway counts as early for the next one."""
        return math.floor(self.at + 0.5)


@dataclass
class Performance:
    performance: str
    split: str
    style: str
    first_bar: int = 0
    """The first full bar, counted from 1, or 0 if there is none or the music wasn't opened."""
    bars: int = 0
    triplet_score: float | None = None
    left_out: str = ""
    """Why it isn't used, or empty if it is."""
    double_hits_merged: int = 0
    hits: list[PlayedHit] = field(default_factory=list, repr=False)


COLUMNS = [column.name for column in fields(Performance) if column.name != "hits"]


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Turn the Groove MIDI Dataset into patterns.")
    parser.add_argument("dataset", type=Path, help="the folder with info.csv")
    parser.add_argument("output", type=Path, help="where to write the patterns")
    options = parser.parse_args(arguments)
    if not (options.dataset / "info.csv").exists():
        parser.error(f"there is no info.csv in {options.dataset}")
    print(json.dumps(prepare(options.dataset, options.output), indent=2))


def prepare(dataset: Path, output: Path) -> dict:
    with open(dataset / "info.csv", newline="", encoding="utf-8") as file:
        rows = sorted(csv.DictReader(file), key=lambda row: row["id"])
    output.mkdir(parents=True, exist_ok=True)

    report, performances = {}, []
    seen: set[tuple[PlayedHit, ...]] = set()
    for split in SPLITS:
        opened, lengths = [], Counter()
        with open(output / f"{split}.jsonl", "w", newline="\n", encoding="utf-8") as file:
            for row in rows:
                if row["split"] != split:
                    continue
                performance = _open(dataset, row, seen)
                opened.append(performance)
                if performance.left_out:
                    continue
                for first_bar, pattern in _cut(performance, float(row["bpm"])):
                    lengths[pattern.bars] += 1
                    line = {
                        "performance": performance.performance,
                        "first_bar": first_bar,
                        "style": performance.style,
                        "pattern": pattern.model_dump(),
                    }
                    file.write(json.dumps(line, separators=(",", ":")) + "\n")
        report[split] = _count(opened, lengths)
        performances += opened
    sealed = sum(row["split"] == SEALED for row in rows)
    report[SEALED] = {"performances": sealed, "sealed": True}

    with open(output / "performances.csv", "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, COLUMNS, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(vars(performance) for performance in performances)
    with open(output / "report.json", "w", newline="\n", encoding="utf-8") as file:
        file.write(json.dumps(report, indent=2) + "\n")
    return report


def _count(opened: list[Performance], lengths: Counter) -> dict:
    used = [performance for performance in opened if not performance.left_out]
    left_out = Counter(performance.left_out for performance in opened if performance.left_out)
    return {
        "performances": len(opened),
        "used": len(used),
        "left_out": dict(sorted(left_out.items())),
        "triplet_bars": sum(p.bars for p in opened if p.left_out == TRIPLET),
        "bars": sum(performance.bars for performance in used),
        "double_hits_merged": sum(performance.double_hits_merged for performance in used),
        "patterns": {str(length): lengths[length] for length in LENGTHS},
    }


def _open(dataset: Path, row: dict, seen: set[tuple[PlayedHit, ...]]) -> Performance:
    """Read a performance and decide whether it is used. `seen` holds the music used so far."""
    performance = Performance(row["id"], row["split"], row["style"])
    if row["time_signature"] != "4-4":
        performance.left_out = "not in 4/4"
        return performance
    if row["beat_type"] != "beat":
        performance.left_out = "fill"
        return performance

    played = _read(dataset / row["midi_filename"])
    hits = _merge_double_hits(played, DOUBLE_HIT / (60 / float(row["bpm"]) / STEPS_PER_BEAT))
    performance.hits = hits
    performance.double_hits_merged = len(played) - len(hits)
    performance.first_bar, performance.bars = _full_bars(hits)
    if not performance.bars:
        performance.left_out = "no full bar"
        return performance
    phases = np.array([hit.at % STEPS_PER_BEAT / STEPS_PER_BEAT for hit in hits])
    performance.triplet_score = round(triplet_score(phases), 3)
    if performance.triplet_score > CLEARLY_TRIPLET:
        performance.left_out = TRIPLET
    elif tuple(hits) in seen:
        performance.left_out = "copy of another"
    else:
        seen.add(tuple(hits))
    return performance


def _read(path: Path) -> list[PlayedHit]:
    midi = mido.MidiFile(path)
    ticks_per_step = midi.ticks_per_beat / STEPS_PER_BEAT
    now, hits = 0, []
    for message in mido.merge_tracks(midi.tracks):
        now += message.time
        if message.type != "note_on" or message.velocity == 0:
            continue
        if message.note not in VOICES:
            raise ValueError(f"{path.as_posix()} has a note that isn't on the kit: {message.note}")
        hits.append(PlayedHit(now / ticks_per_step, VOICES[message.note], message.velocity))
    return sorted(hits, key=lambda hit: (hit.at, hit.voice, hit.velocity))


def _merge_double_hits(hits: list[PlayedHit], closest: float) -> list[PlayedHit]:
    """Keep the louder of two hits of one voice that are less than `closest` steps apart."""
    merged: list[PlayedHit] = []
    last: dict[Voice, int] = {}
    for hit in hits:
        index = last.get(hit.voice)
        if index is not None and hit.at - merged[index].at < closest:
            if hit.velocity > merged[index].velocity:
                merged[index] = hit
        else:
            last[hit.voice] = len(merged)
            merged.append(hit)
    return sorted(merged, key=lambda hit: (hit.at, hit.voice, hit.velocity))


def _full_bars(hits: list[PlayedHit]) -> tuple[int, int]:
    """The first full bar, counted from 1, and how many bars there are up to the last full one.

    Many performances start with a pickup or stop on a final hit. The first and last bars are full
    if something is played on both their first and their last beat.
    """
    beats: dict[int, set[int]] = {}
    for hit in hits:
        bar, step = divmod(hit.step, STEPS_PER_BAR)
        beats.setdefault(bar, set()).add(step // STEPS_PER_BEAT)
    full = [bar for bar, played in beats.items() if {0, 3} <= played]
    return (min(full) + 1, max(full) - min(full) + 1) if full else (0, 0)


def _cut(performance: Performance, tempo: float) -> Iterator[tuple[int, Pattern]]:
    """Yield (first bar, counted from 1; pattern). Patterns with an empty bar are skipped."""
    start = performance.first_bar - 1
    by_bar: list[list[PlayedHit]] = [[] for _ in range(performance.bars)]
    for hit in performance.hits:
        bar = hit.step // STEPS_PER_BAR - start
        if 0 <= bar < performance.bars:
            by_bar[bar].append(hit)
    for length in LENGTHS:
        for first in range(0, performance.bars - length + 1, length):
            chosen = by_bar[first : first + length]
            if not all(chosen):
                continue
            hits = tuple(
                Hit(
                    voice=hit.voice,
                    step=hit.step - (start + first) * STEPS_PER_BAR,
                    microtiming=round(hit.at - hit.step, 4),
                    velocity=hit.velocity,
                )
                for bar in chosen
                for hit in bar
            )
            yield start + first + 1, Pattern(tempo=tempo, bars=length, hits=hits)


if __name__ == "__main__":
    main()
