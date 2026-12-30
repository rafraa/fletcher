"""Measure a pattern, and say in words what stands out.

Training descriptions and evaluation both use this code, so that "busy hi-hats" means the same in
both. The limits behind the words are in limits.json. They come from the training split and are
explained in docs/research/v0.1-words-and-limits.md.
"""

from functools import cache
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from fletcher.pattern import STEPS_PER_BAR, Hit, Pattern, Voice

STEPS_PER_BEAT = STEPS_PER_BAR // 4

PARTS: dict[str, tuple[Voice, ...]] = {
    "kick": ("kick",),
    "snare": ("snare",),
    "hi-hats": ("closed hi-hat", "open hi-hat"),
    "ride": ("ride",),
    "toms": ("low tom", "mid tom", "high tom"),
}
# How strong each step of a bar is: 0 for the first beat, down to -4 between eighth notes
# (Longuet-Higgins and Lee, 1984).
STRENGTH = (0, -4, -3, -4, -2, -4, -3, -4, -1, -4, -3, -4, -2, -4, -3, -4)

# Fewer hits than these say too little about timing.
FEWEST_FOR_TIMING = 6
FEWEST_FOR_SWING = 4

Range = tuple[float, float]


class Limits(BaseModel):
    model_config = ConfigDict(frozen=True)

    ghost_softness: float
    """A snare hit is a ghost note up to this share of the pattern's hardest snare hit."""
    normal_timing: dict[str, float]
    """How late hits usually are, in milliseconds, on the "beat" and on the "off-beat" eighth."""
    low_high: dict[str, Range]


class Measurements(BaseModel):
    model_config = ConfigDict(frozen=True)

    density: dict[str, float]
    """For each part, the number of steps it plays per bar. A flam counts once."""
    ghost_notes: float
    """Per bar."""
    syncopation: float
    """Per bar: how much stronger the beats are that kick and snare skip after a weaker hit."""
    timing_ms: float | None
    """How late the hits on eighth notes are compared with normal playing. Negative is early."""
    swing: float | None
    """How late the sixteenths between eighth notes are, in steps. A full triplet swing is 1/3."""


@cache
def load_limits(path: Path = Path(__file__).parent / "limits.json") -> Limits:
    return Limits.model_validate_json(path.read_text(encoding="utf-8"))


def measure(pattern: Pattern, limits: Limits) -> Measurements:
    ghosts = _ghost_notes(pattern, limits)
    return Measurements(
        density={
            part: len({hit.step for hit in pattern.hits if hit.voice in voices}) / pattern.bars
            for part, voices in PARTS.items()
        },
        ghost_notes=len(ghosts) / pattern.bars,
        syncopation=_syncopation(pattern, ghosts),
        timing_ms=_timing(pattern, limits),
        swing=_swing(pattern),
    )


def words(measurements: Measurements, limits: Limits) -> dict[str, str]:
    """What stands out, by name. Anything ordinary is left out."""
    found = {}

    def side(name: str, value: float | None) -> str | None:
        """Which side of its usual range the value is on, or None inside it or without one."""
        if value is None or name not in limits.low_high:
            return None
        low, high = limits.low_high[name]
        return "low" if value < low else "high" if value > high else None

    timing = side("timing", measurements.timing_ms)
    if timing:
        found["feel"] = {"low": "pushed", "high": "laid-back"}[timing]
    elif measurements.timing_ms is not None and "on top" in limits.low_high:
        low, high = limits.low_high["on top"]
        if low <= measurements.timing_ms <= high:
            found["feel"] = "on top"
    if sixteenths := side("swing", measurements.swing):
        found["sixteenths"] = {"low": "straight", "high": "swung"}[sixteenths]
    if side("syncopation", measurements.syncopation) == "high":
        found["syncopation"] = "syncopated"
    if measurements.density["ride"] > measurements.density["hi-hats"]:
        found["lead cymbal"] = "ride"
    for part, density in measurements.density.items():
        if density and (amount := side(part, density)):
            found[part] = {"low": "sparse", "high": "busy"}[amount]
    if "ghost notes" in limits.low_high and side("ghost notes", measurements.ghost_notes) != "low":
        many = side("ghost notes", measurements.ghost_notes) == "high"
        found["ghost notes"] = "many" if many else "some"
    return found


def timing_ms(hit: Hit, tempo: float) -> float:
    return hit.microtiming * 60_000 / tempo / STEPS_PER_BEAT


def place(hit: Hit) -> str | None:
    """Whether the hit is on a beat or on the eighth note between beats, or None for neither."""
    return {0: "beat", STEPS_PER_BEAT // 2: "off-beat"}.get(hit.step % STEPS_PER_BEAT)


def softness(pattern: Pattern) -> list[tuple[Hit, float]]:
    """Each snare hit, with its velocity as a share of the hardest one in the pattern."""
    snare = [hit for hit in pattern.hits if hit.voice == "snare"]
    hardest = max((hit.velocity for hit in snare), default=0)
    return [(hit, hit.velocity / hardest) for hit in snare]


def _ghost_notes(pattern: Pattern, limits: Limits) -> list[Hit]:
    return [hit for hit, share in softness(pattern) if share <= limits.ghost_softness]


def _syncopation(pattern: Pattern, ghosts: list[Hit]) -> float:
    steps = sorted(
        {hit.step for hit in pattern.hits if hit.voice in ("kick", "snare") and hit not in ghosts}
    )
    if not steps:
        return 0.0
    length = pattern.bars * STEPS_PER_BAR
    total = 0
    # The pattern is a loop, so the last hit is followed by the first one.
    for step, following in zip(steps, [*steps[1:], steps[0] + length], strict=True):
        skipped = [STRENGTH[rest % STEPS_PER_BAR] for rest in range(step + 1, following)]
        total += max(0, max(skipped, default=-4) - STRENGTH[step % STEPS_PER_BAR])
    return total / pattern.bars


def _timing(pattern: Pattern, limits: Limits) -> float | None:
    late = [
        timing_ms(hit, pattern.tempo) - limits.normal_timing[where]
        for hit in pattern.hits
        if (where := place(hit))
    ]
    return sum(late) / len(late) if len(late) >= FEWEST_FOR_TIMING else None


def _swing(pattern: Pattern) -> float | None:
    between = [hit.microtiming for hit in pattern.hits if hit.step % 2]
    eighths = [hit.microtiming for hit in pattern.hits if not hit.step % 2]
    if min(len(between), len(eighths)) < FEWEST_FOR_SWING:
        return None
    return sum(between) / len(between) - sum(eighths) / len(eighths)
