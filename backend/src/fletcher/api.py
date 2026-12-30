"""The web API."""

from collections.abc import Callable

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ValidationError

from fletcher.pattern import Pattern
from fletcher.sample import write_sample_pattern

EMPTY_DESCRIPTION = "Describe the pattern you want, for example: laid-back funk"
UNUSABLE_PATTERN = "Fletcher wrote a pattern it can't use. Try again."


class PatternRequest(BaseModel):
    description: str


class PatternResponse(BaseModel):
    pattern: Pattern


def create_app(write_pattern: Callable[[str], Pattern] = write_sample_pattern) -> FastAPI:
    """Build the app around whatever turns a description into a pattern."""
    app = FastAPI(title="Fletcher")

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

    return app
