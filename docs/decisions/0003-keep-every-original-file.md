# Decision 3: keep every original file

**Decision:** the fetcher saves each changed NHTSA file untouched, with a small description next to it, before anything else reads it. The same code writes to a Databricks volume or to any S3 storage. Locally, the S3 storage is SeaweedFS.

## Options

1. Load the files straight into tables.
2. Keep the originals in a Databricks volume only.
3. Keep the originals through one small storage layer that supports a volume and S3.

## Why option 3

- **NHTSA replaces its files every day.** Yesterday's version is gone. Without our own copies, a wrong result could never be traced to the file that caused it, and a bug in our code could not be repaired by reading the files again.
- **The description is written last.** It holds the web address, row count and checksum. If a download stops halfway, there is no description, so the incomplete copy is ignored.
- **S3 keeps the project portable.** Every test runs on both kinds of storage, so moving to a cloud bucket later means changing an address, not code.

### Why SeaweedFS for local S3

| Option | Finding |
| --- | --- |
| MinIO | The usual choice for years, but its open source version is now in maintenance mode |
| Garage | Light, but AGPL licensed and covers less of the S3 API |
| Ceph | Proven at large scale, far too heavy for one laptop |
| **SeaweedFS** | Active, Apache 2.0 licensed, one container, broad S3 support |

## What it costs

About 140 MB for each version of the three files, plus one more library.

## When to choose differently

If a source keeps its own history, or files are too large to store twice, keep only checksums and addresses.

## Sources

- [MinIO enters maintenance mode](https://www.infoq.com/news/2025/12/minio-s3-api-alternatives), InfoQ
- [SeaweedFS](https://github.com/seaweedfs/seaweedfs)
