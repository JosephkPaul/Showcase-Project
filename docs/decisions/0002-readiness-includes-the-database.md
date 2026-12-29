# Decision 2: readiness checks include the database

**Decision:** in both services, the liveness check looks only at the process, and the readiness check also asks PostgreSQL. The agent service gives up after two seconds without a connection, or one second without an answer.

## Options

1. One health check for everything.
2. Liveness and readiness, both without the database.
3. Liveness without the database, and readiness with it.

## Why option 3

- **A failed liveness check restarts the service.** Restarting does not repair a database. If liveness included the database, one short outage would restart every healthy service at the same moment. Spring's documentation says liveness should not depend on external systems.
- **A failed readiness check only stops new traffic.** Neither service can do useful work without its database, so "not ready" is the honest answer. When the database returns, the service is ready again without a restart.
- **The time limit matters as much as the check.** A database that accepts connections but never answers would otherwise make the health check itself hang. A test covers exactly this case.

## What it costs

Spring adds no external system to readiness by default, and advises care. The reason is that both services share one database, so an outage takes both out of traffic together. Users then see "not reachable" instead of a more helpful error page.

## When to choose differently

If a service could still do something useful without the database, such as serving saved results, leave the database out of readiness and report the problem on the page instead.

## Source

- Spring Boot, [Kubernetes probes and external state](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
