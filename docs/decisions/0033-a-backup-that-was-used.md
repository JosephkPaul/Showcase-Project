# Decision 33: a backup counts only after it was used

**Decision:** the cluster copies the database every night to a second disk. On every push, a rehearsal deletes the database together with its disk, brings it back from the copy, and compares the audit trail.

## The problem

The audit trail is the one thing in this system that nobody can calculate again. Warnings and drafts can be made once more. The reason why a person closed a case in December cannot.

## Options

- **Option A: a copy once a night with `pg_dump`.** One file, one command, and every PostgreSQL can read it. Everything since the last night is lost.
- **Option B: keep every change (pgBackRest or WAL-G).** It can go back to any second. It needs a place to store it, a second program and somebody who knows it.
- **Option C: an operator for PostgreSQL (CloudNativePG).** It runs a second database that takes over, and it makes the backups too. This is the right answer for a company that runs its own databases on Kubernetes.
- **Option D: a managed database.** Somebody else does all of this, for money.

We chose A, because it is enough for twenty cases a month, and because the rehearsal can prove it in a minute.

## How it works

- **Half a copy never looks like a whole one.** The copy gets its real name only after PostgreSQL could read it and found the audit trail in it. Seven copies are kept.
- **The copy lies on another disk,** and the database itself may only read it.
- **The way back is a program, not a page of instructions.** `deploy/restore.py` does on every push what a tired person would do at night.

## What we measured

On January 1, 2027, on a cluster inside GitHub: **the page was back 9 seconds after the database and its disk were gone.** The audit trail was the same as in the copy. The person did not have to sign in again, because the sign-ins lie in the database too. Two entries had come after the copy, and they were lost.

So we can answer the two questions that everybody asks about a backup: it takes seconds to come back, and we lose at most one day.

## The other direction: nothing leaves

While we were at it, we closed the last open door. The network rules said who may call a service, but not whom a service may call. Now no pod may reach the internet. If a text of a stranger took over the agents one day, they could not send away what they know. A step on GitHub tries it.

## What it costs

- **Both disks lie in the same computer.** If it burns down, everything is gone. A company would send the copy to another place.
- **Live models do not work in the cluster as it is,** because Databricks lies outside. Somebody has to open exactly this one address. Network rules know only numbers and no names, so a company would use a gateway for it.

## When to choose differently

When a lost day is too much, choose option C or D. In the free workspace, Lakebase already is option D.

## Sources

- PostgreSQL, [Backup and restore](https://www.postgresql.org/docs/17/backup.html)
- Google, [Data integrity: what you read is what you wrote](https://sre.google/sre-book/data-integrity/), with the sentence that nobody wants backups, people want to restore
- [CloudNativePG](https://cloudnative-pg.io/)
- Kubernetes, [Network policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
