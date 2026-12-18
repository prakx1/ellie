"""Bounded model input with resumable pieces of an oversized JSONL record."""

from dataclasses import dataclass
import hashlib
import json

from .privacy import _model_line


@dataclass
class Checkpoint:
    text: str
    end: int
    fragment: dict | None = None
    source: dict | None = None


def _digest(value):
    return hashlib.sha256(value).hexdigest()


def _fragment(line, projected, start, resume, budget):
    text = projected.decode("utf-8")
    identity = {"record_start": start, "record_end": start + len(line),
                "source_sha256": _digest(line), "projection_sha256": _digest(projected)}
    position = 0
    if resume is not None:
        position = resume.get("text_offset")
        if (any(resume.get(key) != value for key, value in identity.items())
                or isinstance(position, bool) or not isinstance(position, int)
                or not 0 < position < len(text)):
            raise ValueError("unfinished transcript record changed or its fragment cursor is invalid")

    def encode(end):
        return (json.dumps({"type": "ellie_record_fragment", "record_start": start,
            "record_end": identity["record_end"], "record_sha256": identity["source_sha256"],
            "text_start": position, "text_end": end, "text_length": len(text),
            "final": end == len(text), "text": text[position:end]}, ensure_ascii=False) + "\n").encode("utf-8")

    # At least one byte is needed per character, before JSON escaping/metadata.
    low, high = position, min(len(text), position + budget)
    while low < high:
        middle = (low + high + 1) // 2
        if len(encode(middle)) <= budget:
            low = middle
        else:
            high = middle - 1
    if low == position:
        raise ValueError("checkpoint budget is too small for a transcript fragment")
    value = encode(low).decode("utf-8")
    if low == len(text):
        return Checkpoint(value, identity["record_end"], source=identity)
    return Checkpoint(value, start, {**identity, "text_offset": low}, identity)


def verify_checkpoint(path, checkpoint):
    """Do not commit a fragment if its source changed during the model call."""
    source = checkpoint.source
    if source is not None:
        with path.open("rb") as stream:
            stream.seek(source["record_start"])
            raw = stream.read(source["record_end"] - source["record_start"])
        if _digest(raw) != source["source_sha256"]:
            raise ValueError("unfinished transcript record changed during extraction; checkpoint not advanced")


def read_checkpoint(path, offset=0, *, upto=None, max_bytes=1_048_576, fragment=None):
    """Return model text, a completed-record byte cursor and optional continuation.

    Projection and redaction happen on the complete record before any split.
    Fragment offsets count Unicode characters in that exact projected record;
    hashes prevent applying them to a changed source or projection.
    """
    if (isinstance(offset, bool) or not isinstance(offset, int) or offset < 0
            or isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes <= 0
            or upto is not None and (isinstance(upto, bool) or not isinstance(upto, int) or upto < offset)):
        raise ValueError("invalid transcript checkpoint bounds")
    if fragment is not None and not isinstance(fragment, dict):
        raise ValueError("invalid transcript fragment cursor")
    chunks, used = [], 0
    with path.open("rb") as stream:
        if offset:
            stream.seek(offset - 1)
            if stream.read(1) != b"\n":
                raise ValueError("transcript cursor is not at a JSONL record boundary")
        stream.seek(offset)
        boundary = path.stat().st_size if upto is None else upto
        while stream.tell() < boundary:
            start = stream.tell()
            line = stream.readline(boundary - start)
            if not line or not line.endswith(b"\n"):
                raise ValueError("transcript ends with an incomplete JSONL record; retry after it is written")
            projected = _model_line(line)
            if fragment is not None or len(projected) > max_bytes:
                if chunks:
                    return Checkpoint(b"".join(chunks).decode("utf-8"), start)
                return _fragment(line, projected, start, fragment, max_bytes)
            if used + len(projected) > max_bytes:
                return Checkpoint(b"".join(chunks).decode("utf-8"), start)
            chunks.append(projected)
            used += len(projected)
        if fragment is not None:
            raise ValueError("unfinished transcript record is unavailable")
        return Checkpoint(b"".join(chunks).decode("utf-8"), stream.tell())
