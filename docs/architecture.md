# The whole system on one page

Recall Radar has two halves. Databricks does the slow work, and the list of warnings changes once a month: it loads, cleans, learns and ranks. The product does the work of the moment: a person opens a warning, agents gather the evidence, and the person decides.

```mermaid
flowchart TB
  person(["Investigator"]) --> page["Page<br/>React"]
  subgraph product["The product: Docker or Kubernetes"]
    page --> agents["Agents<br/>FastAPI, LangGraph"]
    page --> cases["Case service<br/>Spring Boot"]
    agents -- "draft" --> cases
    agents --> tools["Evidence server, can only read<br/>MCP"]
    cases --> pg[("PostgreSQL<br/>cases, audit trail")]
  end
  subgraph db["Databricks"]
    models["Open language models<br/>gpt-oss, llama-4"]
    search["Search for past recalls<br/>AI Search"]
    lake["Clean tables<br/>Auto Loader, Delta Lake"]
    rank["Two models: name the part, rank the parts<br/>MLflow"]
    lake --> search
    lake --> rank
  end
  agents --> models
  tools --> search
  tools --> lake
  rank -- "20 warnings a month" --> cases
  agency[("Complaints and recalls<br/>NHTSA")] --> lake
```

## Four borders that matter

A border is a place where we stop trusting what comes in.

| Border | What we do there |
| --- | --- |
| The files of the agency | The layout is checked before anything changes. Broken lines go to a table of their own. The original is kept |
| The text of a complaint | Strangers wrote it. A second model looks for planted orders. Code looks up each quote, and the second model names the source of each claim. The draft cannot name a recall at all: code adds the ones that two models call the same failure |
| From the agents to the case service | The agents sign in like everybody else. They may leave a draft and nothing more |
| From the browser to the services | A session in the database, a cookie that scripts cannot read, and a second value for each change. Nobody may try more than two passwords a second, and the account of the agents [does not work from outside](decisions/0035-a-limit-at-the-door.md) |

## The six decisions with the largest effect

| Decision | What we gave up |
| --- | --- |
| [Two services](decisions/0001-two-backends.md): the agents cannot change a case | One more service to run |
| [Judge by replaying the past](decisions/0007-judge-by-replaying-the-past.md) | Each year of data can be a final test only once |
| [A simple model for the ranking](decisions/0008-simple-model-for-warnings.md) | Perhaps a little quality, if there were more recalls to learn from |
| [Fixed steps for the agents](decisions/0017-fixed-steps-and-no-verdict.md) | They cannot follow a surprise |
| [Agents draft, people decide](decisions/0019-agents-draft-people-decide.md) | Speed |
| [A release that can go back](decisions/0022-a-release-that-can-go-back.md) | Tables may only get additions, and each release takes longer |

What can go wrong, and what we do about it, is in the [list of risks](risks.md). [The same system on AWS](on-aws.md) is a plan: what would move, what it would cost, and what would have gone wrong. All [decision records](decisions/) have the options that we did not choose, and the sources.
