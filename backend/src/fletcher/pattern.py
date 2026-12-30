"""The pattern: the one type every part of Fletcher shares."""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

STEPS_PER_BAR = 16
SLOWEST, FASTEST = 30, 300  # tempo, in BPM
MOST_BARS = 8

Voice = Literal[
    "kick",
    "snare",
    "closed hi-hat",
    "open hi-hat",
    "low tom",
    "mid tom",
    "high tom",
    "crash",
    "ride",
]


class Hit(BaseModel):
    """A single strike of one voice.

    `step` counts from 0 at the start of the pattern. `microtiming` is a fraction of a step:
    negative is ahead of the step, positive is behind it.
    """

    model_config = ConfigDict(frozen=True)

    voice: Voice
    step: int = Field(ge=0)
    microtiming: float = Field(default=0.0, ge=-0.5, lt=0.5)
    velocity: int = Field(ge=1, le=127)


class Pattern(BaseModel):
    """A drum part. One voice may have several hits on the same step, as in a flam or a roll."""

    model_config = ConfigDict(frozen=True)

    tempo: float = Field(ge=SLOWEST, le=FASTEST)
    time_signature: Literal["4/4"] = "4/4"
    bars: int = Field(ge=1, le=MOST_BARS)
    hits: tuple[Hit, ...]

    @model_validator(mode="after")
    def _hits_fit_in_the_bars(self) -> Self:
        steps = self.bars * STEPS_PER_BAR
        if any(hit.step >= steps for hit in self.hits):
            raise ValueError(f"a {self.bars}-bar pattern has steps 0 to {steps - 1}")
        return self
