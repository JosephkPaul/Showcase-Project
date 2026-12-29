import argparse
import os
import sys
from datetime import UTC, datetime

import boto3
import httpx

from fetcher.archive import Archive
from fetcher.jobs import fetch, publish
from fetcher.sources import SOURCES


def open_archive() -> Archive:
    # The defaults match docker-compose.yml and only work on this computer.
    s3 = boto3.client(
        "s3",
        endpoint_url=os.environ.get("ARCHIVE_ENDPOINT") or "http://127.0.0.1:8333",
        aws_access_key_id=os.environ.get("ARCHIVE_ACCESS_KEY") or "local-dev",
        aws_secret_access_key=os.environ.get("ARCHIVE_SECRET_KEY") or "local-dev-only",
        region_name="us-east-1",
    )
    archive = Archive(s3, os.environ.get("ARCHIVE_BUCKET") or "raw-archive")
    archive.prepare()
    return archive


def main() -> None:
    parser = argparse.ArgumentParser(prog="fetcher")
    parser.add_argument("job", choices=["fetch", "publish"])
    job = parser.parse_args().job

    archive = open_archive()
    failed = False
    if job == "fetch":
        http = httpx.Client(
            transport=httpx.HTTPTransport(retries=3), timeout=60, follow_redirects=True
        )

        def run(source):
            return fetch(source, archive, http, datetime.now(UTC))
    else:
        from databricks.sdk import WorkspaceClient

        from fetcher.databricks import VolumeLanding

        root = os.environ.get("LANDING_VOLUME") or "/Volumes/workspace/bronze/landing"
        landing = VolumeLanding(WorkspaceClient(), root)

        def run(source):
            return publish(source, archive, landing)

    for source in SOURCES:
        # One broken source must not stop the others, but the job still reports failure.
        try:
            print(f"{source.name}: {run(source)}")
        except Exception as error:
            failed = True
            print(f"{source.name}: FAILED: {error}", file=sys.stderr)
    sys.exit(failed)
