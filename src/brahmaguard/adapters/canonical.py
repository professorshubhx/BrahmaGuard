"""Bounded canonical JSON readers. Diagnostics never include input contents."""
import json
from hashlib import sha256
from pathlib import Path
from typing import TypeVar

from pydantic import ValidationError

from ..models import Result, StrictModel

MAX_BYTES = 25 * 1024 * 1024
MAX_ROWS = 10_000
T = TypeVar("T", bound=StrictModel)


class InputError(Exception):
    verdict = "INCOMPLETE"
    exit_code = 3

    def __init__(self, file: str, reason: str, line: int | None = None):
        self.file, self.reason, self.line = file, reason, line
        location = f"{file}:{line}" if line else file
        super().__init__(f"{location}: {reason}")


def read_bytes(path: Path, label: str, hashes: dict[str, str]) -> bytes:
    try:
        with path.open("rb") as stream:
            data = stream.read(MAX_BYTES + 1)
    except (OSError, ValueError):
        raise InputError(label, "cannot read file") from None
    if len(data) > MAX_BYTES:
        raise InputError(label, "file exceeds size limit")
    hashes[label] = sha256(data).hexdigest()
    return data


class DuplicateKey(ValueError):
    pass


def _unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise DuplicateKey
        obj[key] = value
    return obj


def parse(data: bytes, model: type[T], label: str, line: int | None = None) -> T:
    try:
        obj = json.loads(data.decode("utf-8"), object_pairs_hook=_unique)
        return model.model_validate(obj)
    except UnicodeDecodeError as exc:
        raise InputError(label, "invalid UTF-8", line or data.count(b"\n", 0, exc.start)+1) from None
    except DuplicateKey:
        reason = "duplicate JSON key"
    except json.JSONDecodeError as exc:
        raise InputError(label, "malformed JSON", line or exc.lineno) from None
    except ValidationError as exc:
        error = exc.errors(include_input=False, include_context=False)[0]
        # Never interpolate dynamic keys or values from validation errors.
        loc = error["loc"]
        field = loc[0] if loc and loc[0] in model.model_fields else "document"
        reason = f"invalid {field} ({error['type']})"
    except (ValueError, RecursionError, OverflowError):
        reason = "invalid or excessively nested JSON"
    raise InputError(label, reason, line)


def rows(data: bytes, label: str):
    from io import BytesIO

    for number, raw in enumerate(BytesIO(data), 1):
        if number > MAX_ROWS:
            raise InputError(label, "too many rows", number)
        yield number, parse(raw, Result, label, number)
