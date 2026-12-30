"""Breaks the running system on purpose, while a person works with it, and counts what they notice.

Start the cluster as in docs/stage-7-operations.md, then: python deploy/rehearse.py"""

import http.cookiejar
import json
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

PAGE = "http://127.0.0.1:3000"
CHART = str(Path(__file__).parent / "recall-radar")
UPGRADE = [
    *("helm", "upgrade", "recall-radar", CHART, "--namespace", "recall-radar"),
    # Wait until everything is ready and checked. Otherwise go back to the version before.
    *("--rollback-on-failure", "--wait", "--timeout", "90s", "--set", "version=v2"),
]
WRONG_DATABASE = "services.case-service.env.SPRING_DATASOURCE_URL=jdbc:postgresql://postgers:5432/x"
WRONG_ADDRESS = "services.agent-api.env.CASES_URL=http://case-servise:8080"
WRONG_RULE = "services.agent-api.callers={wep}"
KUBECTL = ["kubectl", "--namespace", "recall-radar"]


class Person:
    """Signs in once, and then never again."""

    def __init__(self):
        self.cookies = http.cookiejar.CookieJar()
        keeper = urllib.request.HTTPCookieProcessor(self.cookies)
        self.browser = urllib.request.build_opener(keeper)
        try:
            self.ask("/api/session")
        except urllib.error.HTTPError:
            pass  # Not signed in yet, but now there is a cookie that proves where we come from.
        form = {"username": "investigator", "password": "local-dev-only"}
        self.ask("/api/login", urllib.parse.urlencode(form).encode())

    def ask(self, path: str, body: bytes | None = None, kind="application/x-www-form-urlencoded"):
        proof = next((c.value for c in self.cookies if c.name == "XSRF-TOKEN"), "")
        headers = {"X-XSRF-TOKEN": proof, "Content-Type": kind}
        request = urllib.request.Request(PAGE + path, body, headers)
        with self.browser.open(request, timeout=90) as answer:
            return answer.read().decode()

    def investigate_and_send_back(self, case: int):
        """The longest and most fragile thing a person can do: watch agents work, then decide."""
        about = json.loads(self.ask(f"/api/cases/{case}"))["about"]
        if about["status"] != "DRAFTED":
            answer = self.ask(f"/api/investigations/{case}", b"")
            if "event: case" not in answer:
                raise ValueError(answer[-200:])
            about = json.loads(answer.rsplit("data: ", 1)[1])
        decision = {"decision": "SEND_BACK", "draft": about["draft"], "note": "Please try again"}
        self.ask(f"/api/cases/{case}/decisions", json.dumps(decision).encode(), "application/json")


class Watch:
    """Repeats one action until the end, and remembers what went wrong."""

    def __init__(self, action, pause: float):
        self.action, self.pause = action, pause
        self.done, self.slowest, self.failed, self.reasons = 0, 0.0, [], []
        self.end = threading.Event()
        self.thread = threading.Thread(target=self.run)
        self.thread.start()

    def run(self):
        while not self.end.is_set():
            begin = time.monotonic()
            try:
                self.action()
                self.done += 1
            except (OSError, ValueError) as problem:
                self.failed.append(begin)
                self.reasons.append(str(problem))
            self.slowest = max(self.slowest, time.monotonic() - begin)
            self.end.wait(self.pause)

    def stop(self):
        self.end.set()
        self.thread.join()


def rehearse(
    name: str, command: list[str], expect_success: bool, person: Person, case: int
) -> dict:
    print(f"\n{name}", flush=True)
    clicks = Watch(lambda: person.ask("/api/cases"), 0.1)
    work = Watch(lambda: person.investigate_and_send_back(case), 0.5)
    time.sleep(2)
    begin = time.monotonic()
    result = subprocess.run(command, capture_output=True, text=True)
    seconds = time.monotonic() - begin
    # The old copies are still leaving, so look a little longer.
    time.sleep(15)
    clicks.stop()
    work.stop()
    if (result.returncode == 0) != expect_success:
        sys.exit(f"Not as expected: {result.stdout[-1500:]}{result.stderr[-1500:]}")
    row = {
        "what": name,
        "seconds": round(seconds),
        "clicks": clicks.done + len(clicks.failed),
        "failed clicks": len(clicks.failed),
        "slowest click": round(clicks.slowest, 2),
        "outage": round(clicks.failed[-1] - clicks.failed[0], 1) if clicks.failed else 0,
        "investigations": work.done + len(work.failed),
        "failed investigations": len(work.failed),
        "slowest investigation": round(work.slowest, 1),
    }
    print(json.dumps(row), *set(clicks.reasons + work.reasons), sep="\n", flush=True)
    return row


def one_copy_of(service: str) -> str:
    ask = [*KUBECTL, "get", "pod", "--selector", f"app={service}", "--output", "name"]
    return subprocess.run(ask, capture_output=True, text=True, check=True).stdout.split()[0]


def main():
    person = Person()
    cases = json.loads(person.ask("/api/cases"))
    [case] = [c["id"] for c in cases if (c["model"], c["part"]) == ("ODYSSEY", "ENGINE")]
    dies = ["--grace-period=0", "--force"]

    def play(name: str, command: list[str], expect_success=True) -> dict:
        return rehearse(name, command, expect_success, person, case)

    rows = [
        play("A good new version", UPGRADE),
        play("A version with a wrong database", UPGRADE + ["--set", WRONG_DATABASE], False),
        play(
            "A version whose agents have a wrong address", UPGRADE + ["--set", WRONG_ADDRESS], False
        ),
    ]
    disturbed = [r["what"] for r in rows if r["failed clicks"] + r["failed investigations"]]
    rows += [
        # Network rules are not replaced step by step. They hold at once, for the old copies too.
        play("A wrong network rule", UPGRADE + ["--set", WRONG_RULE], False),
        play(
            "One copy of the case service dies",
            [*KUBECTL, "delete", one_copy_of("case-service"), *dies],
        ),
        play("The database dies", [*KUBECTL, "delete", "pod", "postgres-0", *dies]),
    ]
    person.ask("/api/cases")
    print("\n| " + " | ".join(rows[0]) + " |\n|" + " --- |" * len(rows[0]))
    for row in rows:
        print("| " + " | ".join(map(str, row.values())) + " |")
    if disturbed:
        sys.exit(f"A person noticed these releases: {disturbed}")


if __name__ == "__main__":
    main()
