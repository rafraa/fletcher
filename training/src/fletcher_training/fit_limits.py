"""Find the limits behind words such as "busy" and "laid-back" in the training split.

    python -m fletcher_training.fit_limits data/patterns backend/src/fletcher/limits.json

The limits come from 4-bar patterns, which don't overlap. Every performance counts the same,
however long it is. What the numbers mean is in docs/research/v0.1-words-and-limits.md.
"""

import argparse
from collections import Counter
from pathlib import Path

from fletcher.measure import PARTS, Limits, measure, place, softness, timing_ms

from fletcher_training.dataset import DatasetPattern, read_patterns

BARS = 4
GHOST_SHARE = 1 / 3  # the softest third of snare hits
QUARTERS = (0.25, 0.75)
# (low, high) for each measurement: below low or above high, it gets a word.
SHARES = {
    **dict.fromkeys(PARTS, QUARTERS),
    "ghost notes": QUARTERS,
    "syncopation": QUARTERS,
    "timing": (0.2, 0.8),
    "on top": (0.4, 0.6),
    "swing": (0.25, 0.9),
}

Weighted = list[tuple[float, float]]
"""(value, weight)"""


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Fit the limits behind descriptive words.")
    parser.add_argument("patterns", type=Path, help="the folder with train.jsonl")
    parser.add_argument("output", type=Path, help="the limits file to write")
    options = parser.parse_args(arguments)
    patterns = list(read_patterns(options.patterns / "train.jsonl", bars=BARS))
    if not patterns:
        parser.error(f"there are no {BARS}-bar training patterns in {options.patterns}")

    text = fit(patterns).model_dump_json(indent=2)
    options.output.write_text(text + "\n", encoding="utf-8", newline="\n")
    print(text)


def fit(patterns: list[DatasetPattern]) -> Limits:
    counts = Counter(one.performance for one in patterns)
    weights = [1 / counts[one.performance] for one in patterns]

    snare, timing = [], {"beat": [], "off-beat": []}
    for one, weight in zip(patterns, weights, strict=True):
        hits = one.pattern.hits
        shares = [share for _, share in softness(one.pattern)]
        snare += [(share, weight / len(shares)) for share in shares]
        for where, late in timing.items():
            found = [timing_ms(hit, one.pattern.tempo) for hit in hits if place(hit) == where]
            late += [(value, weight / len(found)) for value in found]
    limits = Limits(
        ghost_softness=round(_quantile(snare, GHOST_SHARE), 3) if snare else 0,
        normal_timing={
            where: round(_quantile(late, 0.5), 2) if late else 0 for where, late in timing.items()
        },
        low_high={},
    )

    values: dict[str, Weighted] = {name: [] for name in SHARES}
    for one, weight in zip(patterns, weights, strict=True):
        measured = measure(one.pattern, limits)
        # How dense a part is only matters where it plays.
        for name, value in {**measured.density, "ghost notes": measured.ghost_notes}.items():
            if value:
                values[name].append((value, weight))
        values["syncopation"].append((measured.syncopation, weight))
        if measured.timing_ms is not None:
            values["timing"].append((measured.timing_ms, weight))
            values["on top"].append((measured.timing_ms, weight))
        if measured.swing is not None:
            values["swing"].append((measured.swing, weight))
    low_high = {
        name: tuple(round(_quantile(values[name], share), 3) for share in shares)
        for name, shares in SHARES.items()
        if values[name]
    }
    return limits.model_copy(update={"low_high": low_high})


def _quantile(values: Weighted, share: float) -> float:
    """The smallest value that at least `share` of the weight is at or below."""
    ordered = sorted(values)
    enough = share * sum(weight for _, weight in ordered)
    so_far = 0.0
    for value, weight in ordered:
        so_far += weight
        if so_far >= enough - 1e-9:
            return value
    return ordered[-1][0]


if __name__ == "__main__":
    main()
