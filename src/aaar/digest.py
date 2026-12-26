"""Fingerprints that tie an approval to the exact action that ran."""
import hashlib
import json
from typing import Any


def canonical_bytes(value: Any) -> bytes:
    """Serialize a JSON value the same way every time.

    Keys are sorted, whitespace is removed and text is UTF-8. This is not RFC
    8785: other languages can format floating point numbers differently. Send
    money as strings or integer cents if another system must match the digest.
    """
    _check_keys(value)
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def _check_keys(value: Any) -> None:
    # json.dumps silently turns the key 1 into "1", so two different payloads
    # could share a digest. Refuse instead.
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise TypeError(f"object keys must be strings, got {key!r}")
            _check_keys(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _check_keys(item)


def digest(payload: Any) -> str:
    """Return ``sha256:<hex>`` for a payload.

    Bytes (for example a file's contents) are hashed as they are. Anything
    else must be a JSON value and is serialized with ``canonical_bytes``.
    """
    data = payload if isinstance(payload, bytes) else canonical_bytes(payload)
    return "sha256:" + hashlib.sha256(data).hexdigest()
