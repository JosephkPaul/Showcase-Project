import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path

import fsspec
import httpx

from fetcher.archive import Archive
from fetcher.jobs import check_age, fetch, publish
from fetcher.sources import sources


def main() -> None:
    parser = argparse.ArgumentParser(prog="fetcher")
    parser.add_argument("--archive", required=True, help="s3://bucket or a folder")
    parser.add_argument("--landing", required=True, type=Path, help="folder Auto Loader reads")
    options = parser.parse_args()

    archive = Archive(*fsspec.url_to_fs(options.archive))
    transport = httpx.HTTPTransport(retries=3)
    now = datetime.now(UTC)
    failed = []
    with httpx.Client(transport=transport, timeout=60, follow_redirects=True) as http:
        for source in sources(now.date()):
            # One broken source must not stop the others, but the job still reports failure.
            try:
                fetched = fetch(source, archive, http, now)
                print(f"{source.name}: {fetched}, {publish(source, archive, options.landing)}")
                check_age(source, archive, now.date())
            except Exception as error:
                failed.append(source.name)
                print(f"{source.name}: FAILED: {error}", file=sys.stderr)
    if failed:
        raise SystemExit(f"Failed: {', '.join(failed)}")
