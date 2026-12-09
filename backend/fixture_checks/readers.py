"""File readers for the pack checks (NFR7.2). They read, hash and parse; they decide nothing.

Everything here returns plain data. Policy (is the marker there, is the arithmetic right, is the file
allowed) lives in the pure modules. This module imports no pure policy module, never raises a policy
error, and never lets a document's text into an error message.
"""

from __future__ import annotations

import csv
import hashlib
import io
from collections.abc import Sequence
from pathlib import Path
from typing import Any, NamedTuple

import yaml

# Text layouts shared with the generator, so that what it draws is what the checks parse.
FIELD_LABELS: dict[str, str] = {
    "Supplier GSTIN": "supplierGstin",
    "Buyer GSTIN": "buyerGstin",
    "Invoice Number": "invoiceNumber",
    "Invoice Date": "invoiceDate",
    "PO Reference": "poReference",
    "PO Date": "poDate",
    "PO Valid Till": "poValidTill",
    "Currency": "currency",
    "Payment Due": "paymentDueDate",
    "Taxable Total": "taxableTotal",
    "Tax Total": "taxTotal",
    "Grand Total": "invoiceTotal",
    "Challan Number": "challanNumber",
    "Delivery Date": "deliveryDate",
    "GRN Number": "grnNumber",
    "Receipt Date": "receiptDate",
}
LINE_COLUMNS: dict[str, str] = {
    "Line": "lineRef",
    "Description": "description",
    "Unit": "unit",
    "Quantity": "quantity",
    "Unit Price": "unitPrice",
    "Line Total": "lineTotal",
    "Tax Rate": "taxRate",
    "Tax Amount": "taxAmount",
    "Delivered Quantity": "deliveredQuantity",
    "Received Quantity": "receivedQuantity",
}
CELL_SEPARATOR = " | "
LABEL_SEPARATOR = ": "
TEXT_LIMIT_BYTES = 2 * 1024 * 1024


class ReadError(Exception):
    """A file could not be read. The message never contains file content."""


class RepoEntry(NamedTuple):
    path: str
    head: bytes
    sha256: str


class FileInfo(NamedTuple):
    name: str
    size: int
    sha256: str


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as handle:
            for block in iter(lambda: handle.read(1 << 20), b""):
                digest.update(block)
    except OSError as error:
        raise ReadError("file not readable") from error
    return digest.hexdigest()


def read_bytes(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except OSError as error:
        raise ReadError("file not readable") from error


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise ReadError("file not readable as UTF-8 text") from error


def read_yaml(path: Path) -> object:
    try:
        loaded: object = yaml.safe_load(read_text(path))
    except yaml.YAMLError as error:
        raise ReadError("file is not valid YAML") from error
    return loaded


def list_files(folder: Path) -> list[FileInfo]:
    """The regular files directly inside ``folder`` with size and hash, sorted by name."""
    try:
        entries = sorted(p for p in folder.iterdir() if p.is_file())
    except OSError as error:
        raise ReadError("folder not readable") from error
    return [FileInfo(p.name, p.stat().st_size, sha256_file(p)) for p in entries]


def list_folders(folder: Path) -> list[str]:
    """Names of the folders directly inside ``folder``, sorted."""
    try:
        return sorted(p.name for p in folder.iterdir() if p.is_dir())
    except OSError as error:
        raise ReadError("folder not readable") from error


def read_repo_entries(root: Path, paths: Sequence[str], head_bytes: int = 16) -> list[RepoEntry]:
    """First bytes and hash of each listed file that exists under ``root``; missing files are skipped."""
    entries: list[RepoEntry] = []
    for relative in paths:
        path = root / relative
        if not path.is_file():
            continue
        with path.open("rb") as handle:
            head = handle.read(head_bytes)
        entries.append(RepoEntry(relative, head, sha256_file(path)))
    return entries


def read_text_for_scan(path: Path, limit: int = TEXT_LIMIT_BYTES) -> str | None:
    """The text of a small text file, or None for a binary or oversized one."""
    try:
        if path.stat().st_size > limit:
            return None
        data = path.read_bytes()
    except OSError:
        return None
    if b"\x00" in data:
        return None
    return data.decode("utf-8", errors="replace")


def parse_document_text(text: str) -> dict[str, Any]:
    """Split a labelled document into ``fields`` (header and totals) and ``lines`` (table rows).

    A line with ``" | "`` is a table row; the first one is the column header. Any other line with
    ``": "`` whose label is a known field label is a field. Everything else (marker, title, party names)
    is ignored.
    """
    fields: dict[str, str] = {}
    lines: list[dict[str, str]] = []
    columns: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if CELL_SEPARATOR in line:
            cells = line.split(CELL_SEPARATOR)
            if cells[0] == "Line":
                columns = [LINE_COLUMNS.get(cell, "") for cell in cells]
            else:
                lines.append({columns[i]: cell for i, cell in enumerate(cells) if i < len(columns)})
            continue
        label, separator, value = line.partition(LABEL_SEPARATOR)
        if separator and label in FIELD_LABELS:
            fields[FIELD_LABELS[label]] = value
    return {"fields": fields, "lines": lines}


def printed_field_keys(role: str, parsed: dict[str, Any]) -> list[str]:
    """The ground-truth field keys a parsed document prints."""
    keys = [f"{role}.{name}" for name in parsed["fields"]]
    for line in parsed["lines"]:
        ref = line.get("lineRef", "")
        keys += [f"{role}.line.{ref}.{name}" for name in line if name]
    return keys


def parse_csv_text(text: str) -> list[dict[str, str]]:
    """Rows of a CSV file whose first line is the marker; keys come from the header row."""
    body = text.split("\n", 1)[1] if "\n" in text else ""
    return [dict(row) for row in csv.DictReader(io.StringIO(body))]


def read_png_text(data: bytes) -> str | None:
    """Joined text of the tEXt chunks of a PNG, or None when there are none."""
    texts: list[str] = []
    position = 8
    while position + 8 <= len(data):
        length = int.from_bytes(data[position : position + 4], "big")
        kind = data[position + 4 : position + 8]
        body = data[position + 8 : position + 8 + length]
        if kind == b"tEXt":
            texts.append(body.split(b"\x00", 1)[-1].decode("latin-1"))
        position += 12 + length
    return "\n".join(texts) if texts else None


def read_jpeg_comment(data: bytes) -> str | None:
    """Joined text of the COM segments of a JPEG, or None when there are none."""
    comments: list[str] = []
    position = 2
    while position + 4 <= len(data) and data[position] == 0xFF:
        marker = data[position + 1]
        if marker == 0xDA:
            break
        length = int.from_bytes(data[position + 2 : position + 4], "big")
        if marker == 0xFE:
            comments.append(data[position + 4 : position + 2 + length].decode("latin-1"))
        position += 2 + length
    return "\n".join(comments) if comments else None
