# Decision 2: readiness checks include the database

**Decision:** in the case service, the liveness check looks only at the process, and the readiness check also asks PostgreSQL. It gives up after three seconds. The agent service has no database, so its one health check asks nobody.

## Options

1. One health check for everything.
2. Liveness and readiness, both without the database.
3. Liveness without the database, and readiness with it.

## Why option 3

- **A failed liveness check restarts the service.** Restarting does not repair a database. If liveness included the database, one short outage would restart every healthy service at the same moment. Spring's documentation says liveness should not depend on external systems.
- **A failed readiness check only stops new traffic.** The case service can do nothing useful without its database, so "not ready" is the honest answer. When the database returns, the service is ready again without a restart.
- **The time limit matters as much as the check.** A frozen database accepts connections and never answers. With the normal settings of Spring Boot, our health check then took 30 seconds. We set three limits: 2 seconds to get a connection, 1 second to test an old one, and 3 seconds for a running query. A test freezes a real PostgreSQL and expects an answer within 5 seconds.

## Why the agent service does not ask others

In the first stages it had a database connection, and its readiness check included it. Since stage 6 it saves its drafts through the case service. It could ask that service, and the model, and the evidence server. But if one of them is down, the agent service is the only one that can tell the person what is wrong. If it were taken out of traffic too, the person would only see an empty error page.

## What it costs

- Spring adds no external system to readiness by default, and advises care: if several copies share one database, an outage takes all of them out of traffic together.
- A query that needs more than three seconds is cut off. Ours take milliseconds, but a long migration would need a higher limit.

## When to choose differently

If a service could still do something useful without the database, such as serving saved results, leave the database out of readiness and report the problem on the page instead.

## Sources

- Spring Boot, [Kubernetes probes and external state](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- HikariCP, [Time limits for connections](https://github.com/brettwooldridge/HikariCP#gear-configuration-knobs-baby)
