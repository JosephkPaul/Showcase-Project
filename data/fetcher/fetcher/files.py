"""Reads the text inside a downloaded zip file."""

import gzip
import re
import zipfile
from collections.abc import Iterator
from pathlib import Path


class LayoutChanged(Exception):
    """The file does not look the way the pipeline expects."""


def decode(line: bytes) -> str:
    """Most text is UTF-8, but some older rows use the Windows character set."""
    try:
        return line.decode("utf-8")
    except UnicodeDecodeError:
        return line.decode("cp1252", errors="replace")


def read_lines(zip_path: Path) -> Iterator[str]:
    with zipfile.ZipFile(zip_path) as archive:
        members = [m for m in archive.namelist() if m.lower().endswith(".txt")]
        if not members:
            raise LayoutChanged(f"{zip_path.name} contains no text file")
        for member in members:
            with archive.open(member) as text:
                for line in text:
                    if line := line.rstrip(b"\r\n"):
                        yield decode(line)


def describe(zip_path: Path, min_columns: int, added_column: int | None = None) -> dict:
    """The number of rows and the newest date. Refuses the file if most rows are too short."""
    rows = short = 0
    newest = ""
    for line in read_lines(zip_path):
        values = line.split("\t")
        rows += 1
        short += len(values) < min_columns
        if added_column is not None and added_column < len(values):
            if re.fullmatch(r"\d{8}", values[added_column]):
                newest = max(newest, values[added_column])
    if rows == 0:
        raise LayoutChanged(f"{zip_path.name} is empty")
    if short > rows / 2:
        raise LayoutChanged(f"{short} of {rows} rows have fewer than {min_columns} columns")
    return {"rows": rows, "newest": newest or None}


def write_gzip(zip_path: Path, target: Path) -> None:
    """Databricks can read gzip directly, but not zip."""
    with gzip.open(target, "wt", encoding="utf-8", newline="\n") as out:
        for line in read_lines(zip_path):
            out.write(line + "\n")
