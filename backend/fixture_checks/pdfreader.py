"""PDF reader over ``pypdf`` (NFR2.4, NFR7.2). It returns plain data and decides nothing.

``describe_pdf`` walks the object graph the way a viewer would reach it: from the trailer, through every
dictionary, array and stream dictionary, following indirect references (each at most once, which stops
reference cycles) and with a depth limit and a node limit. Action chains (``/Next``) are reached because
they are ordinary dictionary entries. The result is judged by ``pdfpolicy``.
"""

from __future__ import annotations

import io

from pypdf import PdfReader
from pypdf.generic import ArrayObject, DictionaryObject, IndirectObject, NameObject

MAX_DEPTH = 100
MAX_NODES = 200_000


class ReadError(Exception):
    """The file could not be read as a PDF."""


def _open(data: bytes) -> PdfReader:
    try:
        return PdfReader(io.BytesIO(data))
    except Exception as error:  # pypdf raises many types on damaged input
        raise ReadError("not readable as a PDF") from error


def describe_pdf(data: bytes) -> dict[str, object]:
    """Plain description of a PDF's features for ``pdfpolicy``; never raises on damaged input."""
    keys: set[str] = set()
    subtypes: set[str] = set()
    actions: set[str] = set()
    named: set[str] = set()
    description: dict[str, object] = {
        "keys": keys,
        "annotation_subtypes": subtypes,
        "action_types": actions,
        "named_actions": named,
        "encrypted": False,
        "walk_complete": False,
    }
    try:
        reader = _open(data)
        description["encrypted"] = bool(reader.is_encrypted)
        for name in reader.trailer:
            keys.add(str(name).lstrip("/"))
        if reader.is_encrypted:
            description["walk_complete"] = True  # refused on /Encrypt; nothing readable to walk
            return description
        _walk(reader, keys, subtypes, actions, named)
        description["walk_complete"] = True
    except Exception:  # damaged input: stay incomplete so that it is refused
        description["walk_complete"] = False
    return description


def _walk(
    reader: PdfReader, keys: set[str], subtypes: set[str], actions: set[str], named: set[str]
) -> None:
    visited: set[tuple[int, int]] = set()
    stack: list[tuple[object, int]] = [(reader.trailer, 0)]
    nodes = 0
    while stack:
        item, depth = stack.pop()
        nodes += 1
        if depth > MAX_DEPTH or nodes > MAX_NODES:
            raise ReadError("walk limit reached")
        if isinstance(item, IndirectObject):
            marker = (item.idnum, item.generation)
            if marker in visited:
                continue
            visited.add(marker)
            item = item.get_object()
        if isinstance(item, DictionaryObject):
            for name, value in item.items():
                keys.add(str(name).lstrip("/"))
                stack.append((value, depth + 1))
            _note(item, subtypes, actions, named)
        elif isinstance(item, ArrayObject):
            stack.extend((value, depth + 1) for value in item)


def _note(item: DictionaryObject, subtypes: set[str], actions: set[str], named: set[str]) -> None:
    subtype = item.get("/Subtype")
    if isinstance(subtype, NameObject):
        subtypes.add(str(subtype).lstrip("/"))
    kind = item.get("/S")
    if isinstance(kind, NameObject):
        actions.add(str(kind).lstrip("/"))
        target = item.get("/N")
        if str(kind) == "/Named" and isinstance(target, NameObject):
            named.add(str(target).lstrip("/"))


def read_pdf_pages_text(data: bytes) -> list[str]:
    """The text layer of each page."""
    reader = _open(data)
    try:
        return [page.extract_text() for page in reader.pages]
    except Exception as error:
        raise ReadError("text layer not readable") from error


def read_pdf_subject(data: bytes) -> str | None:
    """The /Subject of the document information, or None."""
    reader = _open(data)
    metadata = reader.metadata
    return None if metadata is None else metadata.subject
