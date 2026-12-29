"""The raw archive: one untouched copy of every version of every file.

The same code works on S3 storage (s3://bucket) and on a folder, such as a Databricks volume.
"""

import json
from pathlib import Path

from fsspec import AbstractFileSystem


class Archive:
    def __init__(self, files: AbstractFileSystem, root: str):
        self.files = files
        self.root = root

    def latest(self, source: str) -> dict | None:
        """The manifest of the newest complete snapshot. Snapshot names sort by time."""
        manifests = sorted(self.files.glob(f"{self.root}/{source}/*/manifest.json"))
        return json.loads(self.files.cat_file(manifests[-1])) if manifests else None

    def original(self, manifest: dict) -> str:
        return f"{self.root}/{manifest['source']}/{manifest['snapshot']}/original.zip"

    def save(self, zip_path: Path, manifest: dict) -> None:
        original = self.original(manifest)
        folder = original.rpartition("/")[0]
        self.files.makedirs(folder, exist_ok=True)
        self.files.put_file(str(zip_path), original)
        # Written last: a snapshot without a manifest is incomplete and is ignored.
        self.files.pipe_file(f"{folder}/manifest.json", json.dumps(manifest, indent=2).encode())

    def download(self, manifest: dict, target: Path) -> None:
        self.files.get_file(self.original(manifest), str(target))
