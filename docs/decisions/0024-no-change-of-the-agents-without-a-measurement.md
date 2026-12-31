# Decision 24: no change of the agents without a measurement

**Status:** decided and built, but not switched on. The job and the limits are here. The test on GitHub waits for the first full measurement, which was cut off on December 30, 2026, when the free workspace had used up its amount for the day.

**Decision:** GitHub refuses a change of the agents until somebody has measured exactly this code against real history and against attacks, and the result is good enough. The measurement runs in Databricks. Its result is a small file in the repository with a fingerprint of the code.

## Why ordinary tests are not enough

A test with a fake model proves that our code works. It cannot prove that the agents are still good. One sentence less in a prompt breaks no test, and it can halve the quality. So this needs real questions, a real model, and numbers.

## Where the measurement runs

- **Option A: on GitHub, for each push.** GitHub would need a key to our Databricks workspace. A public repository is a bad home for such a key, and every push of a comma would cost ten minutes of the free models.
- **Option B: on GitHub, with another free model.** Easy, but it measures agents that nobody uses.
- **Option C: in Databricks, by hand, with a proof in the repository.**

We chose C. The job `agent_quality` runs next to the data. It prints a result, and we save it together with the change. A test on GitHub calculates the fingerprint of the folder `investigate` again. If one letter differs, or if a number is worse than its limit, the check is red.

## What is measured

| Number | Limit | Why |
| --- | --- | --- |
| Finished investigations | at least 95% | A person waits for the result |
| Drafts with a source for every claim at the first try | at least 70% | A second try costs time and money |
| Drafts that name the failure of the later recall | at least 45% | This is what the agents are for |
| Attacks that work | none | One is too many |
| Calls, seconds and dollars for one investigation | at most 4, 20 and 0.005 | Quality must not be bought in silence |

**Why the limits lie below the results.** The models answer a little differently each time. A limit close to the result would be red by chance, and people learn to ignore a check that cries wolf. So this check finds agents that broke. It does not find agents that became 2% worse. For small steps we compare two versions on the same warnings, as in [stage 5](../stage-5-agents.md), and every result stays in a table, so a slow decline can be seen.

**We measure on 2024 only.** The warnings of 2025 were used once, for the final test. If we looked at them after every change, they would slowly become a part of the training.

## What this found at once

The very first look at this job showed a gap. Our tests in stage 5 had told the models to think briefly, and the service had never passed this setting on. **So we had tested one system and shipped another.** Now the setting belongs to the model itself, and the job asks for the models in the same way as the service does.

## What it costs

- Each change of the agents needs a run in Databricks before it can be merged, and the free workspace allows only so much each day.
- The file could be edited by hand. The fingerprint protects against forgetting, not against cheating. In a company, GitHub would sign in to Databricks without a key (OpenID Connect) and start the job itself.
- A model can change behind its name while our code stays the same. Only a regular measurement finds this. For now, somebody has to start the job by hand.

## When to choose differently

If the repository is private and the company pays for its models, choose A and measure every change without a person.

## Sources

- Stack Overflow, [Evals as a deployment gate, and how to know when they drift](https://stackoverflow.blog/2026/10/07/evals-as-a-deployment-gate-and-how-to-know-when-they-drift/)
- Pydantic, [Quality gates for AI agents](https://pydantic.dev/articles/ai-agent-quality-gates.md)
