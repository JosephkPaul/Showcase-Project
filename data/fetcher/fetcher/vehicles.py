"""How many vehicles of each model were built: reported by the makers, published by NHTSA.

There is no file for it, only an API with one answer for each maker and quarter. We write them into
one text file inside a zip, so every later step treats it like the files of the other sources.
"""

import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

API = "https://api.nhtsa.gov/ewr"
# The names in the answers. The pipeline knows this order too, see recall_radar/layouts.py.
FIELDS = ["make", "model", "modelYear", "typeCode", "platform", "fuelPropulsionSystem"]
COLUMNS = ["manufacturer", "year", "quarter", *FIELDS, "totalProduction"]
# One year. Every report repeats ten model years, but some leave a part of them out.
REPORTS = 4


def read(http: httpx.Client, url: str) -> list[dict]:
    response = http.get(url)
    response.raise_for_status()
    return response.json()["results"]


def last_reports(http: httpx.Client, url: str) -> list[list]:
    """All lines of the newest reports of one maker. The pipeline finds the most complete one."""
    [maker] = read(http, url)
    reports = sorted(
        (period["year"], period["quarter"], report["reportUrl"])
        for period in maker.get("productions") or []
        for report in period["reports"]
        # Cars, vans and light trucks. Buses, motorcycles and trailers have reports of their own.
        if report["categoryCode"] == "L"
    )
    return [
        [maker["name"], year, quarter, *(row.get(name) for name in COLUMNS[3:])]
        for year, quarter, address in reports[-REPORTS:]
        for row in read(http, address)
    ]


def collect(http: httpx.Client, url: str, target: Path) -> None:
    makers = [f"{url}/manufacturers/{maker['id']}" for maker in read(http, f"{url}/manufacturers")]
    # Only a few questions at once, because this server belongs to everybody.
    with ThreadPoolExecutor(4) as pool:
        reports = pool.map(lambda address: last_reports(http, address), makers)
        lines = sorted("\t".join(map(clean, row)) for rows in reports for row in rows)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        # A fixed date, so the same answers give the same file, and it is not stored twice.
        entry = zipfile.ZipInfo("VEHICLES_BUILT.txt", date_time=(2000, 1, 1, 0, 0, 0))
        archive.writestr(entry, "\n".join(lines), zipfile.ZIP_DEFLATED)


def clean(value) -> str:
    """A tab or a line break inside a name would look like the next column or row."""
    return " ".join(str("" if value is None else value).split())
