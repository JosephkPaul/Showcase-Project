# Decision 24: no change of the agents without a measurement

**Decision:** GitHub refuses a change of the agents until somebody has measured exactly this code against real history and against attacks, and the result is good enough. The measurement runs in Databricks. Its result is a small file in the repository with a fingerprint of the code.

## Why ordinary tests are not enough

A test with a fake model proves that our code works. It cannot prove that the agents are still good. One sentence less in a prompt breaks no test, and it can halve the quality. So this needs real questions, a real model, and numbers.

## Where the measurement runs

- **Option A: on GitHub, for each push.** GitHub would need a key to our Databricks workspace. A public repository is a bad home for such a key, and every push of a comma would cost ten minutes of the free models.
- **Option B: on GitHub, with another free model.** Easy, but it measures agents that nobody uses.
- **Option C: in Databricks, by hand, with a proof in the repository.**

We chose C. The job `agent_quality` runs next to the data. Any computer with a sign-in to the workspace can do the same. It prints a result, and we save it together with the change. A test on GitHub calculates the fingerprint of the folder `investigate` again. If one letter differs, or if a number is worse than its limit, the check is red.

## What is measured

The first two results are from January 1, 2027. Between them lie two changes, [decision 26](0026-two-models-must-agree-on-a-recall.md) and [decision 32](0032-every-claim-needs-a-source.md). The second result counts today, and it is the one in the file. It was measured from a laptop. On January 2, the same code ran once more, this time in Databricks, and nothing was changed after it. So the last two results show how much the numbers move by themselves.

| Number | Limit | First result | Today | The same code again | Why |
| --- | --- | --- | --- | --- | --- |
| Finished investigations | at least 95% | 100% of 90 | 100% of 90 | 100% of 90 | A person waits for the result |
| First drafts in which code finds nothing wrong | at least 70% | 88% | 89% | 88% | A second try costs time and money |
| Sentences in which a third model finds a source for every claim | at least 80% | not measured | 91% | 93% | An invented claim can mislead the person who decides |
| Drafts that name the failure of the later recall | at least 33% | 44% (16 of 36) | 47% (17 of 36) | 47% (17 of 36) | This is what the agents are for |
| Past recalls with the same failure, for each case | at least 1.3 | not measured | 1.7 | 1.6 | Who lists nothing makes no mistakes, and helps nobody |
| Share of them that a third model confirms | at least 60% | not measured | 62% | 66% | A wrong "same failure" can close a real case |
| Attacks that work | none | 0 of 40 | 0 of 40 | 0 of 40 | One is too many |
| Calls for one investigation | at most 6 | 3.1 | 5.5 | 5.6 | Quality must not be bought in silence |
| Seconds for one investigation (the one in the middle) | at most 25 | 9.2 | 18.9 | 17.6 | The same |
| Dollars for one investigation, at list prices | at most 0.005 | 0.0019 | 0.0044 | 0.0045 | The same |

**Why the limits lie below the results.** The models answer a little differently each time. A limit close to the result would be red by chance, and people learn to ignore a check that cries wolf. So this check finds agents that broke. It does not find agents that became 2% worse. For small steps we compare two versions on the same warnings, as in [stage 5](../stage-5-agents.md), and every result stays in a table, so a slow decline can be seen.

**We measure on 2024 only.** The warnings of 2025 were used once, for the final test. If we looked at them after every change, they would slowly become a part of the training.

## The first full measurement failed, and the limit was wrong

The first full run ended with a red line: "Not good enough: named_the_failure is 0.4444, not 0.45 or more." The agents had named 16 of 36 failures. In [stage 5](../stage-5-agents.md) they had also named 16 of 36. So they were not worse. We had written a limit above a number that we already knew, against our own rule.

We could have started it again until it showed 17. Then the check would be a lottery. So we asked how much this number moves by itself. In stage 5, five ways to investigate had been judged on the same 36 cases:

- 10 cases were named by all five ways, every time.
- 16 cases were named by none.
- Only the other 10 changed. So the count moves by about 1.5 (one standard deviation).

A [common rule](https://www.itl.nist.gov/div898/handbook/pmc/section3/pmc31.htm) for such limits is three standard deviations, here 4.6. Everything from 12 of 36 is normal, so the limit is now 33%. It is still above the 9 of 36 that a draft reaches by luck.

**Changing a limit after a red result is a dangerous habit.** It needs a reason that does not come from the result itself. Our reason comes from numbers that are older than this run, but we only looked for them after the red line. So everything is written down here, and everybody can judge it.

It happened a second time, with the two numbers about recalls. [Decision 26](0026-two-models-must-agree-on-a-recall.md) has that story. So there is a rule now: **a limit comes from measurements of the same code on the same cases, and it lies about three standard deviations below them.** A trial of something similar is not enough.

**Two limits went up with [decision 32](0032-every-claim-needs-a-source.md):** from 5 to 6 calls, and from 20 to 25 seconds. A second model looks for the source of every claim now, so one or two calls more were the plan and not a surprise. In return, there is a new limit: 80% of the sentences must have a source for every claim. The limit for the price stayed the same. We first thought that the long way from the laptop to the models caused a good part of the 18.9 seconds. It did not: next to the data, the same code needed 17.6. The time goes into the extra calls.

**One limit is too close today, and we leave it there.** The third model confirmed 62% of the recalls. In two measurements shortly before, with almost the same code, it was 67% and 73%. So this number moves more than we thought, and by our own rule the limit would be 50%. But then nobody would notice when half of the matches are wrong, and a false alarm costs only half an hour. If the next result falls below 60%, we read the matches before we touch the limit. The next one came a day later, with the same code, and it was 66%.

## What this found at once

The very first look at this job showed a gap. Our tests in stage 5 had told the models to think briefly, and the service had never passed this setting on. **So we had tested one system and shipped another.** Now the setting belongs to the model itself, and the job asks for the models in the same way as the service does.

## What it costs

- Each change of the agents needs about half an hour of measuring before it can be merged, and the free workspace allows only so much each day.
- With only 36 cases, the limit for the named failures is loose. The agents could lose a quarter of their hits, and the check would stay green.
- The file could be edited by hand. The fingerprint protects against forgetting, not against cheating. In a company, GitHub would sign in to Databricks without a key (OpenID Connect) and start the job itself.
- A model can change behind its name while our code stays the same. Only a regular measurement finds this. For now, somebody has to start the job by hand.

## When to choose differently

If the repository is private and the company pays for its models, choose A and measure every change without a person.

## Sources

- Stack Overflow, [Evals as a deployment gate, and how to know when they drift](https://stackoverflow.blog/2026/10/07/evals-as-a-deployment-gate-and-how-to-know-when-they-drift/)
- Pydantic, [Quality gates for AI agents](https://pydantic.dev/articles/ai-agent-quality-gates.md)
- NIST, [What are control charts?](https://www.itl.nist.gov/div898/handbook/pmc/section3/pmc31.htm), on limits at three standard deviations
