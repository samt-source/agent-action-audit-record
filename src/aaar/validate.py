"""Check that a record has the right shape."""
import json
import re
from datetime import datetime
from importlib.resources import files
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

_TIMESTAMP = re.compile(
    r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d+))?(Z|[+-]\d\d:\d\d)")
_formats = FormatChecker(formats=())


def parse_time(text: str) -> datetime:
    """Parse a timestamp. A time zone is required so times can be compared."""
    match = _TIMESTAMP.fullmatch(text)
    if not match:
        raise ValueError(f"not a timestamp with a time zone: {text!r}")
    base, fraction, zone = match.groups()
    micros = ((fraction or "") + "000000")[:6]
    return datetime.fromisoformat(
        f"{base}.{micros}{'+00:00' if zone == 'Z' else zone}")


@_formats.checks("date-time", raises=ValueError)
def _is_timestamp(value: Any) -> bool:
    if isinstance(value, str):
        parse_time(value)
    return True


_schema = json.loads(files("aaar").joinpath("schema.json").read_text("utf-8"))
_validator = Draft202012Validator(_schema, format_checker=_formats)


class InvalidRecord(ValueError):
    """The record does not match the schema. ``errors`` lists every problem."""

    def __init__(self, errors: list[str]):
        super().__init__("; ".join(errors))
        self.errors = errors


def validate(record: Any) -> None:
    """Raise ``InvalidRecord`` if the record does not match the schema."""
    errors = [f"{e.json_path}: {e.message}"
              for e in sorted(_validator.iter_errors(record),
                              key=lambda e: e.json_path)]
    if errors:
        raise InvalidRecord(errors)
