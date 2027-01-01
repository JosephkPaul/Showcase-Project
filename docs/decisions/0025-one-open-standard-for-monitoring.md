# Decision 25: one open standard for monitoring

**Decision:** all services report with OpenTelemetry. One extra file starts Grafana with everything it needs on the same computer. We added two numbers of our own: how investigations end, and what they cost. The alarms are about what a person notices.

## What the services speak

- **Option A: the library of one product**, such as Datadog. Comfortable, but it costs money, and a change of the product means a change of the code.
- **Option B: MLflow only.** We use it in Databricks to look into single test runs, and it understands language models well. It does not see the web page, the sign-in or the database.
- **Option C: OpenTelemetry.** An open standard that Spring Boot, FastAPI, LangChain and MCP already speak. The receiver is one address in the settings.

We chose C. **We wrote no code to follow a request.** Ready-made packages do it, and the number of the trace travels with each call, even through MCP. So one click shows up as one tree through three services, from the web request to each question to a model.

## Who receives it

`grafana/otel-lgtm` holds a collector, a store for numbers, one for traces, one for logs, and Grafana, in one container. Its makers say that it is meant for development, demonstration and testing. That is what we do. A company would run these parts separately or rent them, and our services would not notice.

## What we count ourselves

A library cannot know what matters here. So we added two numbers in the code: investigations that finished, were refused or failed, and dollars. The dollars come from the tokens of each model and its list price. The free workspace charges nothing, so this is the price that a company would pay.

## What wakes a person

Two alarms are about people:

- More than one of ten investigations fails.
- The case service cannot answer.

A third one is about money, since January 2027: the models cost more than one dollar in a day. A normal day costs cents, so this means a loop, or somebody who tries something.

There is no alarm for a busy processor or a full memory. Those are guesses about causes. If nobody notices anything, nobody should be woken.

## What it costs

- The packages for Python are still marked as beta. Names of numbers have changed between versions, so we fixed the versions.
- The names of the web numbers differ between Java and Python, because Spring has its own. The dashboard asks for both.
- The texts of complaints and drafts are **not** sent to the monitoring. They would help to find mistakes, but monitoring data is often read by more people than the cases.

## When to choose differently

If the whole company already pays for a product, send the data there. Only the address changes.

## Sources

- Spring Boot, [Observability](https://docs.spring.io/spring-boot/4.2/reference/actuator/observability.html)
- OpenTelemetry, [Observability for generative AI](https://opentelemetry.io/blog/2026/genai-observability/)
- Grafana, [Docker OpenTelemetry LGTM](https://grafana.com/docs/opentelemetry/docker-lgtm/)
- Google, [Being on call](https://sre.google/sre-book/being-on-call/)
- Databricks, [Prices of the models](https://www.databricks.com/product/pricing/foundation-model-serving)
