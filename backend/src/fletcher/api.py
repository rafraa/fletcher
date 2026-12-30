"""The web API."""

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel

from fletcher.audio import Kit, load_kit, render_loop
from fletcher.chat import Chat, ModelUnavailable, model_from_environment
from fletcher.midi import write_midi
from fletcher.pattern import FASTEST, SLOWEST, Pattern
from fletcher.request import TEMPO_OUT_OF_RANGE, UnsupportedRequest, read_request
from fletcher.writer import NoUsablePattern, write_pattern


class PatternRequest(BaseModel):
    description: str


class PatternResponse(BaseModel):
    pattern: Pattern


class AudioRequest(BaseModel):
    pattern: Pattern
    tempo: float


def create_app(chat: Chat | None = None, kit: Kit | None = None) -> FastAPI:
    """Build the app around a model and a drum kit."""
    app = FastAPI(title="Fletcher")
    kit = kit or load_kit()
    chat = chat or model_from_environment()

    @app.post("/api/patterns")
    def create_pattern(request: PatternRequest) -> PatternResponse:
        try:
            pattern = write_pattern(read_request(request.description), chat)
        except UnsupportedRequest as error:
            raise HTTPException(422, str(error)) from error
        except NoUsablePattern as error:
            raise HTTPException(502, str(error)) from error
        except ModelUnavailable as error:
            raise HTTPException(503, str(error)) from error
        return PatternResponse(pattern=pattern)

    @app.post("/api/audio")
    def render_audio(request: AudioRequest) -> Response:
        if not SLOWEST <= request.tempo <= FASTEST:
            raise HTTPException(422, TEMPO_OUT_OF_RANGE)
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
