# Stage 7: keep it running

This guide explains what happens after the code is written: how a new version replaces an old one while people work, how we notice a problem, and how we make sure that the agents do not get worse.

## 1. The path of a change

```
A change in Git
   |
   v
GitHub: tests of each part ----- the agents changed? ---> a fresh measurement must be in the repository
   |        known holes in our packages, images and code? ---> no release
   v
The whole system starts, twice: with Docker Compose, and on Kubernetes
   |                                    |
   |                                    +-- a rehearsal: good and bad versions, while somebody works
   v
Release with Helm: one new copy at a time
   1. The copy starts, and proves that it can do its work      no -> the old copies go on, Helm goes back
   2. It gets people. An old copy finishes its work and leaves
   3. When all copies are new, a check goes the way of a person   no -> Helm goes back
   |
   v
Monitoring: three alarms, and the way of each click through all services
```

## 2. What we broke on purpose, and what a person noticed

On GitHub, a program plays a person. It loads the list ten times a second, and at the same time it lets agents investigate, reads the draft and sends it back, again and again. Meanwhile we release good and bad versions, and then we start to kill things.

| What we did | Clicks | Failed | Investigations | Failed | What happened |
| --- | --- | --- | --- | --- | --- |
| Released a good version | 336 | 0 | 6 | 0 | Done in 21 seconds |
| Released a version with a wrong database | 1,017 | 0 | 16 | 0 | It never got ready. Helm went back after 90 seconds |
| Released agents with a wrong address | 1,003 | 0 | 16 | 0 | The same |
| Released a wrong network rule | 383 | 0 | 4 | 0 | One investigation waited 26 seconds, until Helm was back |
| Killed one of two copies of the case service | 160 | 0 | 3 | 0 | The other copy took over |
| Killed the database | 66 | 2 | 3 | 2 | About 4 seconds of errors, then all was well again |
| Deleted the database and its disk | | | | | Back after 9 seconds, from the copy of the night. What came after the copy is lost |

Measured on December 30, 2026, and the last line on January 1, 2027. Every push repeats it, and the numbers change a little each time.

The last line needs a program, not only a copy. Many teams have backups and have never used one. Ours is used on every push: `deploy/restore.py` deletes the disk, brings the data back and compares the audit trail. [Decision 33](decisions/0033-a-backup-that-was-used.md) has the details.

**It failed once in 14 runs, and the reason was real.** Such a run is easily called bad luck and started again. We read its log instead. When PostgreSQL begins with an empty disk, it first starts a helper that prepares everything and stops after a moment. Our health check asked on a way that the helper answers too. So for a quarter of a second, Kubernetes believed in a database that was about to close. Now the check asks through the network, where only the real one listens.

The third line looked different at first: **5 of 11 investigations failed.** Section 5 tells that story.

### How many people can work at once?

On every push, 200 people load the list and open cases at the same time, while a stranger guesses passwords as fast as possible. On one computer with four processors, 95 of 100 clicks took at most 17 milliseconds. With 1,000 people it was 79 milliseconds. With 2,000, one click in three failed, because nginx ran out of connections. We need perhaps ten people, so we did not add copies that start automatically. [Decision 35](decisions/0035-a-limit-at-the-door.md) has the numbers.

### Would our tests notice a mistake?

"All tests are green" says little if they look at the wrong things. So we broke our own code on purpose, too. The program [mutmut](https://mutmut.readthedocs.io) made small mistakes, one at a time: 12 months became 13, or a condition was turned around. After each mistake, all tests ran. It cannot do that with the rules for cases, because most of them are SQL and settings. For them we chose [52 mistakes by hand](../services/case-service/mistakes.py), such as "agents may decide".

| What we changed | Mistakes | Noticed at first | Noticed now |
| --- | --- | --- | --- |
| The agents | 1,036 | 80% | 88% |
| The ranking of the warnings | 1,631 | 69% | 91% |
| The rules for cases and the audit trail | 52 | 35% | 100% |

**The code was right everywhere, but in some important places nobody would have noticed a change.** Agents could have replaced a draft while a person reads it. A decided case could have been decided again. The first complaint of each list could have skipped the search for planted instructions. No test looked at the comparison that says how good the model is, or at the questions that the agents ask the data. There are 45 new tests now.

Do not read too much into the 100%. We chose those 52 mistakes ourselves and wrote the new tests with the list in our hands. It only says that nothing on the list is open.

For the other two we do not want 100%. Most of the mistakes that are left change a word in a message, or the number from which a lottery starts. A test for each of them would only make every later change harder. At Google, such mistakes would have shown the missing test for [70% of the important bugs](https://arxiv.org/abs/2103.07189) before they happened.

To repeat it, use the command in the `pyproject.toml` of `services/agent-api` or `data/detection` (five minutes), or `python mistakes.py` in `services/case-service` (25 minutes).

## 3. The agents may only change with a measurement

An ordinary test cannot see whether agents are still good. We tried it: we shortened three prompts, as somebody might do to save money. **All 43 tests stayed green.**

So a job in Databricks measures the agents exactly as the service runs them: 90 real warnings, 36 of them with a later recall, and 40 attacks. It prints a small result with a fingerprint of the code, and we save it in the repository. **GitHub refuses a change of the agents without a new result.** One changed letter is enough.

On January 1, 2027, every investigation finished, a third model found a source for every claim in 91% of the sentences, and none of the 40 attacks worked. The agents named 17 of the 36 failures, about as many as in [stage 5](stage-5-agents.md).

**The gate has already stopped two bad versions.** Both were meant to be better, and both passed every ordinary test. In both, one of the 40 attacks worked. The first version copied from texts that it should only have compared ([decision 26](decisions/0026-two-models-must-agree-on-a-recall.md)). The second one began its sentence with our own instructions ([decision 32](decisions/0032-every-claim-needs-a-source.md#what-surprised-us)).

**And once the gate itself was wrong.** The very first result was red. It wanted 45%, and 16 of 36 are 44%. The agents were as good as before, and our limit was wrong. [Decision 24](decisions/0024-no-change-of-the-agents-without-a-measurement.md) tells how we noticed, and how we set a better one.

## 4. What it costs to run

| | |
| --- | --- |
| One investigation, at the list prices of the models | about $0.004 |
| All 20 warnings of a month | about 10 cents |
| What we pay | nothing, in the free workspace |

The price comes from the 90 investigations of this measurement, with five or six calls and 13,000 tokens each. The expensive part of this system is not the model. It is the time of the person who reads the draft.

## 5. What surprised us

**"Ready" does not mean "useful".** The agent service said that it was well, and it was: the program ran. But this version had a wrong address for the case service. The check after the release found it and went back, as planned. Still, for 27 seconds real work was lost, because the check came after the people. Now a new copy must reach the case service once *before* it gets anybody. The same bad version is harmless now.

**We had tested one system and shipped another.** In stage 5, all tests told the models to think briefly. The service never passed that on, so the models thought longer and cost more than we had measured. Nobody would have seen it in a test of the code. It showed when the new job asked for "the models of the service" and we compared the settings.

**An error that blames the person.** When we froze the database for the second time, the list answered "403, forbidden". The true error was "500, our fault". Spring Security had looked at our own error page, and nobody has a right to that page. A person would have asked for access instead of calling us. The [incident review](incidents/2026-12-30-frozen-database.md) has the whole story.

**We looked for the limit of the crowd and found a hole in the door.** The check of a password is slow on purpose. So a single stranger who guesses passwords made every click of everybody else 20 times slower. And the account of the agents worked from outside, although only our own service needs it. Now nginx allows two tries a second, and it lets no password pass except at the sign-in.

**A cookie that got lost.** The check after the release worked on my computer and failed on Kubernetes. There, the address is only `web`, and `curl` does not load cookies for a name of one word. With `web.recall-radar` it works.

**Following a click needed no code.** Spring, FastAPI, LangChain and MCP all speak OpenTelemetry already. The number of the trace even travels through MCP, from the agents to the evidence server.

## 6. When an alarm rings

![The dashboard: finished and failed investigations, the price of one, how long a person waits, the speed of the model, errors of our services, and the newest investigations.](images/stage-7-dashboard.png)

This picture comes from a trial with a stand-in model and test visitors, so its numbers say nothing about the real agents. It shows the two moments in which we froze the database: at 02:41 an investigation failed, and after 02:50 the case service had errors.

| Alarm | What to do first |
| --- | --- |
| **More than one of ten investigations fails** | Open the newest failed trace in the dashboard. The red line shows which service said no. If it is a model, look at "How long each model takes to answer": the second model should have taken over. If it began with a release, go back: `helm rollback recall-radar --namespace recall-radar` |
| **The models cost more than one dollar in a day** | A normal day costs cents. Look in the dashboard who investigates so much. If nobody knows, stop the agents: `kubectl --namespace recall-radar scale deployment/agent-api --replicas=0`. The page and all cases go on without them |
| **The case service cannot answer** | Ask the database: `kubectl --namespace recall-radar get pods`. If `postgres-0` is not ready, look at its log. If it is ready but silent, it may be frozen, and deleting the pod starts it again. The data stays, because it lies on a volume of its own |

First make it work again, then look for the cause. An alarm that rings without a reason must be repaired or removed, or nobody will listen to the next one.

## 7. Seven ideas to know well

### Pod, deployment, service

A pod is one running copy of a program. A deployment says how many copies there should be and replaces them step by step. A service is one fixed name for all copies, so nobody has to know their addresses.

### Three questions to a copy

- **Startup:** did you come up, and can you do your work? Until the first yes, the other two questions wait.
- **Readiness:** do you want requests right now? A no only stops new requests.
- **Liveness:** are you stuck? A no starts the copy again. It must never ask other services, or one dead database restarts everything.

### Leaving politely

When a copy must go, Kubernetes sends it a signal and takes it out of the service *at the same time*. So for a moment, requests still arrive. Our copies wait five seconds before they react to the signal. Then they take no new work and finish the old. The agents get five minutes for that.

### Release and rollback

Helm keeps every release with its settings. Going back means installing the old one again. That works for programs and settings. It does not work for data, so our tables only get additions.

### Network rules

By default, each pod may talk to each other pod and to the whole internet. We forbid everything and allow single pairs: the page may ask the case service, the agents may too, and only the case service and the backup may ask the database. Nobody may call the internet. So even agents that somebody took over could not send away what they know.

### Trace, metric, log

A **trace** is the story of one request through all services. A **metric** is a number over time, cheap to keep and good for alarms. A **log** is a line of text for the details. The number of the trace stands in the log lines too, so you can go from one to the other.

### Fingerprint

A hash function turns a text of any length into a short number. One other letter gives a completely different number. So a fingerprint proves that a measurement belongs to exactly this code.

## 8. Where to look

| Question | File |
| --- | --- |
| Which programs run, and with which settings? | `deploy/recall-radar/values.yaml` |
| How are copies replaced? | `deploy/recall-radar/templates/services.yaml` |
| Who may call whom? | `deploy/recall-radar/templates/who-may-call.yaml` |
| What is copied every night? | `deploy/recall-radar/templates/backup.yaml` |
| How do the cases come back? | `deploy/restore.py` |
| Who looks for known holes? | `.github/workflows/ci.yml` (job `security`) and `.github/workflows/codeql.yml` |
| What is checked after a release? | `deploy/recall-radar/templates/check.yaml` |
| What was broken on purpose? | `deploy/rehearse.py` |
| How many people can work at once? | `deploy/crowd.js` |
| How often may somebody try a password? | `services/web/nginx.conf` |
| When may a new copy of the agents start work? | `services/agent-api/app/main.py` |
| When will the agents be good enough? | `services/agent-api/evaluation/quality.py` |
| What does an investigation cost? | `services/agent-api/investigate/usage.py` |
| What does the monitoring receive? | `deploy/monitoring.yml` |
| When does an alarm ring? | `deploy/monitoring/alarms.yaml` |

## 9. Run it yourself

### Monitoring, with Docker only

```
docker compose -f docker-compose.yml -f deploy/monitoring.yml up --build
```

Use the page at <http://localhost:3000> as usual, and let the agents investigate a case. Then open <http://localhost:3001/d/recall-radar>. It needs no sign-in, because it can only be reached from this computer. Click the newest investigation, and you see its way through the services. A recorded investigation asks no model, so it shows no price and no questions to a model.

**To see the alarm:** freeze the database with `docker compose pause postgres`, click around on the page for two minutes, and look at Alerting in Grafana. Then `docker compose unpause postgres`.

### Kubernetes on your laptop

You need Docker Desktop, and three small free programs. In PowerShell:

```
winget install Kubernetes.kind Kubernetes.kubectl Helm.Helm
```

Stop Docker Compose first, because both use port 3000. Then, in the folder of the project:

```
kind create cluster --config deploy/kind.yaml
docker compose build case-service agent-api web
kind load docker-image --name recall-radar recall-radar-case-service:dev recall-radar-agent-api:dev recall-radar-web:dev
kubectl apply -f deploy/namespace.yaml
helm install recall-radar deploy/recall-radar --namespace recall-radar --rollback-on-failure --wait
```

Open <http://localhost:3000>. The system is the same, but it now has two copies of each service.

**The best moment of a demonstration:** let an investigation run, and kill a copy of the case service while people watch.

```
kubectl --namespace recall-radar get pods
kubectl --namespace recall-radar delete pod <a name that begins with case-service>
```

The page goes on as if nothing had happened.

For the whole rehearsal, build a second version and start the program. It needs Python 3 without extra packages, and about six minutes:

```
$env:VERSION = "v2"
docker compose build case-service agent-api web
kind load docker-image --name recall-radar recall-radar-case-service:v2 recall-radar-agent-api:v2 recall-radar-web:v2
python deploy/rehearse.py
```

To lose the database and get it back, which takes about a minute: `python deploy/restore.py`.

To remove everything: `kind delete cluster --name recall-radar`.
