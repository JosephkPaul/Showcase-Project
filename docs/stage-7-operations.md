# Stage 7: keep it running

This guide explains what happens after the code is written: how a new version replaces an old one while people work, how we notice a problem, and how we make sure that the agents do not get worse. It ends with interview questions and model answers.

## 1. The path of a change

```
A change in Git
   |
   v
GitHub: tests of each part ----- the agents changed? ---> a fresh measurement must be in the repository
   |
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
Monitoring: two alarms about what people notice, and the way of each click through all services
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

Measured on December 30, 2026. Every push repeats it, and the numbers change a little each time.

The third line looked different at first: **5 of 11 investigations failed.** Section 5 tells that story.

## 3. The agents may only change with a measurement

An ordinary test cannot see whether agents are still good. We tried it: we shortened three prompts, as somebody might do to save money. **All 43 tests stayed green.**

So a job in Databricks measures the agents of the service against 90 real warnings, 36 of them with a later recall, and attacks them 40 times. It writes a small result with a fingerprint of the code. GitHub compares the fingerprint. One changed letter without a new result makes the check red.

MEASURED_TABLE

[Decision 24](decisions/0024-no-change-of-the-agents-without-a-measurement.md) explains the limits.

## 4. What it costs to run

| | |
| --- | --- |
| One investigation, at the list prices of the models | COST |
| The guard alone | GUARDSHARE of that |
| All 20 warnings of a month | COST20 |
| What we pay | nothing, in the free workspace |

The expensive part of this system is not the model. It is the time of the person who reads the draft.

## 5. What surprised us

**"Ready" does not mean "useful".** The agent service said that it was well, and it was: the program ran. But this version had a wrong address for the case service. The check after the release found it and went back, as planned. Still, for 27 seconds real work was lost, because the check came after the people. Now a new copy must reach the case service once *before* it gets anybody. The same bad version is harmless now.

**We had tested one system and shipped another.** In stage 5, all tests told the models to think briefly. The service never passed that on, so the models thought longer and cost more than we had measured. Nobody would have seen it in a test of the code. It showed when the new job asked for "the models of the service" and we compared the settings.

**An error that blames the person.** When we froze the database for the second time, the list answered "403, forbidden". The true error was "500, our fault". Spring Security had looked at our own error page, and nobody has a right to that page. A person would have asked for access instead of calling us. The [incident review](incidents/2026-12-30-frozen-database.md) has the whole story.

**A cookie that got lost.** The check after the release worked on my computer and failed on Kubernetes. There, the address is only `web`, and `curl` does not load cookies for a name of one word. With `web.recall-radar` it works.

**Following a click needed no code.** Spring, FastAPI, LangChain and MCP all speak OpenTelemetry already. The number of the trace even travels through MCP, from the agents to the evidence server.

## 6. When an alarm rings

![The dashboard: finished and failed investigations, the price of one, how long a person waits, the speed of the model, errors of our services, and the newest investigations.](images/stage-7-dashboard.png)

This picture comes from a trial with a stand-in model and test visitors, so its numbers say nothing about the real agents. It shows the two moments in which we froze the database: at 02:41 an investigation failed, and after 02:50 the case service had errors.

| Alarm | What to do first |
| --- | --- |
| **More than one of ten investigations fails** | Open the newest failed trace in the dashboard. The red line shows which service said no. If it is a model, look at "How long each model takes to answer": the second model should have taken over. If it began with a release, go back: `helm rollback recall-radar --namespace recall-radar` |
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

By default, each pod may talk to each other pod. We forbid everything and allow single pairs: the page may ask the case service, the agents may too, and only the case service may ask the database.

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
| What is checked after a release? | `deploy/recall-radar/templates/check.yaml` |
| What was broken on purpose? | `deploy/rehearse.py` |
| When may a new copy of the agents start work? | `services/agent-api/app/main.py` |
| When are the agents good enough? | `services/agent-api/evaluation/quality.py` |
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

**The best moment for an interview:** let an investigation run, and kill a copy of the case service while people watch.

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

To remove everything: `kind delete cluster --name recall-radar`.

## 10. Interview questions and model answers

**How do you release a new version?**
With Helm on Kubernetes. A new copy starts next to the old ones and must prove that it can work: it has to reach the case service with its own address and password. Only then it gets people, and one old copy leaves, after it finished its running investigations. At the end, a check signs in and goes the way of a person. If any of this fails, Helm brings back the version before. I do not just believe this. On every push, a program works with the system while good and bad versions are released, and counts the failures. In the last run, 38 investigations and more than 2,300 clicks went through three releases, and none failed.

**What is the difference between liveness, readiness and startup?**
Liveness asks whether the program is stuck, and a "no" restarts it. Readiness asks whether it wants requests now. Startup asks whether it ever came up. The most common mistake is to ask the database in the liveness check. Then one database problem restarts all healthy programs at once, and everything gets worse.

**Tell me about a time when a safety net failed.**
My release check found a bad version and rolled it back, exactly as planned. But I had also counted what a person noticed, and 5 of 11 investigations had failed. The check ran *after* the version got people. So I moved the question to the start of each copy. The same bad version now harms nobody: 0 of 16. What I learned: do not only test that the alarm works. Measure the damage until it does.

**How do you handle database changes when two versions run at the same time?**
Only additions. A new column is filled by the new version and ignored by the old one. When the last program that reads an old column is gone, the next release may remove it. Helm can bring back a program, but not data.

**How do you test a language model in CI?**
In two layers. Ordinary tests with a fake model check my code on every push, in seconds. The quality of the real agents is measured in Databricks, on 90 real warnings with known results and 40 attacks. The result goes into the repository with a fingerprint of the code. If someone changes a prompt and does not measure again, the check is red. I tried it: three shorter prompts passed all 43 ordinary tests.

**The model answers differently each time. How can you set a limit?**
I set it clearly below what I measure, so chance does not make it red. That finds agents that broke, not agents that got a little worse. For small differences I compare two versions on the same warnings and look at the range of the difference. And there is one number without mercy: no attack may work.

**What do you monitor for an AI system?**
First the same as for any system: do people get answers, and how fast? Then what is special: how many tokens and dollars an investigation costs, how long each model takes, and how often a draft had claims without a source. The texts themselves do not go to the monitoring, because more people can read it than the cases.

**How do you find out why one investigation was slow?**
I open its trace. It shows one line for each step in all three services, with its duration. In a trial with a stand-in model and several people at once, a trace of 9.3 seconds had 4.3 seconds in which nobody worked: the question waited for our own speed limit, one call per second for each free model. So a faster model would not have helped there, but a paid one without this limit would.

**Which alarms do you have?**
Two, and both are about people: investigations fail, or the case service cannot answer. I have none for the processor or the memory. If nobody notices anything, nobody should be woken at night. I froze the database to try it, and the alarm rang after 94 seconds.

**What does an investigation cost?**
COSTANSWER

**Why Kubernetes for three small services?**
For three services and one team, Docker Compose or a simple container service would be enough, and my demonstration still starts with Compose. I use Kubernetes here because I want to show how a release works without a pause and with a way back. In a real project, I would ask first how often you release and what a minute of outage costs.

**What happens when the agents are tricked completely?**
Then they still have few rights. They can read public data and leave a draft that a person checks. The network does not let them reach the database, and a step on GitHub tries that on every push. They run without root, on a read-only disk, and without a key to Kubernetes.

**What would you do next?**
Three things. A managed database with a second copy, because the single one is the weakest point. Releases that go to 5% of the people first. And GitHub should start the measurement of the agents by itself, with a sign-in that needs no stored key.
