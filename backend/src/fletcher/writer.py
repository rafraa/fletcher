"""Have a model write the pattern for a request."""

import logging

from fletcher.chat import Chat, Message
from fletcher.pattern import Pattern
from fletcher.remi import UnusableText, text_to_pattern
from fletcher.request import Request

ATTEMPTS = 3
NO_USABLE_PATTERN = (
    "Fletcher couldn't write a usable pattern this time. Try again, or describe it differently."
)

INSTRUCTIONS = """\
You write drum patterns in 4/4 as a list of tokens separated by spaces. Reply with the tokens only.

The first token is the tempo in BPM, for example Tempo_96.
Each bar starts with Bar_None. A bar has 96 positions, 6 for each sixteenth note, starting at 3:
beat 1 is Position_3, beat 2 is Position_27, beat 3 is Position_51 and beat 4 is Position_75.
The eighth note after a beat is 12 positions later. A position one or two lower is played slightly
early, and one or two higher slightly late.
After a position come the hits played there, each a drum and how hard it is hit, from Velocity_3
(very soft) to Velocity_127 (as hard as possible).

The drums are PitchDrum_36 kick, PitchDrum_38 snare, PitchDrum_42 closed hi-hat, PitchDrum_46 open \
hi-hat, PitchDrum_43 low tom, PitchDrum_47 mid tom, PitchDrum_50 high tom, PitchDrum_49 crash and \
PitchDrum_51 ride."""

EXAMPLE_REQUEST = "Bars: 1\nTempo: 100\nDescription: simple rock"
EXAMPLE_REPLY = (
    "Tempo_100 Bar_None "
    "Position_3 PitchDrum_36 Velocity_111 PitchDrum_42 Velocity_91 "
    "Position_15 PitchDrum_42 Velocity_63 "
    "Position_27 PitchDrum_38 Velocity_111 PitchDrum_42 Velocity_87 "
    "Position_39 PitchDrum_42 Velocity_63 "
    "Position_51 PitchDrum_36 Velocity_107 PitchDrum_42 Velocity_91 "
    "Position_63 PitchDrum_36 Velocity_83 PitchDrum_42 Velocity_63 "
    "Position_75 PitchDrum_38 Velocity_115 PitchDrum_42 Velocity_87 "
    "Position_87 PitchDrum_42 Velocity_67"
)

log = logging.getLogger(__name__)


class NoUsablePattern(RuntimeError):
    """Every attempt was unusable. The message can be shown as it is."""


def write_pattern(request: Request, chat: Chat) -> Pattern:
    messages = _messages(request)
    for attempt in range(1, ATTEMPTS + 1):
        try:
            return _read_reply(chat(messages), request)
        except UnusableText as reason:
            log.warning("Attempt %d of %d was unusable: %s", attempt, ATTEMPTS, reason)
    raise NoUsablePattern(NO_USABLE_PATTERN)


def _messages(request: Request) -> list[Message]:
    tempo = "your choice" if request.tempo is None else f"{request.tempo:g}"
    return [
        {"role": "system", "content": INSTRUCTIONS},
        {"role": "user", "content": EXAMPLE_REQUEST},
        {"role": "assistant", "content": EXAMPLE_REPLY},
        {
            "role": "user",
            "content": f"Bars: {request.bars}\nTempo: {tempo}\nDescription: {request.description}",
        },
    ]


def _read_reply(reply: str, request: Request) -> Pattern:
    pattern = text_to_pattern(reply)
    if pattern.bars != request.bars:
        raise UnusableText(f"{pattern.bars} bars instead of {request.bars}")
    if request.tempo is None:
        return pattern
    return pattern.model_copy(update={"tempo": request.tempo})
