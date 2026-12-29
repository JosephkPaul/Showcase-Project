# Decision 14: filter by vehicle, rewrite the question, then search both ways

**Decision:** the vehicle goes into a filter. A language model turns the driver's story into one sentence, in the words of a recall. This sentence is searched by keywords and by meaning at the same time, and the two results are merged. There is no re-ranking.

## The two questions

Behind every warning, an investigator asks two things, and each gets its own search and its own measure.

| Question | Filter | Measure |
| --- | --- | --- |
| Was this failure already recalled for this vehicle? | Only recalls of this vehicle | Is the right recall in first place? |
| Did other vehicles have a similar failure? | Only recalls of other vehicles | How many of the first five are about the same part as the right recall? |

## What we compared

300 real questions from [decision 12](0012-real-questions-with-known-answers.md), all 13,865 recalls.

| What is searched | How | This vehicle: right recall first | Other vehicles: same part |
| --- | --- | --- | --- |
| | Blind guess | 20% | 7% |
| The driver's story | Keywords | 58% | 46% |
| | Meaning | 60% | 53% |
| | Both | 62% | 55% |
| | Both, then re-ranked by MiniLM | 48% | 47% |
| | Both, then re-ranked by Jina turbo | 52% | 51% |
| The rewritten sentence | Keywords | 70% | 67% |
| | Meaning | 67% | 65% |
| | **Both** | **70%** | **69%** |
| | Both, then re-ranked by MiniLM | 72% | 69% |
| | Both, then re-ranked by Jina turbo | 68% | 68% |
| Story and sentence together | Both | 66% | 66% |

## Why

- **The filter does most of the work.** It cuts 13,865 recalls down to six or seven. With the filter alone, the right recall is in the top 5 for 97% of the questions.
- **Rewriting is the best addition.** It wins 2 to 13 points on this vehicle and 9 to 17 points on other vehicles (95% ranges). The final test below confirms the second gain. A complaint is a long story with a tow truck, a dealer and an insurance company. A recall is one sentence about a part and how it fails. The language model removes the side remarks and uses the words of an engineer. It may not name the car or add facts.
- **Both searches together beat either one alone.** On the driver's story, the lead on other vehicles is 7 to 12 points over keywords and 0.1 to 6 points over meaning. On the rewritten sentence, it still beats meaning alone, but keywords are so close that the difference can be luck. We keep both, because the merge happens inside the search service and costs no extra time, and because it also works when there is no rewritten sentence.
- **Re-ranking did not help.** A re-ranker reads the question together with each of the best 20 recalls and sorts them again. With the driver's story, both small models did harm: the better one lost 3 to 17 points on this vehicle and 2 to 7 points on other vehicles. With the rewritten sentence, the harm was gone, but there was no certain gain either, and each search took seven to thirteen times as long. This fits our guess that these models are made for short questions. The re-ranker that Databricks hosts could not be tested, because the free workspace refused after a few questions.

## The final test

These 278 questions are newer and about other recalls. They were used twice: first for the story, then once more for the rewritten sentence. Nothing was chosen or changed because of them.

| What is searched | How | This vehicle: right recall first | Other vehicles: same part |
| --- | --- | --- | --- |
| | Blind guess | 23% | 8% |
| The driver's story | Keywords | 64% | 49% |
| | Meaning | 61% | 50% |
| | Both | 66% | 54% |
| The rewritten sentence | Keywords | 69% | 69% |
| | Meaning | 68% | 66% |
| | **Both, our choice** | **69%** | **70%** |

On other vehicles, rewriting wins 13 to 21 points. On this vehicle, the gain shrank from 8 points to 3, and 3 points can be luck. So rewriting is certain to help with similar failures and only likely to help with the recall of the same vehicle.

## The number that fooled us

At first we measured one thing only: search all recalls without a filter, and count how often the right one is in the top 5. Meaning reached 66%, and re-ranking raised it to 78%. That looked like a clear win for re-ranking.

Then we asked what the search really matched. Recall texts begin with a list of vehicles, and drivers name their car. So we took the name away, first from the recalls and then from the questions:

| What the search can see | Right recall in the top 5, no filter |
| --- | --- |
| Car names on both sides | 66% |
| No car names in the recalls | 11% |
| No car names in the questions | 8% |

Most of the 66% came from matching car names. Re-ranking had only become better at that. A filter does the same job exactly, for free. So we stopped using this number to decide.

The recall texts keep their list of vehicles. Without it, the answers to the two real questions hardly changed: searching by meaning, 57% instead of 60% for this vehicle, and 54% instead of 53% for other vehicles. A search without a filter became much worse.

## What it costs

- **One call to a language model for each search.** That takes well under a second, and the free workspace allows about one call per second. In stage 5 the agent is a language model itself, so it can write this sentence without an extra call.
- **The sentence can be wrong.** If the model misreads the story, the search looks for the wrong failure. The agent must compare the found recalls with the original story, not with the sentence.
- **The filter needs the exact vehicle.** Our complaints have year, make and model in columns. If a person types a question, the agent must first find out which vehicle they mean.
- **"Same part" is a rough measure.** A recall of the same part can still be a different defect. 70% is a sign that the search understands failures and not a promise.

## When to choose differently

If a search has to answer in a tenth of a second or without a language model, search the story itself both ways. That is the row with 62% and 55%.

Re-ranking pays when there is no filter and many candidates look alike, for example in a large collection of documents. Databricks reports about 15% better quality for its own. It is worth another try with a stronger model or a graphics card, which the free workspace does not offer.

## Sources

- [Databricks: retrieval quality guide](https://docs.databricks.com/aws/en/ai-search/retrieval-quality). It recommends to measure first, then to search both ways, filter, re-rank and only later rewrite questions, and calls filters the biggest lever
- [When do Generative Query and Document Expansions Fail?](https://ar5iv.labs.arxiv.org/html/2309.08541) Rewriting by a language model helps weak search models and generally harms strong ones. The exception is long questions, which is our case
- [The Fusion Tax](https://arxiv.org/abs/2610.30612): merging by place helps when both searches are about equally good, and hurts when one is much weaker. So it has to be measured on your own data
