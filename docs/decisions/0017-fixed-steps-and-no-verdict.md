# Decision 17: fixed steps, one model, and no verdict

**Decision:** code decides the order of the steps. The language model does two jobs: it names the failure, and it drafts the case. It gives no advice and no chance of a recall. We use the small model gpt-oss-20b, and gpt-oss-120b takes over when it does not answer.

*Changed on January 1, 2027: one draft does both jobs, and the search for recalls comes after it. [Decision 26](0026-two-models-must-agree-on-a-recall.md) tells why. The comparison below was made with the first order.*

## What we compared

150 past warnings from July to December 2024, 36 of them followed by a recall within 12 months. The tools, the data, the form of the case and the check by code were the same for all.

| Way | Who decides what to look at |
| --- | --- |
| Fixed steps | Code. It reads the newest complaints and searches for recalls of this vehicle and of others |
| One agent | The model. It has the three tools and at most eight rounds, then it reports |
| A team | Three agents with their own jobs: one reads complaints, one searches recalls, one looks for reasons against a defect. Each reads the reports of those before |

| | Fixed steps | One agent | A team | Fixed steps, **small model** |
| --- | --- | --- | --- | --- |
| Named the failure that was recalled later | 39% (14 of 36) | 44% (16) | 47% (17) | 44% (16) |
| The same for a recall of another maker (luck) | 19% (7) | 22% (8) | 28% (10) | 22% (8) |
| Names a past recall | 41% | 9% | 19% | 28% |
| First draft without a wrong quote or recall number | 55% | 61% | 63% | 83% |
| Calls to the model | 2.6 | 3.1 | 5.4 | 2.2 |
| Tokens | 10,300 | 12,700 | 19,600 | 8,100 |
| Order of the stated chances (0.50 is a coin toss) | 0.47 | 0.51 | 0.51 | 0.42 |

"Named the failure" comes from a second language model, a judge. It reads the draft and the later recall and says whether both describe the same problem. Before we trusted it, 36 pairs were read and labelled. The judge agreed on 34 of them. See `services/agent-api/evaluation/labels.csv`. It is not perfectly steady: asked a second time, it changed its verdict on one draft of the single agent.

## Why

- **An agent that may choose sometimes chooses to do nothing.** The task of the single agent said: look for recalls of this vehicle and of other vehicles. In at least 59 of 150 investigations, it wrote its report without using any tool. Only 9% of its cases name a past recall, against 41% with fixed steps. What must happen every time belongs in code.
- **More freedom found nothing more.** The difference between 14 and 17 of 36 can easily be chance, and the ways with more hits also had more hits by luck. Without the luck, all four are between 7 and 8 hits. The team made twice as many calls for that. Published comparisons agree: with the same number of tokens, a single agent usually keeps up with several.
- **The small model is good enough, and more careful.** It names the failure as often as its bigger sister, and 83% of its first drafts contain no wrong quote. It also answers when the big one pauses, which happens now and then in the free service.
- **The answer costs less and is easier to explain.** Every investigation takes the same path, so two cases can be compared, and an auditor can follow each step.
- **The model is no judge of danger.** At first, each case also had an advice and the chance of a recall in percent. A warning with a later recall should get a higher chance than one without. That was true for 42% to 51% of the pairs, and a coin gives 50%. With fixed steps, the advice was "investigate" for 140 of 150 warnings. A number that looks exact and knows nothing does harm, so we removed both. The order of the warnings comes from the model of [decision 8](0008-simple-model-for-warnings.md), which was tested for it.

## What it costs

- **No surprises.** If a complaint hints at something that our steps do not cover, such as a recall in another country, nobody follows the hint. A free agent could.
- **The numbers are small.** With 36 recalls, only a large difference would show. We can say that freedom did not help visibly. We cannot say that it never helps.
- **The team could be built better.** We gave each version about the same care, and one form of the prompt. A specialist for agent teams might get more out of three agents.

## When to choose differently

- **Let the model choose the tools** when nobody can write down the steps in advance, or when there are many tools and each case needs only a few.
- **Use several agents** when parts of the work can run at the same time, need different rights, or do not fit into one context together.

## Sources

- [Single-Agent LLMs Outperform Multi-Agent Systems on Multi-Hop Reasoning Under Equal Thinking Token Budgets](https://arxiv.org/abs/2604.02460) Many gains of agent teams come from more computing, not from the team
- [Do More Agents Help?](https://arxiv.org/abs/2606.05670) Only one of six agent teams beat a single agent, and some cost several times as much
- [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents) by Anthropic: the difference between workflows and agents, and the advice to start simple
