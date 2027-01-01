"""Loses the database together with its disk, and gets the cases back from the last backup.

Start the cluster as in docs/stage-7-operations.md, then: python deploy/restore.py"""

import json
import subprocess
import sys
import time

from rehearse import KUBECTL, Person

LAST_BACKUP = '"$(ls -1t /backup/*.dump | head -n 1)"'
BRING_BACK = (
    "pg_restore --username recall --dbname recall_radar --clean --if-exists --exit-on-error "
    f"--single-transaction {LAST_BACKUP}"
)


def kubectl(*words: str) -> str:
    result = subprocess.run([*KUBECTL, *words], capture_output=True, text=True)
    if result.returncode:
        sys.exit(f"{' '.join(words)}: {result.stderr}{result.stdout}")
    return result.stdout


def trail(person: Person, case: int) -> list[dict]:
    return json.loads(person.ask(f"/api/cases/{case}"))["events"]


def main():
    person = Person()
    case = json.loads(person.ask("/api/cases"))[0]["id"]
    person.investigate_and_send_back(case)

    print("The nightly backup runs now", flush=True)
    kubectl("delete", "job", "backup-now", "--ignore-not-found")
    kubectl("create", "job", "backup-now", "--from=cronjob/backup")
    kubectl("wait", "--for=condition=complete", "job/backup-now", "--timeout=90s")
    print(kubectl("logs", "job/backup-now").strip(), flush=True)
    saved = trail(person, case)
    person.investigate_and_send_back(case)
    later = len(trail(person, case)) - len(saved)

    print("The database is gone, and its disk too", flush=True)
    begin = time.monotonic()
    kubectl("scale", "statefulset/postgres", "--replicas=0")
    kubectl("wait", "--for=delete", "pod/postgres-0", "--timeout=90s")
    kubectl("delete", "pvc", "data-postgres-0")
    kubectl("scale", "statefulset/postgres", "--replicas=1")
    kubectl("rollout", "status", "statefulset/postgres", "--timeout=120s")
    kubectl("exec", "postgres-0", "--", "sh", "-euc", BRING_BACK)

    # The sign-in was in the backup too, so the person goes on without a password. There are two
    # copies of the case service, and one answer proves only that one of them is well again.
    answers = 0
    while answers < 10:
        try:
            found = trail(person, case)
            answers += 1
            if answers == 1:
                seconds = time.monotonic() - begin
        except OSError as problem:
            answers = 0
            if time.monotonic() - begin > 300:
                sys.exit(f"The page did not come back: {problem}")
        time.sleep(0.5)
    if found != saved:
        sys.exit(f"The audit trail is not the same as in the backup: {found}")
    person.investigate_and_send_back(case)
    print(
        f"Back after {seconds:.0f} seconds with {len(found)} entries in the audit trail of this "
        f"case. {later} entries came after the backup, and they are lost."
    )


if __name__ == "__main__":
    main()
