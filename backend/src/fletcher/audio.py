"""Turn a pattern into audio."""

import bisect
import io
import math
import wave
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import get_args

import numpy as np
import soundfile

from fletcher.pattern import STEPS_PER_BAR, Pattern, Voice

SAMPLE_RATE = 48000
HIT_VOLUME = 0.5  # leaves room for several hits at once
LOUDEST = 0.98
DAMPING = round(0.03 * SAMPLE_RATE)

# For each voice, stereo recordings from the softest strike to the hardest.
Kit = dict[Voice, list[np.ndarray]]


@cache
def load_kit() -> Kit:
    """The kit that comes with Fletcher, made by scripts/build_kit.py."""
    kit: Kit = {}
    for voice in get_args(Voice):
        paths = (Path(__file__).parent / "kit").glob(f"{voice.replace(' ', '-')}-?.flac")
        kit[voice] = [soundfile.read(path, always_2d=True)[0] for path in sorted(paths)]
    return kit


@dataclass(frozen=True)
class Loop:
    """Audio that can repeat for ever: play it from the beginning, then loop from `start` to `end`.

    `start` and `end` are positions in samples. What comes before `start` is the first time
    through, which has room for a hit played ahead of the first step and no ringing from earlier.
    """

    audio: np.ndarray
    start: int
    end: int

    def to_wav(self) -> bytes:
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as wav:
            wav.setnchannels(2)
            wav.setsampwidth(2)
            wav.setframerate(SAMPLE_RATE)
            wav.writeframes((self.audio * 32767).round().astype("<i2").tobytes())
        return buffer.getvalue()


def render_loop(pattern: Pattern, tempo: float, kit: Kit) -> Loop:
    """Repeat the pattern until every ringing sound is included, and loop the last time round."""
    step = 60 / tempo / 4 * SAMPLE_RATE
    lead_in = round(step / 2)
    length = round(pattern.bars * STEPS_PER_BAR * step)
    longest = max((len(sound) for sounds in kit.values() for sound in sounds), default=0)
    times = 1 + math.ceil((longest + lead_in) / length)
    end = lead_in + times * length

    # One extra time round, for hits played ahead of the first step after the end.
    strikes = sorted(
        (
            (lead_in + time * length + round((hit.step + hit.microtiming) * step), hit)
            for time in range(times + 1)
            for hit in pattern.hits
        ),
        key=lambda strike: strike[0],
    )
    hi_hats = [at for at, hit in strikes if hit.voice in ("closed hi-hat", "open hi-hat")]

    audio = np.zeros((end, 2))
    for at, hit in strikes:
        if at >= end:
            break
        sound = _strike(kit[hit.voice], hit.velocity)
        if hit.voice == "open hi-hat":
            following = bisect.bisect_right(hi_hats, at)
            if following < len(hi_hats):
                sound = _stop(sound, hi_hats[following] - at)
        sound = sound[: end - at]
        audio[at : at + len(sound)] += sound

    peak = np.abs(audio).max(initial=0)
    if peak > LOUDEST:
        audio *= LOUDEST / peak
    return Loop(audio, end - length, end)


def _strike(sounds: list[np.ndarray], velocity: int) -> np.ndarray:
    """The recording made at about this velocity, at this velocity's volume."""
    sound = sounds[(velocity - 1) * len(sounds) // 127]
    return sound * (velocity / 127) ** 1.5 * HIT_VOLUME


def _stop(sound: np.ndarray, after: int) -> np.ndarray:
    """Let the sound ring until `after`, then damp it quickly, as a closing hi-hat does."""
    fade = np.linspace(1, 0, DAMPING)[: max(0, len(sound) - after), np.newaxis]
    return np.concatenate([sound[:after], sound[after : after + DAMPING] * fade])
