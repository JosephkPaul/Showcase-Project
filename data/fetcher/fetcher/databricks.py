from pathlib import Path

from databricks.sdk import WorkspaceClient
from databricks.sdk.errors import NotFound


class VolumeLanding:
    """A Unity Catalog volume. Sign in first with: databricks auth login"""

    def __init__(self, client: WorkspaceClient, root: str):
        self.client = client
        self.root = root

    def exists(self, path: str) -> bool:
        try:
            self.client.files.get_metadata(f"{self.root}/{path}")
        except NotFound:
            return False
        return True

    def upload(self, local: Path, path: str) -> None:
        with local.open("rb") as contents:
            self.client.files.upload(f"{self.root}/{path}", contents, overwrite=True)
