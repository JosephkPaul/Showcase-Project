# Stage 1: foundation

This guide explains why the system is split this way, and what happens when one part fails.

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
