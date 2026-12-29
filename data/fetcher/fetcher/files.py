"""Reads the text inside a downloaded zip file."""

import gzip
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


def count_rows(zip_path: Path, min_columns: int) -> int:
    """Counts the rows, and refuses the file if most of them are too short."""
    rows = short = 0
    for line in read_lines(zip_path):
        rows += 1
        short += line.count("\t") + 1 < min_columns
    if rows == 0:
        raise LayoutChanged(f"{zip_path.name} is empty")
    if short > rows / 2:
        raise LayoutChanged(f"{short} of {rows} rows have fewer than {min_columns} columns")
    return rows


def write_gzip(zip_path: Path, target: Path) -> None:
    """Databricks can read gzip directly, but not zip."""
    with gzip.open(target, "wt", encoding="utf-8", newline="\n") as out:
        for line in read_lines(zip_path):
            out.write(line + "\n")
