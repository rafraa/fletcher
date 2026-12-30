"""Read the patterns written by prepare_patterns."""

import json
from collections.abc import Iterator
from pathlib import Path

from fletcher.pattern import Pattern
from pydantic import BaseModel


class DatasetPattern(BaseModel):
    """A pattern and where it comes from."""

    performance: str
    first_bar: int
    style: str
    pattern: Pattern


def read_patterns(path: Path, bars: int | None = None) -> Iterator[DatasetPattern]:
    """Every pattern in the file, or only those of one length."""
    with open(path, encoding="utf-8") as file:
        for line in file:
            record = json.loads(line)
            if bars is None or record["pattern"]["bars"] == bars:
                yield DatasetPattern.model_validate(record)
