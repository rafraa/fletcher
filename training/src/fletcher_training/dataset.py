"""The patterns written by prepare_patterns, and the splits they are in."""

import json
from collections.abc import Iterator
from pathlib import Path

from fletcher.pattern import Pattern
from fletcher.remi import as_text_holds_it
from pydantic import BaseModel

SPLITS = ("train", "validation")
SEALED = "test"


class DatasetPattern(BaseModel):
    """A pattern and where it comes from."""

    performance: str
    first_bar: int
    style: str
    pattern: Pattern


def read_patterns(path: Path, bars: int | None = None) -> Iterator[DatasetPattern]:
    """Every pattern in the file, or only those of one length, as the model's text holds them.

    Rounding to the text moves hits by up to 1/12 of a step, which is enough to turn a laid-back
    pattern into an ordinary one. The model only ever sees the rounded pattern, so that is the one
    to measure.
    """
    with open(path, encoding="utf-8") as file:
        for line in file:
            record = json.loads(line)
            if bars is None or record["pattern"]["bars"] == bars:
                one = DatasetPattern.model_validate(record)
                yield one.model_copy(update={"pattern": as_text_holds_it(one.pattern)})
