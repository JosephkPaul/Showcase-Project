# Stage 1: foundation

By the end of this stage you should be able to explain why the system is split this way, and what happens when one part fails.

## 1. Why two backends

One backend could do everything here, and it would be simpler to run. The split has a reason, and a price.

| | Case service (Spring Boot) | Agent service (FastAPI) |
| --- | --- | --- |
| Owns | Cases, roles, approvals, audit trail | Agent runs and their streamed output |
| Must be | Correct, even if slow | Responsive, and allowed to fail and retry |
| Why this language | Mature transactions and security | The AI libraries are in Python |

**The price:** two builds, two deployments, and a network call that can fail between them.

**The rule that makes it worthwhile:** only the case service changes a case. An agent can suggest, but it has to go through the same checks as everybody else.

## 2. Alive is not the same as ready

- **Liveness** asks: is this process working? If not, restart it.
- **Readiness** asks: can it do its job right now? If not, stop sending it traffic, but leave it running.

If liveness checked the database, a short database outage would restart every healthy service at once, and make the outage worse.

### See it yourself

With the system running, stop the database:

```
docker compose stop postgres
```

Refresh the page. The case service becomes **Not reachable**, because its readiness check includes the database. The agent service still says **Running**, because it only reports liveness. Start the database again with `docker compose start postgres`.

## 3. Other choices worth knowing

- **Database changes are versioned files.** Flyway applies each one once, in order, so every copy of the database has the same structure.
- **Tests use a real PostgreSQL.** Testcontainers starts a temporary one. A substitute database would not have pgvector.
- **The browser uses one address.** nginx passes on only the routes we list, so new internal routes stay private by default.
- **We keep our own dated copies of the raw files.** The source is updated daily. To replay history honestly, we need to know what was published on each date.
- **The archive uses the S3 API.** The storage behind it could later be AWS S3 with a change of settings.

## 4. Your exercise: a readiness check

The agent service has no readiness check yet. Add one.

**Goal:** `GET /health/ready` returns 200 when PostgreSQL is reachable, and 503 when it is not.

1. In `services/agent-api`, run `uv add "psycopg[binary]"`.
2. Read the database address from an environment variable, and set it for `agent-api` in `docker-compose.yml`.
3. Write two tests first: one for "reachable" and one for "not reachable".
4. Write the endpoint until both tests pass. Leave `/health/live` as it is.
5. Point `/api/agents/health` in `services/web/nginx.conf` to the new endpoint.
6. Stop the database again. This time both services should say **Not reachable**.

**Think about:** how long should the check wait for a database that does not answer? What happens if you set no limit?

## 5. Your decision record

Finish [decision 1](decisions/0001-two-backends.md) in your own words. If you disagree with the split, say so and argue for the alternative.

## 6. Mock interview

Answer aloud before you look back at the text.

1. Why did you use both Spring Boot and FastAPI? Isn't that over-engineered?
2. Your database is down for 30 seconds. What does each service do?
3. What is the difference between liveness and readiness, and what goes wrong if you mix them up?
4. How do you change a database table that is already in use?
5. Why does the test start a real database instead of mocking it?
6. What would you remove if you had to run this with one engineer?
