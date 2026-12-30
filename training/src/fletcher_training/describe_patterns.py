"""Measure every pattern and write a simple description of it.

    python -m fletcher_training.describe_patterns data/patterns data/described

Each line of the output is the pattern with its measurements, the facts they back up, and a
sentence built from those facts and nothing else.
"""

import argparse
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from fletcher.measure import PARTS, Limits, load_limits, measure, words

from fletcher_training.dataset import read_patterns

SPLITS = ("train", "validation")

# How people say the dataset's styles. A style is "primary" or "primary/secondary".
PRIMARY = {
    "afrocuban": "Afro-Cuban",
    "hiphop": "hip-hop",
    "middleeastern": "Middle Eastern",
    "neworleans": "New Orleans",
}
# Secondary styles that change what the music is called. Others, such as "fast", are left out.
SECONDARY = {
    "afrocuban/calypso": "calypso",
    "afrocuban/rhumba": "rumba",
    "dance/breakbeat": "breakbeat",
    "dance/disco": "disco",
    "funk/latin": "Latin funk",
    "funk/rock": "funk rock",
    "jazz/funk": "jazz funk",
    "jazz/fusion": "jazz fusion",
    "jazz/klezmer": "klezmer",
    "jazz/march": "jazz march",
    "jazz/swing": "swing jazz",
    "latin/bomba": "bomba",
    "latin/brazilian": "Brazilian",
    "latin/brazilian-baiao": "baião",
    "latin/brazilian-bossa": "bossa nova",
    "latin/brazilian-frevo": "frevo",
    "latin/brazilian-ijexa": "ijexá",
    "latin/brazilian-maracatu": "maracatu",
    "latin/brazilian-samba": "samba",
    "latin/brazilian-sambareggae": "samba reggae",
    "latin/brazilian-songo": "songo",
    "latin/dominican-merengue": "merengue",
    "latin/merengue": "merengue",
    "latin/reggaeton": "reggaeton",
    "latin/samba": "samba",
    "latin/venezuelan-sangueo": "sangueo",
    "neworleans/funk": "New Orleans funk",
    "neworleans/secondline": "New Orleans second line",
    "rock/folk": "folk rock",
    "rock/halftime": "half-time rock",
    "rock/indie": "indie rock",
    "rock/prog": "prog rock",
    "rock/shuffle": "rock shuffle",
    "soul/motown": "Motown",
}


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Measure and describe every pattern.")
    parser.add_argument("patterns", type=Path, help="the folder with train.jsonl")
    parser.add_argument("output", type=Path, help="where to write the described patterns")
    parser.add_argument("--limits", type=Path, help="another limits file, instead of Fletcher's")
    options = parser.parse_args(arguments)
    limits = load_limits(options.limits) if options.limits else load_limits()

    options.output.mkdir(parents=True, exist_ok=True)
    sources = [options.patterns / f"{split}.jsonl" for split in SPLITS]
    results = [options.output / f"{split}.jsonl" for split in SPLITS]
    with ProcessPoolExecutor(len(SPLITS)) as pool:
        counts = pool.map(_describe_file, sources, results, [limits] * len(SPLITS))
        report = dict(zip(SPLITS, counts, strict=True))
    text = json.dumps(report, indent=2)
    (options.output / "report.json").write_text(text + "\n", encoding="utf-8", newline="\n")
    print(text)


def _describe_file(source: Path, result: Path, limits: Limits) -> dict:
    """Describe one split. Returns how many patterns got each word."""
    patterns, found = 0, Counter()
    with open(result, "w", encoding="utf-8", newline="\n") as file:
        for one in read_patterns(source):
            measured = measure(one.pattern, limits)
            standing_out = words(measured, limits)
            facts = {
                "style": style_name(one.style),
                "tempo": one.pattern.tempo,
                "bars": one.pattern.bars,
                **standing_out,
            }
            line = one.model_dump() | {
                "measurements": measured.model_dump(),
                "facts": facts,
                "description": describe(facts),
            }
            file.write(json.dumps(line, separators=(",", ":"), ensure_ascii=False) + "\n")
            patterns += 1
            found.update(f"{name}: {word}" for name, word in standing_out.items())
    return {"patterns": patterns, "words": dict(sorted(found.items()))}


def style_name(style: str) -> str:
    primary = style.partition("/")[0]
    return SECONDARY.get(style) or PRIMARY.get(primary, primary)


def describe(facts: dict) -> str:
    """Say every fact once, in one sentence."""
    subject = facts["style"]
    if "syncopation" in facts:
        subject = f"syncopated {subject}"
    feel = facts.get("feel")
    if feel == "on top":
        subject += " right on the beat"
    elif feel:
        subject = f"{feel} {subject}"
    if facts.get("lead cymbal") == "ride":
        subject += " played on the ride"

    bars = f"{facts['bars']} {'bar' if facts['bars'] == 1 else 'bars'}"
    sentence = f"{subject} at {facts['tempo']:g} BPM, {bars}"
    details = []
    if "sixteenths" in facts:
        details.append(f"{facts['sixteenths']} sixteenths")
    for part in PARTS:
        if part in facts:
            article = "" if part.endswith("s") else "a "
            details.append(f"{article}{facts[part]} {part}")
    if "ghost notes" in facts:
        details.append(
            {"many": "lots of ghost notes", "some": "some ghost notes"}[facts["ghost notes"]]
        )
    if details:
        *others, last = details
        sentence += ", with " + (f"{', '.join(others)} and {last}" if others else last)
    return sentence[0].upper() + sentence[1:] + "."


if __name__ == "__main__":
    main()
