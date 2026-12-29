"""The two jobs: fetch (NHTSA to archive) and publish (archive to Databricks)."""

import hashlib
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Protocol

import httpx

from fetcher.archive import Archive
from fetcher.files import count_rows, write_gzip
from fetcher.sources import Source


class Landing(Protocol):
    """Where Databricks picks up new files."""

    def exists(self, path: str) -> bool: ...

    def upload(self, local: Path, path: str) -> None: ...


def fetch(source: Source, archive: Archive, http: httpx.Client, now: datetime) -> str:
    previous = archive.latest(source.name)
    headers = {"If-None-Match": previous["etag"]} if previous and previous["etag"] else {}

    with tempfile.TemporaryDirectory() as folder:
        zip_path = Path(folder) / "original.zip"
        digest = hashlib.sha256()
        with http.stream("GET", source.url, headers=headers) as response:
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
                "url": source.url,
                "sha256": sha256,
                "bytes": zip_path.stat().st_size,
                "rows": count_rows(zip_path, source.min_columns),
                "etag": response.headers.get("etag"),
                "last_modified": response.headers.get("last-modified"),
            },
        )
    return "saved"


def publish(source: Source, archive: Archive, landing: Landing) -> str:
    manifest = archive.latest(source.name)
    if manifest is None:
        return "nothing to publish"

    path = f"{source.dataset}/{source.name}/{manifest['snapshot']}.txt.gz"
    if landing.exists(path):
        return "already published"

    with tempfile.TemporaryDirectory() as folder:
        zip_path = Path(folder) / "original.zip"
        gzip_path = Path(folder) / "rows.txt.gz"
        archive.download(manifest, zip_path)
        write_gzip(zip_path, gzip_path)
        landing.upload(gzip_path, path)
    return "published"
