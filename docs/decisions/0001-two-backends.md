# Decision 1: two backends

**Decision:** a Java service (Spring Boot) for cases, and a Python service (FastAPI) for AI agents.

## Options

1. One Python service for everything.
2. One Java service that also calls the AI models.
3. A Java service for cases and a Python service for agents.

## Why option 3

- **The two parts fail differently.** Agent runs are slow, stream their output and depend on outside AI services. Case changes are short and must be exact. In one service, a pile-up of stuck agent runs could also block people from approving a case.
- **The boundary protects the audit trail.** Agents have no way to change a case directly. They have to call the case service, which applies the same rules to them as to people. In one service, that would only be a habit, not a barrier.
- **Each language is used where its libraries are strongest.** The agent, evaluation and tracing libraries used here (LangGraph, LangChain, MLflow) are Python first. Spring brings mature transactions and security.

This matches what Martin Fowler lists as the benefits of splitting a system: firm boundaries, independent deployment and a choice of technology for each part.

## What it costs

- Two builds, two deployments and two sets of dependencies to keep current.
- A network call that can fail, where one service would have a function call.
- For a small team with one product, the same article warns that this cost can be larger than the benefit.

## When to choose differently

With one engineer and no strict audit needs, choose option 1. Keep cases and agents in separate modules, so they can still be split later.

## Source

- Martin Fowler, [Microservice Trade-Offs](https://martinfowler.com/articles/microservice-trade-offs.html)
