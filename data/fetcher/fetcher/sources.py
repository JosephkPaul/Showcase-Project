"""The public files we download. Layouts: CMPL.txt and RCL.txt on the NHTSA site."""

from dataclasses import dataclass
from datetime import date

BASE_URL = "https://static.nhtsa.gov/odi/ffdd"


@dataclass(frozen=True)
class Source:
    name: str
    dataset: str
    # The newest name first. The next one counts only while the first does not exist yet.
    urls: tuple[str, ...]
    # Fewer columns than this means the layout changed, so the file is refused.
    min_columns: int
    # The column that says when a row was added, counted from 0. Only for files that still grow.
    added_column: int | None = None


def five_years(first: int, today: date) -> tuple[str, ...]:
    """The name of a file with the complaints of five years, such as 2020-2024.

    The name of the newest file changes every January: 2025-2026 becomes 2025-2027. The old name
    gets no new rows, or disappears, so a fixed name would work for one year only.
    """
    last = min(first + 4, today.year)
    years = [last, last - 1] if first < last == today.year else [last]
    return tuple(f"{BASE_URL}/cmpl/COMPLAINTS_RECEIVED_{first}-{year}.zip" for year in years)


def sources(today: date) -> list[Source]:
    newest = today.year // 5 * 5
    return [
        *(
            Source(f"complaints_{first}_{first + 4}", "complaints", five_years(first, today), 51)
            for first in range(2015, newest, 5)
        ),
        Source(f"complaints_from_{newest}", "complaints", five_years(newest, today), 51, 15),
        Source("recalls_post_2010", "recalls", (f"{BASE_URL}/rcl/FLAT_RCL_POST_2010.zip",), 29, 16),
    ]
