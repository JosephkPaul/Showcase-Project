"""The public files we download. Layouts: CMPL.txt and RCL.txt on the NHTSA site."""

from dataclasses import dataclass

BASE_URL = "https://static.nhtsa.gov/odi/ffdd"


@dataclass(frozen=True)
class Source:
    name: str
    dataset: str
    url: str
    # Fewer columns than this means the layout changed, so the file is refused.
    min_columns: int


SOURCES = [
    Source(
        "complaints_2015_2019",
        "complaints",
        f"{BASE_URL}/cmpl/COMPLAINTS_RECEIVED_2015-2019.zip",
        51,
    ),
    Source(
        "complaints_2020_2024",
        "complaints",
        f"{BASE_URL}/cmpl/COMPLAINTS_RECEIVED_2020-2024.zip",
        51,
    ),
    Source(
        "complaints_2025_2026",
        "complaints",
        f"{BASE_URL}/cmpl/COMPLAINTS_RECEIVED_2025-2026.zip",
        51,
    ),
    Source("recalls_post_2010", "recalls", f"{BASE_URL}/rcl/FLAT_RCL_POST_2010.zip", 29),
]
