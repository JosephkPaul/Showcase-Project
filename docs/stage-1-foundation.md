# Stage 1: foundation

This guide explains why the system is split this way, and what happens when one part fails. It ends with interview questions and model answers.

## 1. Why two backends

One backend could do everything here, and it would be simpler to run. The split has a reason, and a price.

| | Case service (Spring Boot) | Agent service (FastAPI) |
| --- | --- | --- |
| Owns | Cases, roles, approvals, audit trail | Agent runs and their streamed output |
| Must be | Correct, even if slow | Responsive, and allowed to fail and retry |
| Why this language | Mature transactions and security | The AI libraries are in Python |

**The price:** two builds, two deployments, and a network call that can fail between them.

**The rule that makes it worthwhile:** only the case service changes a case. An agent can suggest, but it has to go through the same checks as everybody else.

The full comparison is in [decision 1](decisions/0001-two-backends.md).

## 2. Alive is not the same as ready

- **Liveness** asks: is this process working? If not, restart it.
- **Readiness** asks: can it do its job right now? If not, stop sending it traffic, but leave it running.

If liveness checked the database, a short database outage would restart every healthy service at once, and make the outage worse.

### See it yourself

With the system running, stop the database, and look at the health of all parts:

```
docker compose stop postgres
docker compose ps
```

After a few seconds, the case service is **unhealthy**, because its readiness check includes the database. It keeps running, so nothing has to restart. The agent service stays **healthy**: it has no database, and it can still tell the person what is wrong. Start the database again with `docker compose start postgres`, and the case service returns by itself.

### The detail that is easy to miss

A database can fail in two ways. If it is stopped, the connection is refused at once. If it freezes, the connection opens and then nothing happens. Try it with `docker compose pause postgres`, and end it with `unpause`. With the normal settings, our health check then took 30 seconds, and requests would have piled up behind it. Now it gives up after three. A test freezes a real database and checks this.

The reasons, and the price of this choice, are in [decision 2](decisions/0002-readiness-includes-the-database.md).

## 3. Other choices worth knowing

- **Database changes are versioned files.** Flyway applies each one once, in order, so every copy of the database has the same structure.
- **Tests use a real PostgreSQL.** Testcontainers starts a temporary one. A substitute database would not have pgvector.
- **The browser uses one address.** nginx passes on only the routes we list, so new internal routes stay private by default.
- **The local file store speaks S3.** The storage behind it could later be AWS S3 with a change of settings. See [decision 3](decisions/0003-keep-every-original-file.md).

## 4. Interview questions and model answers

Say these in your own words. The answers are short on purpose, so the interviewer can ask for more.

**Why did you use both Spring Boot and FastAPI? Isn't that over-engineered?**
For a small product with one engineer, it would be. I would start with one service and separate modules. Here the split protects something: agents are slow and can fail, while cases need exact changes and an audit trail. Only the case service can change a case, so an agent cannot skip a rule. The price is two deployments and a network call that can fail.

**Your database is down for 30 seconds. What does each service do?**
Both keep running. The readiness check of the case service fails, so it gets no new traffic, and requests already on their way return an error within a few seconds. Nothing restarts, because liveness does not look at the database. The agent service has no database. It stays up and answers that the investigation could not be finished. When the database returns, the next readiness check passes.

**What is the difference between liveness and readiness, and what goes wrong if you mix them up?**
Liveness asks if the process should be restarted. Readiness asks if it should get traffic. If liveness includes the database, a short outage restarts every service at once. They then all start cold and reconnect together, just when the database is recovering.

**How do you change a database table that is already in use?**
In steps that work with both the old and the new code. First add the new column so that it can be empty. Release code that writes both columns. Copy the old data in small batches. Then switch reading to the new column, and remove the old one in a later release. Each step is a versioned Flyway file.

**Why does the test start a real database instead of mocking it?**
A mock only repeats what I already believe about the database. The real one checks the SQL, the migrations and the pgvector extension. It costs some seconds for each run, so I use it for database behavior and keep the pure logic in fast tests.

**What would you remove if you had to run this with one engineer?**
The second backend. I would keep one Python service, one PostgreSQL and the automated checks. I would not remove the tests, the versioned migrations or the raw file archive, because those are the hardest to add later.
