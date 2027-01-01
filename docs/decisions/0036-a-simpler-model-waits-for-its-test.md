# Decision 36: a simpler model waits for its test

**Decision:** our model stays. A simpler one did better on the years that we use to choose, so it runs next to ours in every replay from now on. The year 2026 decides between them.

## Problem

We looked at [where the model is wrong](../stage-3-detection.md#where-it-is-wrong). More than a third of its warnings from 2015 to 2025 were about air bags, and these were right less often than the others (11.5% against 16%). From 2015 to 2017, it was even 71%. In these years, one recall after the other came for the air bags of one supplier, Takata, about 67 million in the end.

The model knows two things about a part. Some numbers say how often this part was recalled in the last two years, and they calm down when a wave is over. But each part also has a weight of its own, learned from all years. That one never forgets.

## What we tried

Every idea judged the same 48 months, 2019 to 2022, with 20 warnings each:

| | Right | 95% range against our model, in points | Caught | 95% range against our model, in points | Warnings about air bags |
| --- | --- | --- | --- | --- | --- |
| Our model | 13.5% | | 16.0% | | 246 of 960 |
| **No weight for each part** | **15.2%** | -0.2 to +3.5 | **18.7%** | 0.0 to +5.3 | 50 |
| At most 3 of 20 warnings about one part | 14.4% | -0.6 to +2.3 | 18.5% | +0.5 to +4.6 | 144 |
| At most 5 of 20 | 13.9% | -0.6 to +1.2 | 16.7% | -0.5 to +1.8 | 211 |
| Learns only from the last 5 years | 14.4% | -0.6 to +2.3 | 16.7% | -1.2 to +2.6 | 266 |
| Learns only from the last 3 years | 13.9% | -1.4 to +2.2 | 16.0% | -2.3 to +2.5 | 201 |

The best idea is also the simplest. It takes two dozen weights away and adds nothing. [This run](https://github.com/JosephkPaul/Showcase-Project/actions/runs/53153230119) on a machine of GitHub has all the numbers.

## Why we do not switch today

- **It can still be luck.** The range of the first number begins just below zero, and who tries five ideas finds a lucky one more easily.
- **Most of the lead comes from one year.** In 2019, the simpler model was right in 13.8% of its warnings, and ours in 8.8%. In the three years after that, it was 15.7% against 15.2%. The wave of air bags was over, and so was most of the difference.
- **It is a little easier to fool.** [Twenty false complaints](https://github.com/JosephkPaul/Showcase-Project/actions/runs/53154695271) put a healthy car on its list in 66% of our tries, and on the list of our model in 58%.
- **No fair test is left.** Every year up to 2025 was looked at. It was even this look that gave us the idea.
- **The promise belongs to our model.** The numbers on our first page were measured with it, and the [public list](0034-a-test-that-everybody-can-watch.md) comes from it. With another model, we would have to say: "probably better, but never tested."

## The plan

Written on January 1, 2027. Nobody has looked at the warnings of 2026 yet, because their answers are complete only when December 2027 is over.

- **Test:** `python repeat.py --years 2026`, run once, in January 2028. 240 warnings for each model, and both learn only from what was known before 2026.
- **Rule:** if the simpler model is right at least as often, it takes over. It does not have to prove that it is better. One year is too short for that, and being simpler is an advantage of its own.
- **Until then, nothing changes,** and nobody tries the simpler one on the years before 2019 or after 2022 to find more arguments.

Databricks calls such a pair champion and challenger. The challenger does the same work as the champion, but nobody acts on it.

## What it costs

- If the simpler model really is better, readers get a few right warnings less until then: one in three months, going by the table.
- Each replay learns one model more. That takes about 20 seconds for each year.

## When to choose differently

If a wrong warning were dangerous, or if the gain were large, we would not wait for a calendar. Then a list of each model would go to people who check both, without knowing which is which.

## Sources

- [MLOps workflows](https://docs.databricks.com/aws/en/machine-learning/mlops/mlops-workflow), on the champion and the challenger
- [Takata recall spotlight](https://www.nhtsa.gov/equipment/takata-recall-spotlight), on the size of these recalls
