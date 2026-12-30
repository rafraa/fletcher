"""Have a model write the pattern for a request."""

import logging

from fletcher.chat import Chat, Message, ReplyCutOff
from fletcher.pattern import Pattern
from fletcher.remi import UnusableText, text_to_pattern
from fletcher.request import Request

ATTEMPTS = 3
MOST_TOKENS_PER_BAR = 500  # model tokens; 95% of real bars take fewer than 430
NO_USABLE_PATTERN = (
    "Fletcher couldn't write a usable pattern this time. Try again, or describe it differently."
)

INSTRUCTIONS = """\
You write drum patterns in 4/4 as a list of tokens separated by spaces. Reply with the tokens only.

The first token is the tempo in BPM, for example Tempo_96.
Each bar starts with Bar_None. A bar has 96 positions, from Position_0 to Position_95, 6 for each
sixteenth note. Beat 1 is Position_3, beat 2 is Position_27, beat 3 is Position_51 and beat 4 is
Position_75. The eighth note after a beat is 12 positions later. A position one or two lower is
played slightly early, and one or two higher slightly late.
Position_87 is the last eighth note of a bar. After it, write Bar_None and start again from
Position_3. Never write a position above 95. Write exactly as many bars as asked.
After a position come the hits played there, each a drum and how hard it is hit, from Velocity_3
(very soft) to Velocity_127 (as hard as possible).

The drums are PitchDrum_36 kick, PitchDrum_38 snare, PitchDrum_42 closed hi-hat, PitchDrum_46 open
hi-hat, PitchDrum_43 low tom, PitchDrum_47 mid tom, PitchDrum_50 high tom, PitchDrum_49 crash and
PitchDrum_51 ride."""

# (bars, tempo, description, reply)
EXAMPLES = [
    (
        1,
        100,
        "simple rock",
        (
            "Tempo_100 Bar_None "
            "Position_3 PitchDrum_36 Velocity_111 PitchDrum_42 Velocity_91 "
            "Position_15 PitchDrum_42 Velocity_63 "
            "Position_27 PitchDrum_38 Velocity_111 PitchDrum_42 Velocity_87 "
            "Position_39 PitchDrum_42 Velocity_63 "
            "Position_51 PitchDrum_36 Velocity_107 PitchDrum_42 Velocity_91 "
            "Position_63 PitchDrum_36 Velocity_83 PitchDrum_42 Velocity_63 "
            "Position_75 PitchDrum_38 Velocity_115 PitchDrum_42 Velocity_87 "
            "Position_87 PitchDrum_42 Velocity_67"
        ),
    ),
    (
        2,
        None,
        "relaxed hip-hop with ghost notes",
        (
            "Tempo_88 Bar_None "
            "Position_3 PitchDrum_36 Velocity_115 PitchDrum_42 Velocity_83 "
            "Position_15 PitchDrum_42 Velocity_55 "
            "Position_28 PitchDrum_38 Velocity_107 PitchDrum_42 Velocity_79 "
            "Position_40 PitchDrum_42 Velocity_51 "
            "Position_46 PitchDrum_36 Velocity_91 "
            "Position_52 PitchDrum_42 Velocity_83 "
            "Position_58 PitchDrum_38 Velocity_27 "
            "Position_64 PitchDrum_36 Velocity_99 PitchDrum_42 Velocity_55 "
            "Position_76 PitchDrum_38 Velocity_111 PitchDrum_42 Velocity_79 "
            "Position_88 PitchDrum_46 Velocity_71 "
            "Bar_None "
            "Position_3 PitchDrum_36 Velocity_111 PitchDrum_42 Velocity_87 "
            "Position_15 PitchDrum_42 Velocity_51 "
            "Position_21 PitchDrum_38 Velocity_23 "
            "Position_28 PitchDrum_38 Velocity_111 PitchDrum_42 Velocity_83 "
            "Position_40 PitchDrum_36 Velocity_87 PitchDrum_42 Velocity_55 "
            "Position_52 PitchDrum_42 Velocity_79 "
            "Position_64 PitchDrum_36 Velocity_103 PitchDrum_42 Velocity_51 "
            "Position_76 PitchDrum_38 Velocity_115 PitchDrum_42 Velocity_83 "
            "Position_82 PitchDrum_38 Velocity_31 "
            "Position_88 PitchDrum_42 Velocity_59"
        ),
    ),
]
# The reply is started for the model, so that it writes the pattern instead of talking about it.
START = "Tempo_"

log = logging.getLogger(__name__)


class NoUsablePattern(RuntimeError):
    """Every attempt was unusable. The message can be shown as it is."""


def write_pattern(request: Request, chat: Chat) -> Pattern:
    messages = _messages(request)
    for attempt in range(1, ATTEMPTS + 1):
        try:
            return _read_reply(
                chat(messages, limit=request.bars * MOST_TOKENS_PER_BAR, stop="\n"), request
            )
        except (UnusableText, ReplyCutOff) as reason:
            log.warning("Attempt %d of %d was unusable: %s", attempt, ATTEMPTS, reason)
    raise NoUsablePattern(NO_USABLE_PATTERN)


def _messages(request: Request) -> list[Message]:
    messages: list[Message] = [{"role": "system", "content": INSTRUCTIONS}]
    for bars, tempo, description, reply in EXAMPLES:
        messages.append(_ask(bars, tempo, description))
        messages.append({"role": "assistant", "content": reply})
    return [
        *messages,
        _ask(request.bars, request.tempo, request.description),
        {"role": "assistant", "content": START},
    ]


def _ask(bars: int, tempo: float | None, description: str) -> Message:
    wanted = "your choice" if tempo is None else f"{tempo:g}"
    return {
        "role": "user",
        "content": f"Bars: {bars}\nTempo: {wanted}\nDescription: {description}",
    }


def _read_reply(reply: str, request: Request) -> Pattern:
    # Some servers send back the start of the reply as well, others only what follows it.
    reply = reply.lstrip()
    pattern = text_to_pattern(reply if reply.startswith(START) else START + reply)
    if pattern.bars != request.bars:
        raise UnusableText(f"{pattern.bars} bars instead of {request.bars}")
    if request.tempo is None:
        return pattern
    return pattern.model_copy(update={"tempo": request.tempo})
