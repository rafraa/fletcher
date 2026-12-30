"""Find the limits behind words such as "busy" and "laid-back" in the training split.

    python -m fletcher_training.fit_limits data/patterns backend/src/fletcher/limits.json

The limits come from 4-bar patterns, which don't overlap. Every performance counts the same,
however long it is. What the numbers mean is in docs/research/v0.1-words-and-limits.md.
"""

import argparse
from collections import defaultdict
from pathlib import Path

from fletcher.measure import DESCRIBED, Limits, measure, place, snare_levels, timing_ms

from fletcher_training.dataset import DatasetPattern, read_patterns

BARS = 4
GHOST_SHARE = 1 / 3  # the softest third of snare hits
QUARTERS = (0.25, 0.75)
# The usual range of each measurement, as shares of the performances.
USUAL = {
    **dict.fromkeys(DESCRIBED, QUARTERS),
    "ghost notes": QUARTERS,
    "syncopation": QUARTERS,
    "timing": (0.2, 0.8),
    "swing": (0.1, 0.9),
}
ON_TOP = (0.4, 0.6)
STRAIGHT_SHARE = 1 / 3  # the third with sixteenths closest to halfway between the eighths


class Spread:
    """How a measurement is spread, with every performance that has it counting the same."""

    def __init__(self):
        self._values: dict[str, list[float]] = defaultdict(list)

    def add(self, performance: str, *values: float) -> None:
        self._values[performance] += values

    def quantile(self, share: float) -> float:
        """The smallest value that at least `share` of the performances' weight is at or below."""
        ordered = sorted(
            (value, 1 / len(values)) for values in self._values.values() for value in values
        )
        so_far = 0.0
        for value, weight in ordered:
            so_far += weight
            if so_far >= share * len(self._values) - 1e-9:
                return round(value, 3)
        return 0.0

    def mean(self) -> float:
        """The average. Unlike the median, it isn't pulled to the steps that timing is stored in."""
        means = [sum(values) / len(values) for values in self._values.values() if values]
        return round(sum(means) / len(means), 3) if means else 0.0

    def __bool__(self) -> bool:
        return any(self._values.values())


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
    snare, timing = Spread(), {"beat": Spread(), "off-beat": Spread()}
    for one in patterns:
        snare.add(one.performance, *snare_levels(one.pattern).values())
        for hit in one.pattern.hits:
            if where := place(hit):
                timing[where].add(one.performance, timing_ms(hit, one.pattern.tempo))
    limits = Limits(
        ghost_softness=snare.quantile(GHOST_SHARE),
        normal_timing={where: spread.mean() for where, spread in timing.items()},
        usual={},
        on_top=(0, 0),
        straight=(0, 0),
    )

    spreads = {name: Spread() for name in USUAL}
    unevenness = Spread()
    for one in patterns:
        measured = measure(one.pattern, limits)
        values = {name: measured.density[name] for name in DESCRIBED}
        values["ghost notes"] = measured.ghost_notes
        # How often something is played only matters where it is played at all.
        values = {name: value or None for name, value in values.items()}
        values |= {
            "syncopation": measured.syncopation,
            "timing": measured.timing_ms,
            "swing": measured.swing,
        }
        for name, value in values.items():
            if value is not None:
                spreads[name].add(one.performance, value)
        if measured.swing is not None:
            unevenness.add(one.performance, abs(measured.swing))
    straight = unevenness.quantile(STRAIGHT_SHARE)
    return limits.model_copy(
        update={
            "usual": {
                name: tuple(spreads[name].quantile(share) for share in shares)
                for name, shares in USUAL.items()
                if spreads[name]
            },
            "on_top": tuple(spreads["timing"].quantile(share) for share in ON_TOP),
            "straight": (-straight, straight),
        }
    )


if __name__ == "__main__":
    main()
