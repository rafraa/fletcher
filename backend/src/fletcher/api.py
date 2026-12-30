"""The web API."""

from collections.abc import Callable

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, ValidationError

from fletcher.audio import Kit, load_kit, render_loop
from fletcher.midi import write_midi
from fletcher.pattern import Pattern
from fletcher.sample import write_sample_pattern

EMPTY_DESCRIPTION = "Describe the pattern you want, for example: laid-back funk"
UNUSABLE_PATTERN = "Fletcher wrote a pattern it can't use. Try again."
SLOWEST, FASTEST = 30, 300


class PatternRequest(BaseModel):
    description: str


class PatternResponse(BaseModel):
    pattern: Pattern


class AudioRequest(BaseModel):
    pattern: Pattern
    tempo: float


def create_app(
    write_pattern: Callable[[str], Pattern] = write_sample_pattern, kit: Kit | None = None
) -> FastAPI:
    """Build the app around whatever turns a description into a pattern, and a drum kit."""
    app = FastAPI(title="Fletcher")
    kit = kit or load_kit()

    @app.post("/api/patterns")
    def create_pattern(request: PatternRequest) -> PatternResponse:
        description = request.description.strip()
        if not description:
            raise HTTPException(422, EMPTY_DESCRIPTION)
        try:
            pattern = write_pattern(description)
        except ValidationError as error:
            raise HTTPException(502, UNUSABLE_PATTERN) from error
        return PatternResponse(pattern=pattern)

    @app.post("/api/audio")
    def render_audio(request: AudioRequest) -> Response:
        if not SLOWEST <= request.tempo <= FASTEST:
            raise HTTPException(422, f"Choose a tempo from {SLOWEST} to {FASTEST} BPM.")
        loop = render_loop(request.pattern, request.tempo, kit)
        return Response(
            loop.to_wav(),
            media_type="audio/wav",
            headers={"X-Loop-Start": str(loop.start), "X-Loop-End": str(loop.end)},
        )

    @app.post("/api/midi")
    def export_midi(pattern: Pattern) -> Response:
        return Response(write_midi(pattern), media_type="audio/midi")

    return app
