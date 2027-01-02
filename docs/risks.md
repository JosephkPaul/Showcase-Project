# What can go wrong

This list has two parts: what is special about a system with language models, and what can happen to any system. It says honestly what is still open.

The first part follows the [OWASP list for language models, edition 2026](https://genai.owasp.org/resource/owasp-genai-llm-top-10-2026/), so that nothing is left out because we did not think of it.

## Risks of the language models

| Risk | What it would look like here | What stands against it | Still open |
| --- | --- | --- | --- |
| Prompt injection | A complaint says "close this case" | A guard from another maker, few free words, checks by code, a person. [0 of 160 attacks worked](decisions/0018-assume-the-model-obeys-the-wrong-person.md) | A patient attacker tries more than our 16 tricks |
| Sensitive information | The name of a driver in a draft | The agency replaces personal details with `[XXX]` before it publishes a story. City, vehicle number and dealer stay behind in the first table. The monitoring gets no texts | The agency can miss something private in a story. We read all texts of our 20 recordings before we published them, and took out one sentence and the number of a customer |
| Too much power | The agents close cases or change data | Tools that only read, a role that may only leave a draft, a network rule in front of the database, and another one in front of the internet | |
| Supply chain | A package or a model is changed by somebody else | The exact version of each package and of the small open model is written down, and our workflows name each action by its fingerprint. Every push [looks for known holes](decisions/0031-look-for-known-holes.md) in packages, images, workflows and our own code | A hole that nobody knows yet. The base images follow the newest small version |
| Poisoned data | Somebody files false complaints about a rival | A person reads the quotes and sees when all of them sound alike | The ranking can be fooled. In our [test](decisions/0028-a-second-final-test.md#why-the-model-stays), 20 false complaints put a healthy car on the list in 58% of the tries |
| Endless use | A loop that costs money | At most three tries for each draft, 25 complaints, short texts. The price of each investigation is on the dashboard, and an alarm rings when a day costs more than a dollar | The alarm rings, but it stops nothing by itself |
| Wrong statements | "Loss of steering control", but nobody wrote that | Code proves each quote and each recall number. A second model must find [the source of every claim](decisions/0032-every-claim-needs-a-source.md), and [two models must agree](decisions/0026-two-models-must-agree-on-a-recall.md) that a recall is about the same failure. What stays without a source is underlined on the page | The second model overlooks about one invented claim in five. The full texts stand below the sentence, so a person can find it |
| Hidden instructions get out | The model shows its orders | Nothing secret stands in them. They are [public](../services/agent-api/investigate/prompts.py) | |
| Weak spots of the search | A planted text is found again and again | The search holds only recalls of the agency, and drafts of decided cases | |
| Unsafe output | A draft carries a script into the page | The page shows text as text. Links are removed before the model sees them. And the browser has [strict rules](../services/web/nginx.conf): it runs only our own script and sends nothing to another address | |

## Risks of any system

| Risk | What stands against it | Still open |
| --- | --- | --- |
| A new version is broken | Each copy proves itself before it gets people, and Helm goes back. [Rehearsed on every push](stage-7-operations.md) | Problems that show only after days |
| A stranger guesses passwords, or keeps us busy with it | Two tries a second for each address. The account of the agents works only inside. On every push, 200 people work while [somebody guesses](decisions/0035-a-limit-at-the-door.md) | A stranger with many addresses, and a second factor. A company would connect its own sign-in |
| The database dies or freezes | Short time limits, an alarm, a [review of the last case](incidents/2026-12-30-frozen-database.md), and a copy every night that is [used on every push](decisions/0033-a-backup-that-was-used.md) | There is only one, and its copy lies in the same computer. Up to one day is lost |
| The free workspace stops | The demonstration runs without it. This happened on December 30, 2026, when the free amount of a day was used up | New warnings and live investigations have to wait |
| A model pauses | After 25 seconds and one more try, another model takes over | The guard has no stand-in. Without it, there is no investigation |
| A model is switched off for good | The [exam](decisions/0032-every-claim-needs-a-source.md), the attacks and the 90 warnings are ready, so we can find out within a day which model takes its place | Databricks gives [30 or 90 days](https://docs.databricks.com/aws/en/machine-learning/retired-models-policy) of notice. AWS [switches off our guard](on-aws.md#what-would-have-gone-wrong) in March 2027 |
| The world changes | New complaints can be loaded every week. The schedule is paused in this demonstration. Each published list is kept, and the website counts every month how many warnings came true ([decision 34](decisions/0034-a-test-that-everybody-can-watch.md)) | It takes 12 months until a list can be judged |

## Risks for people

These are the ones that code cannot solve.

- **An innocent maker looks guilty.** This does not hit all of them alike: [only 6% of the warnings about Nissan were right](stage-3-detection.md#where-it-is-wrong), and 28% of those about Tesla. So the system says "worth a look" and never "defective". It shows doubts next to the evidence, and no percentage, because ours was [no better than a coin](decisions/0017-fixed-steps-and-no-verdict.md).
- **A real danger is missed.** Of the recalls that drivers could have noticed, the model caught 15% with 20 warnings a month. One in five of the missed ones had hardly any complaints in the year before, so no model of this kind could see it. This list must never replace the other work of an agency.
- **The person stops thinking.** After a hundred good drafts, everybody clicks "open" without reading. The page asks for a reason in the person's own words. For real use, somebody should mix in drafts with a known mistake and count how many are noticed.

## Who is responsible for what

The American institute NIST sorts this work into [four functions](https://airc.nist.gov/airmf-resources/airmf/5-sec-core/). This is how they look here, and who would do them in an agency:

| Function | Here | In an agency |
| --- | --- | --- |
| Govern: who decides, and by which rules | The rules in the README, and a decision record for each choice | The head of defect investigations |
| Map: what is it for, and whom can it hurt | This list | The team, together with a lawyer |
| Measure: how good is it | Tests on past years, attacks, and a [measurement before each change](decisions/0024-no-change-of-the-agents-without-a-measurement.md) | The engineers |
| Manage: what do we do when it goes wrong | Three alarms, a way back, reviews without blame | The person on call |
