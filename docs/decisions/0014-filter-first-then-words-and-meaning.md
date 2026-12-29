# Decision 14: filter by vehicle, then search by words and by meaning

**Decision:** the vehicle goes into a filter. Inside it, one search by keywords and one by meaning run together, and their results are merged. There is no re-ranking and no rewriting of the question.

## The two questions

Behind every warning, an investigator asks two things, and each gets its own search and its own measure.

| Question | Filter | Measure |
| --- | --- | --- |
| Was this failure already recalled for this vehicle? | Only recalls of this vehicle | Is the right recall in first place? |
| Did other vehicles have a similar failure? | Only recalls of other vehicles | How many of the first five are about the same part as the right recall? |

## What we compared

300 real questions from [decision 12](0012-real-questions-with-known-answers.md), all 13,865 recalls.

| Way to search | This vehicle: right recall first | Other vehicles: same part | Seconds |
| --- | --- | --- | --- |
| Blind guess | 20% | 7% | |
| Keywords | 58% | 46% | 0.1 |
| Meaning | 60% | 53% | 0.1 |
| **Both** | **62%** | **55%** | **0.1** |
| Both, then re-ranked by MiniLM | 48% | 47% | 0.8 to 1.8 |
| Both, then re-ranked by Jina turbo | 52% | 51% | 1.0 to 2.2 |

## Why

- **The filter does most of the work.** It cuts 13,865 recalls down to six or seven. With the filter, the right recall is in the top 5 for 97% of the questions.
- **Both together are best on both questions.** For other vehicles the lead is certain: 7 to 12 points over keywords, and 0.1 to 6 points over meaning (95% ranges). For this vehicle the three are too close to call. The merge happens inside the search service and costs no extra time. The final test on 278 newer questions confirmed the choice: 66% and 54%, see the [stage 4 guide](../stage-4-retrieval.md).
- **Re-ranking made it worse.** A re-ranker reads the question and each of the best 20 recalls together and sorts them again. Both small open models did harm on both questions. The better one, Jina, lost 3 to 17 points on this vehicle and 2 to 7 points on other vehicles (95% ranges), and made the search ten to twenty times slower. Our guess is that they learned from short web questions, while a complaint is a long story full of side remarks. The re-ranker that Databricks hosts could not be tested. In the free workspace it refused after a few questions.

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

- The filter needs the exact vehicle. Our complaints have year, make and model in columns. If a person types a question, the agent must first find out which vehicle they mean.
- "Same part" is a rough measure. A recall of the same part can still be a different defect, so 55% is a sign that the search understands failures and not a promise.
- About four times in ten, the first recall is not the right one. The agent must read the first five and not only the first.

## When to choose differently

Re-ranking pays when there is no filter and many candidates look alike, for example in a large collection of documents. Databricks reports about 15% better quality for its own. It is also worth another try with a stronger model or a graphics card, which the free workspace does not offer.

## Sources

- [Databricks: retrieval quality guide](https://docs.databricks.com/aws/en/ai-search/retrieval-quality). It recommends to measure first, then to search both ways, filter, re-rank and only later rewrite questions, and calls filters the biggest lever
- [Query expansion by language models](https://ar5iv.labs.arxiv.org/html/2309.08541): helps weak search systems and hurts strong ones
- [The Fusion Tax](https://arxiv.org/abs/2610.30612): merging by place helps when both searches are about equally good, and hurts when one is much weaker. So it has to be measured on your own data
