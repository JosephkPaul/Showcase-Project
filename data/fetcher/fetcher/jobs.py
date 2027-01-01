"""The two steps: fetch (NHTSA to archive) and publish (archive to the landing folder)."""

import hashlib
import shutil
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

import httpx

from fetcher.archive import Archive
from fetcher.files import describe, write_gzip
from fetcher.sources import Source

# New complaints and recalls arrive every week. A longer silence means that we read an old file.
LONGEST_SILENCE = timedelta(days=21)


class NothingNew(Exception):
    """The newest row is too old. The file may have moved, and its old copy never changes."""


def current_url(source: Source, http: httpx.Client) -> str:
    """The first name that exists. In January, the new name can take some days to appear."""
    for url in source.urls[:-1]:
        if http.head(url).status_code != httpx.codes.NOT_FOUND:
            return url
    return source.urls[-1]


def fetch(source: Source, archive: Archive, http: httpx.Client, now: datetime) -> str:
    url = current_url(source, http)
    previous = archive.latest(source.name)
    known = previous and previous["url"] == url and previous["etag"]
    headers = {"If-None-Match": previous["etag"]} if known else {}

    with tempfile.TemporaryDirectory() as folder:
        zip_path = Path(folder) / "original.zip"
        digest = hashlib.sha256()
        with http.stream("GET", url, headers=headers) as response:
            if response.status_code == httpx.codes.NOT_MODIFIED:
                return "unchanged"
            response.raise_for_status()
            with zip_path.open("wb") as out:
                for chunk in response.iter_bytes():
                    digest.update(chunk)
                    out.write(chunk)

        sha256 = digest.hexdigest()
        if previous and previous["sha256"] == sha256:
            return "unchanged"

        archive.save(
            zip_path,
            {
                "source": source.name,
                "dataset": source.dataset,
                "snapshot": now.strftime("%Y%m%dT%H%M%SZ"),
                "url": url,
                "sha256": sha256,
                "bytes": zip_path.stat().st_size,
                **describe(zip_path, source.min_columns, source.added_column),
                "etag": response.headers.get("etag"),
                "last_modified": response.headers.get("last-modified"),
            },
        )
    return "saved"


def check_age(source: Source, archive: Archive, today: date) -> None:
    """A file that stops growing looks like a file without news, so its age is checked too."""
    newest = (archive.latest(source.name) or {}).get("newest")
    if newest and today - datetime.strptime(newest, "%Y%m%d").date() > LONGEST_SILENCE:
        raise NothingNew(f"the newest row is from {newest}")


def publish(source: Source, archive: Archive, landing: Path) -> str:
    manifest = archive.latest(source.name)
    if manifest is None:
        return "nothing to publish"

    target = landing / source.dataset / source.name / f"{manifest['snapshot']}.txt.gz"
    if target.exists():
        return "already published"

    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        zip_path = Path(folder) / "original.zip"
        gzip_path = Path(folder) / "rows.txt.gz"
        archive.download(manifest, zip_path)
        write_gzip(zip_path, gzip_path)
        # Auto Loader ignores names that start with "_", so it never sees half a file.
        unfinished = target.with_name(f"_{target.name}")
        shutil.copyfile(gzip_path, unfinished)
        unfinished.rename(target)
    return "published"
