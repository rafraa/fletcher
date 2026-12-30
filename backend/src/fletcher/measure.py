"""Measure a pattern, and say in words what stands out.

Training descriptions and evaluation both use this code, so that "busy hi-hats" means the same in
both. The limits behind the words are in limits.json. They come from the training split and are
explained in docs/research/v0.1-words-and-limits.md.
"""

from functools import cache
from pathlib import Path
from typing import get_args

from pydantic import BaseModel, ConfigDict

from fletcher.pattern import STEPS_PER_BAR, Hit, Pattern, Voice

STEPS_PER_BEAT = STEPS_PER_BAR // 4

# The voices, and groups of voices, that a description talks about.
DESCRIBED: dict[str, tuple[Voice, ...]] = {
    "kick": ("kick",),
    "snare": ("snare",),
    "hi-hats": ("closed hi-hat", "open hi-hat"),
    "ride": ("ride",),
    "crash": ("crash",),
    "toms": ("low tom", "mid tom", "high tom"),
}
# How strong each step of a bar is: 0 for the first beat, down to -4 between eighth notes
# (Longuet-Higgins and Lee, 1984).
STRENGTH = (0, -4, -3, -4, -2, -4, -3, -4, -1, -4, -3, -4, -2, -4, -3, -4)

# Fewer hits than these say too little about timing.
FEWEST_FOR_TIMING = 6
FEWEST_FOR_SWING = 4
FEWEST_FOR_SYNCOPATION = 3  # per bar
# A cymbal hit less often than every other beat is an accent. It doesn't keep time.
FEWEST_FOR_LEAD_CYMBAL = 2  # per bar
# A crash every few bars is usual, which would make a single crash in one bar busy.
NEVER_BUSY_UP_TO = 1  # per bar

Range = tuple[float, float]


class Limits(BaseModel):
    model_config = ConfigDict(frozen=True)

    ghost_softness: float
    """A snare hit is a ghost note up to this share of the pattern's hardest snare hit."""
    normal_timing: dict[str, float]
    """How late hits usually are, in milliseconds, on the "beat" and on the "off-beat" eighth."""
    usual: dict[str, Range]
    """The usual range of each measurement. Below or above it, the pattern gets a word."""
    on_top: Range
    """Timing in this range is right on the beat."""
    straight: Range
    """Swing in this range is none at all."""


class Measurements(BaseModel):
    model_config = ConfigDict(frozen=True)

    density: dict[str, float]
    """Steps played per bar, for each voice, all hi-hats and all toms. A flam counts once."""
    ghost_notes: float
    """Per bar."""
    syncopation: float | None
    """Per bar: how much stronger the beats are that kick and snare skip after a weaker hit."""
    timing_ms: float | None
    """How late the hits on eighth notes are compared with normal playing. Negative is early."""
    swing: float | None
    """How late the sixteenths between eighth notes are, in steps. A full triplet swing is 1/3."""


@cache
def load_limits(path: Path = Path(__file__).parent / "limits.json") -> Limits:
    return Limits.model_validate_json(path.read_text(encoding="utf-8"))


def measure(pattern: Pattern, limits: Limits) -> Measurements:
    ghosts = {
        step for step, level in snare_levels(pattern).items() if level <= limits.ghost_softness
    }
    groups = {voice: (voice,) for voice in get_args(Voice)} | DESCRIBED
    return Measurements(
        density={
            name: len({hit.step for hit in pattern.hits if hit.voice in voices}) / pattern.bars
            for name, voices in groups.items()
        },
        ghost_notes=len(ghosts) / pattern.bars,
        syncopation=_syncopation(pattern, ghosts),
        timing_ms=_timing(pattern, limits),
        swing=_swing(pattern),
    )


def words(measurements: Measurements, limits: Limits) -> dict[str, str]:
    """What stands out, by name. Anything ordinary is left out."""

    def side(name: str, value: float | None) -> str | None:
        """Which side of its usual range the value is on, or None inside it or without one."""
        if value is None or name not in limits.usual:
            return None
        low, high = limits.usual[name]
        return "low" if value < low else "high" if value > high else None

    def within(value: float | None, limit: Range) -> bool:
        return value is not None and limit[0] <= value <= limit[1]

    found = {}
    if timing := side("timing", measurements.timing_ms):
        found["feel"] = {"low": "pushed", "high": "laid-back"}[timing]
    elif within(measurements.timing_ms, limits.on_top):
        found["feel"] = "on top"
    if side("swing", measurements.swing) == "high":
        found["sixteenths"] = "swung"
    elif within(measurements.swing, limits.straight):
        found["sixteenths"] = "straight"
    if side("syncopation", measurements.syncopation) == "high":
        found["syncopation"] = "syncopated"
    ride = measurements.density["ride"]
    if ride > measurements.density["hi-hats"] and ride >= FEWEST_FOR_LEAD_CYMBAL:
        found["lead cymbal"] = "ride"
    for name in DESCRIBED:
        density = measurements.density[name]
        amount = side(name, density)
        if density and amount == "low":
            found[name] = "sparse"
        elif density > NEVER_BUSY_UP_TO and amount == "high":
            found[name] = "busy"
    if measurements.ghost_notes:
        amount = side("ghost notes", measurements.ghost_notes)
        if amount != "low":
            found["ghost notes"] = "many" if amount == "high" else "some"
    return found


def timing_ms(hit: Hit, tempo: float) -> float:
    return hit.microtiming * 60_000 / tempo / STEPS_PER_BEAT


def place(hit: Hit) -> str | None:
    """Whether the hit is on a beat or on the eighth note between beats, or None for neither."""
    return {0: "beat", STEPS_PER_BEAT // 2: "off-beat"}.get(hit.step % STEPS_PER_BEAT)


def snare_levels(pattern: Pattern) -> dict[int, float]:
    """For each step with a snare hit, its loudest one as a share of the loudest in the pattern."""
    loudest: dict[int, int] = {}
    for hit in pattern.hits:
        if hit.voice == "snare":
            loudest[hit.step] = max(hit.velocity, loudest.get(hit.step, 0))
    top = max(loudest.values(), default=0)
    return {step: velocity / top for step, velocity in loudest.items()}


def _syncopation(pattern: Pattern, ghosts: set[int]) -> float | None:
    steps = sorted(
        {
            hit.step
            for hit in pattern.hits
            if hit.voice == "kick" or (hit.voice == "snare" and hit.step not in ghosts)
        }
    )
    if len(steps) < FEWEST_FOR_SYNCOPATION * pattern.bars:
        return None
    length = pattern.bars * STEPS_PER_BAR
    total = 0
    # The pattern repeats, so the last hit is followed by the first one.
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
