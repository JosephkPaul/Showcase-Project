# Decision 22: a release that can go back by itself

**Decision:** the system runs on Kubernetes, described by one Helm chart. A new copy gets work only after it proved that it can do it. After the release, a check goes the way of a person through all services. If anything fails, Helm brings back the version before, without a person. A rehearsal on GitHub releases good and bad versions while somebody works, and counts what they notice.

## What describes the system

- **Option A: plain Kubernetes files.** Easy to read. But Kubernetes only stops a bad release. It does not go back, and it does not know that three services belong together.
- **Option B: Argo CD with Argo Rollouts.** A controller watches Git and sends a small share of the people to a new version first. This is the right tool for many teams. Here it would be a second system to run and to explain, for three services.
- **Option C: a Helm chart.** One command releases all three services together. With `--rollback-on-failure`, Helm goes back when a service does not get ready in time or when a check after the release fails.

We chose C.

## Where it runs

A cluster in the cloud costs money after the free weeks. **kind** starts a real Kubernetes inside Docker, free, on a laptop and on the machines of GitHub. The chart is the same that a company would use. Only the database would move out of it, to a managed one.

## How a bad version is stopped

| Kind of mistake | Who finds it | What a person notices |
| --- | --- | --- |
| The program does not start | The copy never gets ready | Nothing |
| A wrong address or password | The copy must reach the case service once, before it gets work | Nothing |
| All copies are well, but they do not work together | The check after the release | An outage until Helm is back |
| Something nobody checks for | The alarms ([decision 25](0025-one-open-standard-for-monitoring.md)) | Whatever it is |

The second row was not there at first. The rehearsal showed that the check after the release comes too late: it found a wrong address, but 5 of 11 investigations had already failed. So we moved this question to the start of each copy.

**This check happens only once.** If the agents asked the case service all the time, one short outage there would also take the agents away, and nobody could tell the person what is wrong ([decision 2](0002-readiness-includes-the-database.md)).

## Rules that make this work

- **There are always two copies, and a new one comes before an old one leaves.**
- **An old copy finishes its work.** An investigation may take five minutes, so the agents get that long to stop.
- **The database only gets additions.** Old and new versions work at the same time, and Helm does not turn back a migration. A column is removed one release after the last program that reads it.
- **Every service may be called only by those who need it.** The agents read texts of strangers. Even if someone tricked them completely, they could not reach the database. A step on GitHub tries it.

## What it costs

- A release with a mistake needs up to 90 seconds until Helm gives up.
- Network rules are not replaced step by step. They hold at once, for old copies too. The rehearsal shows what that means.
- Two copies protect against a program that dies, not against a computer that dies. Our cluster has only one.

## When to choose differently

With many releases a day, use Argo CD, so that Git always shows what runs. With many people, send 5% of them to the new version first and compare the errors. If one container per service is enough and a short pause is fine, stay with Docker Compose. It still starts our demonstration.

## Sources

- Helm, [helm upgrade](https://helm.sh/docs/helm/helm_upgrade/) and its option to go back after a failure
- Kubernetes, [Liveness, readiness and startup probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/)
- Kubernetes, [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [kind](https://github.com/kubernetes-sigs/kind), Kubernetes inside Docker
