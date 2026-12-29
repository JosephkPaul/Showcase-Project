"""The raw archive: one untouched copy of every version of every file."""

import json
from pathlib import Path

from botocore.exceptions import ClientError


class Archive:
    def __init__(self, s3, bucket: str):
        self.s3 = s3
        self.bucket = bucket

    def prepare(self) -> None:
        try:
            self.s3.head_bucket(Bucket=self.bucket)
        except ClientError as error:
            if error.response["ResponseMetadata"]["HTTPStatusCode"] != 404:
                raise
            self.s3.create_bucket(Bucket=self.bucket)

    def latest(self, source: str) -> dict | None:
        """The manifest of the newest complete snapshot. Snapshot names sort by time."""
        pages = self.s3.get_paginator("list_objects_v2").paginate(
            Bucket=self.bucket, Prefix=f"{source}/"
        )
        keys = [o["Key"] for page in pages for o in page.get("Contents", [])]
        manifests = sorted(k for k in keys if k.endswith("/manifest.json"))
        if not manifests:
            return None
        return json.load(self.s3.get_object(Bucket=self.bucket, Key=manifests[-1])["Body"])

    def save(self, zip_path: Path, manifest: dict) -> None:
        folder = f"{manifest['source']}/{manifest['snapshot']}"
        self.s3.upload_file(str(zip_path), self.bucket, f"{folder}/original.zip")
        # Written last: a snapshot without a manifest is incomplete and is ignored.
        self.s3.put_object(
            Bucket=self.bucket,
            Key=f"{folder}/manifest.json",
            Body=json.dumps(manifest, indent=2).encode(),
        )

    def download(self, manifest: dict, target: Path) -> None:
        key = f"{manifest['source']}/{manifest['snapshot']}/original.zip"
        self.s3.download_file(self.bucket, key, str(target))
