"""Patterns as text: the format the model reads and writes.

It is REMI with MidiTok's token names (ADR 0002), at 24 positions per beat and 32 velocities, with
the tempo first. For example, a kick on the first step and a snare on the fifth:

    Tempo_96 Bar_None Position_3 PitchDrum_36 Velocity_99 Position_27 PitchDrum_38 Velocity_91

Every position is half a step later than it is played, so that a hit ahead of the bar line stays
in its own bar. We read and write the text ourselves because MidiTok skips mistakes silently, and
we need to know what is wrong with a reply.
"""

from pydantic import ValidationError

from fletcher.midi import NOTES
from fletcher.pattern import STEPS_PER_BAR, Hit, Pattern

POSITIONS_PER_STEP = 6
POSITIONS_PER_BAR = POSITIONS_PER_STEP * STEPS_PER_BAR
HALF_A_STEP = POSITIONS_PER_STEP // 2
VELOCITIES = range(3, 128, 4)
VOICES = {note: voice for voice, note in NOTES.items()}


class UnusableText(ValueError):
    """The text isn't a pattern. The message says why."""


def pattern_to_text(pattern: Pattern) -> str:
    last = pattern.bars * POSITIONS_PER_BAR - 1
    strikes = sorted(
        (
            min(round((hit.step + hit.microtiming) * POSITIONS_PER_STEP) + HALF_A_STEP, last),
            NOTES[hit.voice],
            min(VELOCITIES, key=lambda velocity: abs(velocity - hit.velocity)),
        )
        for hit in pattern.hits
    )
    tokens = [f"Tempo_{round(pattern.tempo)}"]
    for bar in range(pattern.bars):
        tokens.append("Bar_None")
        now = None
        for at, note, velocity in strikes:
            if at // POSITIONS_PER_BAR != bar:
                continue
            if at != now:
                tokens.append(f"Position_{at % POSITIONS_PER_BAR}")
                now = at
            tokens += [f"PitchDrum_{note}", f"Velocity_{velocity}"]
    return " ".join(tokens)


def text_to_pattern(text: str) -> Pattern:
    """Read a pattern, or raise `UnusableText` with the reason."""
    tempo = position = voice = None
    bars = 0
    hits = []
    for token in text.split():
        kind, _, value = token.partition("_")
        if voice and kind != "Velocity":
            raise UnusableText(f"{token} where a velocity should be")
        if token == "Bar_None":
            bars += 1
            position = None
            continue
        if not value.isascii() or not value.isdigit() or len(value) > 3:
            raise UnusableText(f"{token[:40]!r} is not a token")
        number = int(value)
        if kind == "Tempo" and tempo is None and not bars:
            tempo = number
        elif kind == "Position" and bars and number < POSITIONS_PER_BAR:
            position = number
        elif kind == "PitchDrum" and position is not None and number in VOICES:
            voice = VOICES[number]
        elif kind == "Velocity" and voice:
            step, late = divmod(position, POSITIONS_PER_STEP)
            hits.append(
                {
                    "voice": voice,
                    "step": (bars - 1) * STEPS_PER_BAR + step,
                    "microtiming": (late - HALF_A_STEP) / POSITIONS_PER_STEP,
                    "velocity": number,
                }
            )
            voice = None
        else:
            raise UnusableText(f"{token} is out of place or out of range")
    if voice:
        raise UnusableText("the last hit has no velocity")
    if not hits:
        raise UnusableText("there are no hits")
    try:
        return Pattern(tempo=tempo, bars=bars, hits=tuple(Hit(**hit) for hit in hits))
    except ValidationError as error:
        problem = error.errors()[0]
        where = ".".join(map(str, problem["loc"])) or "pattern"
        raise UnusableText(f"{where}: {problem['msg']}") from error


def as_text_holds_it(pattern: Pattern) -> Pattern:
    """The pattern with its microtiming, velocities and tempo rounded to what the text can hold."""
    return text_to_pattern(pattern_to_text(pattern))
