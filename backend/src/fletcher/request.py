"""Read what a description states outright: the length and the tempo.

The model gets the whole description. What is read here is checked, so that it always reaches the
pattern, and so that something Fletcher can't write gets a clear answer straight away.
"""

import re
from dataclasses import dataclass

from fletcher.pattern import FASTEST, SLOWEST

DEFAULT_BARS = 4
LONGEST = 8

EMPTY = "Describe the pattern you want, for example: laid-back funk"
ONLY_4_4 = "Fletcher only writes in 4/4 for now."
LENGTH_OUT_OF_RANGE = f"Fletcher writes whole patterns of 1 to {LONGEST} bars."
TEMPO_OUT_OF_RANGE = f"Choose a tempo from {SLOWEST} to {FASTEST} BPM."

_WORDS = {
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
}
_NUMBER = r"(?<![\d.,/])(\d+(?:\.\d+)?)"
_TIME_SIGNATURE = re.compile(r"(?<![\d/])(\d{1,2})/(2|4|8|16)(?![\d/])")
# "Every 2 bars" or "the last 2 bars" is about something inside the pattern, not its length.
_LENGTH = re.compile(
    rf"(?:\b(every|each|last|first|after|at|next)\s+)?(?:{_NUMBER}|\b({'|'.join(_WORDS)}))"
    r"[\s-]*(?:bars?|measures?)\b"
)
_TEMPO = re.compile(
    rf"{_NUMBER}\s*-?bpm\b"
    r"|\bbpm\s*(?:of|is|[:=])?\s*(\d+(?:\.\d+)?)"
    r"|\btempo\s*(?:of|is|[:=])?\s*(\d+(?:\.\d+)?)"
    r"|\bat\s+(\d{2,3}(?:\.\d+)?)\b(?!\s*(?:-?\s*(?:bars?|measures?)\b|%|/))"
)


@dataclass(frozen=True)
class Request:
    description: str
    bars: int
    tempo: float | None
    """In BPM, or None to leave it to the model."""


class UnsupportedRequest(ValueError):
    """Fletcher can't write this. The message can be shown as it is."""


def read_request(description: str) -> Request:
    description = description.strip()
    if not description:
        raise UnsupportedRequest(EMPTY)
    text = description.lower()
    if "waltz" in text or any(found != ("4", "4") for found in _TIME_SIGNATURE.findall(text)):
        raise UnsupportedRequest(ONLY_4_4)
    return Request(description, _read_bars(text), _read_tempo(text))


def _read_bars(text: str) -> int:
    for inside, digits, word in _LENGTH.findall(text):
        if inside:
            continue
        bars = float(digits) if digits else _WORDS[word]
        if bars not in range(1, LONGEST + 1):
            raise UnsupportedRequest(LENGTH_OUT_OF_RANGE)
        return int(bars)
    return DEFAULT_BARS


def _read_tempo(text: str) -> float | None:
    found = _TEMPO.search(text)
    if not found:
        return None
    tempo = float(next(filter(None, found.groups())))
    if not SLOWEST <= tempo <= FASTEST:
        raise UnsupportedRequest(TEMPO_OUT_OF_RANGE)
    return tempo
