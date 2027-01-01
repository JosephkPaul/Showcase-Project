# The same system on AWS

**This is a plan, and we have not built it.** AWS asks for a payment method, and this project uses free services only. All prices and limits below were looked up on January 1, 2027.

Two things stay as they are. Databricks keeps the data and the ranking, because it runs on AWS anyway. And our four services stay four containers, so AWS only has to run them.

```mermaid
flowchart LR
  person(["Investigator"]) --> door["Load balancer<br/>HTTPS, company sign-in"]
  subgraph net["Private network in two zones"]
    page["Page"] --> cases["Case service"]
    page --> agents["Agents"]
    agents --> cases
    agents --> tools["Evidence server"]
    cases --> db[("RDS<br/>PostgreSQL")]
  end
  door --> page
  agents -- "private door" --> bedrock["Bedrock<br/>open models"]
  tools -- "NAT gateway" --> lake["Databricks<br/>clean tables"]
```

## What moves where

| Today | On AWS | Why |
| --- | --- | --- |
| Docker Compose, Kubernetes | ECS on Fargate, two copies of each service in two zones | Nobody looks after servers or a cluster. A bad release [goes back by itself](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/deployment-failure-detection.html), as it does today. EKS could run our Helm chart, for $73 a month more. Take it if the company already has a cluster |
| PostgreSQL in a container | RDS for PostgreSQL, with a second copy in another zone | The second copy takes over, [typically in one to two minutes](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Concepts.MultiAZ.Failover.html). This closes the largest gap in our [list of risks](risks.md): today there is only one database |
| Databricks AI Search | pgvector, in the same database | An endpoint of AI Search costs [$0.28 an hour](https://www.databricks.com/product/pricing/ai-search), so $204 a month, even if nobody asks. We have 13,865 recalls. The database can compare a question with every one of them |
| Open models in Databricks | The same kind of models in Bedrock | It [speaks the language of OpenAI](https://docs.aws.amazon.com/bedrock/latest/userguide/inference-chat-completions-mantle.html), which our agents use already |
| Passwords in the settings | IAM roles, and Secrets Manager for the few that are left | Nobody can copy the password of a role, because there is none. Databricks [accepts such a role](https://docs.databricks.com/aws/en/dev-tools/auth/provider-aws-iam) as a sign-in |
| Our own sign-in page | The accounts of the company, with OpenID Connect | It brings a second factor, and who leaves the company loses access |
| Grafana in a container | The same collector, sending to CloudWatch or to a rented Grafana | [Only the address changes](decisions/0025-one-open-standard-for-monitoring.md) |

## What it costs

List prices of N. Virginia for a month of 730 hours:

| | Dollars a month |
| --- | --- |
| Four services, two copies each: 2.5 processors and 7 GB of memory | 97 |
| Private doors to Bedrock, the images, the logs and the secrets, in two zones | 73 |
| Database with a second copy, 20 GB | 52 |
| The way out to Databricks (one NAT gateway) | 37 |
| Load balancer | 24 to 30 |
| Logs, images, secrets | about 5 |
| Language models for 20 investigations | 0.10 |
| **Together** | **about 290** |

Databricks comes on top, for the minutes in which its jobs run.

**The language models cost almost nothing.** With 20 cases a month, we do not pay for the work. We pay for everything that waits for work.

**The wall around the agents costs $73.** The agents read texts of strangers, so they must not reach the internet. On Kubernetes, [one rule](../deploy/recall-radar/templates/who-may-call.yaml) does this for free. On AWS, they need a private door to each service that they may still reach. We would save on everything else first. One copy of each service, one copy of the database and no private doors would cost about $140.

## What would have gone wrong

Nothing of this stands on a price list. We found it by comparing the limits of each service with our code:

1. **Investigations would stop after 15 seconds.** Service Connect, the part of ECS that connects our services, waits [15 seconds for a whole answer](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/service-connect-concepts-deploy.html). Ours needs 10 to 30, and up to five minutes when a model pauses. One setting switches this limit off, but somebody has to know it.
2. **The first investigation of a day would fail.** We ask for answers in a fixed form. Bedrock [needs up to 90 seconds](https://docs.aws.amazon.com/bedrock/latest/userguide/structured-output.html) when it sees a form for the first time, and it keeps the form for 24 hours. Our agents give up after 25 seconds.
3. **Our guard is not available.** Bedrock [switches off llama-4-maverick](https://docs.aws.amazon.com/bedrock/latest/userguide/model-lifecycle-legacy.html) on March 30, 2027, and new customers cannot use it any more. Another model has to pass the [search for planted instructions](decisions/0018-assume-the-model-obeys-the-wrong-person.md) and the [exam](decisions/0032-every-claim-needs-a-source.md) first. It may be a new one, such as Claude Haiku 5.5, because these two tests have nothing to do with the past. Only the writer [must not know](decisions/0015-test-agents-on-what-they-cannot-know.md) the recalls of our other test. Our code also takes only one model of your own today, so the names of all three have to become settings.
4. **All people would share one limit,** as long as we keep our own sign-in page. Our door allows [two password tries a second](decisions/0035-a-limit-at-the-door.md) for each address. Behind a load balancer, everybody comes from the address of the balancer. nginx has to read the real one from a header.

Then we would measure again, before anybody uses it: the agents on [the same 90 warnings and 40 attacks](decisions/0024-no-change-of-the-agents-without-a-measurement.md), and the search in pgvector on [the same 278 questions](decisions/0014-filter-rewrite-then-search-both-ways.md).

## Why not Lambda, if it costs nothing while nobody asks?

It would be much cheaper: about $65 a month by our estimate. Our containers can run as Lambda functions with a [small adapter](https://aws.github.io/aws-lambda-web-adapter), and they would stay within the free amount. The wall costs $29. Aurora, a database that [goes to sleep](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-serverless-v2-auto-pause.html) when nobody is connected, costs $27 with one copy, if people work 220 hours a month.

Two old reasons against it are gone. Lambda now [starts containers from a picture of their memory](https://aws.amazon.com/about-aws/whats-new/2026/07/aws-lambda-snapstart-container/), so that even Java is ready quickly. And API Gateway [passes on an answer piece by piece](https://docs.aws.amazon.com/apigateway/latest/developerguide/response-transfer-mode.html), for up to 15 minutes. Three reasons are left, and all of them stand in our own files:

- **nginx would go, and the rules at our door with it.** It limits the password tries, and it asks whether a person is signed in before the agents start. Both would have to be built again with other tools, and tested again.
- **The database would never sleep.** One open connection keeps it awake, and our case service holds ten, day and night.
- **And if it slept, the first click of the day would fail.** The database needs 15 to 30 seconds to wake up. Our service gives up after two, and it does so on purpose, since [our database froze once](incidents/2026-12-30-frozen-database.md).

So we would begin with the first way, because it runs exactly what we have tested. If the system stays this small, the change saves about $2,700 a year, and then it is worth the work.

## What else we would leave out

- **AgentCore, the home that AWS built for agents.** Each investigation would run in a small machine of its own, and [waiting for a model costs no processor time](https://aws.amazon.com/bedrock/agentcore/pricing/). It knows LangGraph and MCP, so our agents would fit. But today it would save about $20 a month, and we would have two ways to release and to watch. With the agents of several teams, or thousands of investigations, we would take it.
- **SageMaker for the ranking.** Our model learns in less than a minute and works once a month. Databricks does that next to the data.

## Where the prices come from

From the [official price lists of AWS](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/price-changes.html), published in December 2026:

- Fargate: $0.04048 for a processor hour, $0.004445 for a GB hour. The sizes follow our [Helm chart](../deploy/recall-radar/values.yaml).
- RDS db.t4g.small in two zones: $0.065 an hour, and $0.23 a month for each GB. Aurora: $0.12 for an hour with one unit, which has 2 GB of memory.
- Private door: $0.01 for an hour in one zone. NAT gateway: $0.045 an hour. Load balancer: $0.0225 an hour. Public address: $0.005 an hour. EKS: $0.10 an hour.
