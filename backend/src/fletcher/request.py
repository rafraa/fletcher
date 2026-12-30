"""Read what a description states outright: the length and the tempo.

The model gets the whole description. What is read here is checked, so that it always reaches the
pattern, and so that something Fletcher can't write gets a clear answer straight away.
"""

import re
from dataclasses import dataclass

from fletcher.pattern import FASTEST, MOST_BARS, SLOWEST

DEFAULT_BARS = 4

EMPTY = "Describe the pattern you want, for example: laid-back funk"
ONLY_4_4 = "Fletcher only writes in 4/4 for now."
LENGTH_OUT_OF_RANGE = f"Fletcher writes whole patterns of 1 to {MOST_BARS} bars."
TEMPO_OUT_OF_RANGE = f"Choose a tempo from {SLOWEST} to {FASTEST} BPM."

# Any count above the longest pattern is refused, so larger numbers only need to be recognised.
_WORDS = {
    "a single": 1,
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
    "sixteen": 16,
    "twenty": 20,
    "thirty": 30,
    "sixty": 60,
}
_NUMBER = r"(?<![\d.,/])\d+(?:\.\d+)?"
_BARS = r"(?:bars?|measures?)\b"

# "1/16 hats" is a note value, "on 2/4" is two beats, and "3/4 of the hits" is a fraction.
_TIME_SIGNATURE = re.compile(
    r"(?<!on )(?<![\d/])(?!1\s*/)(\d{1,2})\s*/\s*(2|4|8|16)(?![\d/])(?!\s+(?:of|open)\b)"
    r"|\b(\d{1,2})\s(4|8)\s(?=time\b)"
)
_SPOKEN_TIME_SIGNATURE = re.compile(
    r"\b(?:two|three|five|six|seven|nine|twelve)[\s-](?:four|eight)\b(?!\s*-?\s*bar)"
    r"|(?<!not a )(?<!no )\bwaltz"
)
_LENGTH = re.compile(
    # What comes before shows whether this is a part of the pattern: "every 2 bars".
    r"(?:\b(?P<part>every|each|last|first|final|next|after|at|with an?)\s+)?"
    rf"(?:(?P<digits>{_NUMBER})|\b(?P<word>{'|'.join(_WORDS)})(?:[\s-]\w+(?=[\s-]bars))?)"
    # One word may describe the bars: "8 long bars".
    rf"(?:[\s-]*|\s+(?!(?:and|or|of|per|each|every|bpm|in|for|the)\b)[a-z]+\s+(?=bars)){_BARS}"
    r"(?P<fill>\s+(?:fill|break|intro|build))?"
    rf"|\b(?:bars|length)\s*(?:of|is|[:=])\s*(?P<stated>{_NUMBER})"
    r"|(?P<one>(?<!of )\ba\s+(?:bar|measure)\s+of\b)"
)
_TEMPOS = [
    re.compile(pattern)
    for pattern in (
        rf"({_NUMBER})\s*-?(?:bpm|beats per minute)\b",
        rf"\bbpm\s*(?:of|is|[:=])?\s*({_NUMBER})",
        rf"\btempo\s*(?:of|is|at|[:=])?\s*(?:around|about)?\s*({_NUMBER})(?!\s*-?\s*{_BARS})",
        r"\bat\s+(?:around\s+|about\s+)?(\d{2,3}(?:\.\d+)?)(?=\s*(?:$|[,;:!)]|\.(?!\d)|with\b|and\b))",
    )
]
_LAST_NUMBER = re.compile(r"\s(\d{2,3})$")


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
    signatures = {tuple(filter(None, found.groups())) for found in _TIME_SIGNATURE.finditer(text)}
    if signatures - {("4", "4")} or _SPOKEN_TIME_SIGNATURE.search(text):
        raise UnsupportedRequest(ONLY_4_4)
    return Request(description, _read_bars(text), _read_tempo(text))


def _read_bars(text: str) -> int:
    lengths, fills = [], []
    for found in _LENGTH.finditer(text):
        if found["one"]:
            lengths.append(1)
            continue
        count = found["digits"] or found["stated"]
        bars = float(count) if count else _WORDS[found["word"]]
        if not found["part"]:
            (fills if found["fill"] else lengths).append(bars)
        elif found["part"].startswith("with") and not found["fill"]:
            lengths.append(bars)
    # The whole is longer than its parts: "drop the kick for 2 bars, 8 bars long".
    bars = max(lengths or fills, default=DEFAULT_BARS)
    if bars not in range(1, MOST_BARS + 1):
        raise UnsupportedRequest(LENGTH_OUT_OF_RANGE)
    return int(bars)


def _read_tempo(text: str) -> float | None:
    for pattern in _TEMPOS:
        if found := pattern.search(text):
            tempo = float(found[1])
            if not SLOWEST <= tempo <= FASTEST:
                raise UnsupportedRequest(TEMPO_OUT_OF_RANGE)
            return tempo
    # "Funk 120" is a tempo, but "like an 808" isn't.
    found = _LAST_NUMBER.search(text)
    return float(found[1]) if found and SLOWEST <= int(found[1]) <= FASTEST else None
