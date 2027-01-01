"""Runs the jobs against a real web server and a real S3-compatible store."""

import gzip
import io
import json
import threading
import zipfile
from datetime import UTC, date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from uuid import uuid4

import httpx
import pytest
import s3fs
from fsspec.implementations.local import LocalFileSystem
from testcontainers.core.container import DockerContainer
from testcontainers.core.wait_strategies import HttpWaitStrategy

from fetcher.archive import Archive
from fetcher.files import LayoutChanged
from fetcher.jobs import NothingNew, check_age, fetch, publish
from fetcher.sources import Source, sources
from fetcher.vehicles import COLUMNS, collect

DAY_1 = datetime(2026, 1, 1, tzinfo=UTC)
DAY_2 = datetime(2026, 1, 2, tzinfo=UTC)


def zipped(*lines: bytes) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("ROWS.txt", b"\r\n".join(lines) + b"\r\n")
    return buffer.getvalue()


@pytest.fixture(scope="session")
def s3():
    store = (
        DockerContainer("chrislusf/seaweedfs:4.59")
        .with_command("server -dir=/data -ip.bind=0.0.0.0 -s3")
        .with_env("AWS_ACCESS_KEY_ID", "test")
        .with_env("AWS_SECRET_ACCESS_KEY", "test-only")
        .with_exposed_ports(8333)
        .waiting_for(HttpWaitStrategy(8333, "/healthz"))
    )
    with store:
        yield s3fs.S3FileSystem(
            key="test",
            secret="test-only",
            endpoint_url=f"http://{store.get_container_host_ip()}:{store.get_exposed_port(8333)}",
        )


@pytest.fixture(params=["s3", "folder"])
def archive(request, tmp_path):
    """Every test runs on S3 storage and on a plain folder."""
    if request.param == "folder":
        return Archive(LocalFileSystem(), str(tmp_path / "archive"))
    # The bucket does not exist yet, as on a first run.
    return Archive(request.getfixturevalue("s3"), f"test-{uuid4()}")


@pytest.fixture
def site():
    """A small web server. Tests change site.body, site.etag, site.missing and site.pages."""

    class Handler(BaseHTTPRequestHandler):
        def do_HEAD(self):
            self.send_response(404 if self.path in self.server.missing else 200)
            self.end_headers()

        def do_GET(self):
            server = self.server
            if server.etag and self.headers.get("If-None-Match") == server.etag:
                self.send_response(304)
                self.end_headers()
                return
            self.send_response(server.status)
            if server.etag:
                self.send_header("ETag", server.etag)
            body = server.pages.get(self.path, server.body)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.status, server.etag, server.body = 200, None, zipped(b"1\ta\tb", b"2\tc\td")
    server.missing, server.pages = set(), {}
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()


@pytest.fixture
def source(site):
    return Source("rows", "complaints", (f"http://127.0.0.1:{site.server_port}/rows.zip",), 3)


def test_keeps_the_original_and_describes_it(archive, site, source, tmp_path):
    assert fetch(source, archive, httpx.Client(), DAY_1) == "saved"

    manifest = archive.latest("rows")
    assert manifest["rows"] == 2
    assert manifest["snapshot"] == "20260101T000000Z"
    archive.download(manifest, tmp_path / "copy.zip")
    assert (tmp_path / "copy.zip").read_bytes() == site.body


@pytest.mark.parametrize("etag", [None, '"v1"'])
def test_running_again_saves_nothing_new(archive, site, source, etag):
    site.etag = etag
    fetch(source, archive, httpx.Client(), DAY_1)

    assert fetch(source, archive, httpx.Client(), DAY_2) == "unchanged"
    assert archive.latest("rows")["snapshot"] == "20260101T000000Z"


def test_a_changed_file_becomes_a_second_snapshot(archive, site, source):
    fetch(source, archive, httpx.Client(), DAY_1)
    site.body = zipped(b"1\ta\tb", b"2\tc\td", b"3\te\tf")

    assert fetch(source, archive, httpx.Client(), DAY_2) == "saved"
    assert archive.latest("rows")["rows"] == 3


def test_refuses_a_changed_layout(archive, site, source):
    site.body = zipped(b"1,a,b", b"2,c,d")

    with pytest.raises(LayoutChanged):
        fetch(source, archive, httpx.Client(), DAY_1)
    assert archive.latest("rows") is None


def test_a_server_error_saves_nothing(archive, site, source):
    site.status = 500

    with pytest.raises(httpx.HTTPStatusError):
        fetch(source, archive, httpx.Client(), DAY_1)
    assert archive.latest("rows") is None


def test_publishes_each_snapshot_once_as_utf8(archive, site, source, tmp_path):
    site.body = zipped("1\tcafé\tb".encode(), "2\tcafé\td".encode("cp1252"))
    fetch(source, archive, httpx.Client(), DAY_1)
    landing = tmp_path / "landing"

    assert publish(source, archive, landing) == "published"
    assert publish(source, archive, landing) == "already published"
    [published] = [path for path in landing.rglob("*") if path.is_file()]
    assert published == landing / "complaints/rows/20260101T000000Z.txt.gz"
    assert gzip.open(published, "rt", encoding="utf-8").read() == "1\tcafé\tb\n2\tcafé\td\n"


def names(today: date) -> list[str]:
    """What the newest complaints could be called on that day, without the folder."""
    [newest] = [s for s in sources(today) if s.added_column and s.dataset == "complaints"]
    return [url.rpartition("_")[2] for url in newest.urls]


def test_the_name_of_the_newest_file_follows_the_calendar():
    assert names(date(2026, 12, 31)) == ["2025-2026.zip", "2025-2025.zip"]
    assert names(date(2027, 1, 1)) == ["2025-2027.zip", "2025-2026.zip"]
    assert names(date(2030, 1, 1)) == ["2030-2030.zip"]
    # A finished block keeps its name, and nobody expects new rows in it.
    [finished] = [s for s in sources(date(2030, 1, 1)) if s.name == "complaints_2025_2029"]
    assert finished.urls[0].endswith("2025-2029.zip") and finished.added_column is None


def test_in_january_the_old_name_counts_until_the_new_one_exists(archive, site):
    address = f"http://127.0.0.1:{site.server_port}"
    source = Source("rows", "complaints", (f"{address}/new.zip", f"{address}/old.zip"), 3)
    site.missing, site.etag = {"/new.zip"}, '"v1"'

    assert fetch(source, archive, httpx.Client(), DAY_1) == "saved"
    assert archive.latest("rows")["url"].endswith("/old.zip")

    # The mark of the old file says nothing about the new one.
    site.missing, site.body = set(), zipped(b"1\ta\tb", b"2\tc\td", b"3\te\tf")
    assert fetch(source, archive, httpx.Client(), DAY_2) == "saved"
    assert archive.latest("rows")["url"].endswith("/new.zip")


def test_a_file_that_stops_growing_is_noticed(archive, site):
    url = f"http://127.0.0.1:{site.server_port}/rows.zip"
    source = Source("rows", "complaints", (url,), 3, added_column=1)
    site.body = zipped(b"1\t20260102\tb", b"2\t20251230\td", b"3\t\tf")
    fetch(source, archive, httpx.Client(), DAY_1)

    check_age(source, archive, date(2026, 1, 23))
    assert fetch(source, archive, httpx.Client(), DAY_2) == "unchanged"
    with pytest.raises(NothingNew, match="20260102"):
        check_age(source, archive, date(2026, 1, 24))


def test_answers_of_the_api_become_one_file(archive, site, tmp_path):
    """Three makers. Only the last four reports about light vehicles count."""
    address = f"http://127.0.0.1:{site.server_port}"

    def period(year, quarter, **reports):
        named = [{"categoryCode": c, "reportUrl": f"{address}/{url}"} for c, url in reports.items()]
        return {"year": year, "quarter": quarter, "reports": named}

    row = {"make": "ACME", "model": "ROAD\tSTER", "modelYear": 2025, "totalProduction": 1200}
    answers = {
        "/manufacturers": [{"id": 1}, {"id": 2}, {"id": 3}],
        "/manufacturers/1": [
            {
                "name": "Acme Motors",
                "productions": [
                    period(2026, 1, L="old", T="trailers"),
                    period(2026, 2, L="new"),
                    period(2026, 3, T="trailers"),
                    period(2025, 2, L="too old"),
                    period(2025, 3, L="empty"),
                    period(2025, 4, L="empty"),
                ],
            }
        ],
        "/manufacturers/2": [{"name": "Trailers only", "productions": [period(2026, 2, T="x")]}],
        "/manufacturers/3": [{"name": "Nothing built", "productions": None}],
        "/new": [row, row | {"model": "COUPE", "platform": "X1"}],
        "/old": [row | {"totalProduction": 900}],
        "/empty": [],
    }
    site.pages = {path: json.dumps({"results": some}).encode() for path, some in answers.items()}
    source = Source("vehicles", "vehicles_built", (address,), len(COLUMNS), collect=collect)

    assert fetch(source, archive, httpx.Client(), DAY_1) == "saved"
    assert fetch(source, archive, httpx.Client(), DAY_2) == "unchanged"
    publish(source, archive, tmp_path)
    [published] = [path for path in tmp_path.rglob("*.txt.gz")]
    lines = gzip.open(published, "rt", encoding="utf-8").read().splitlines()
    assert lines == [
        "Acme Motors\t2026\t1\tACME\tROAD STER\t2025\t\t\t\t900",
        "Acme Motors\t2026\t2\tACME\tCOUPE\t2025\t\tX1\t\t1200",
        "Acme Motors\t2026\t2\tACME\tROAD STER\t2025\t\t\t\t1200",
    ]
