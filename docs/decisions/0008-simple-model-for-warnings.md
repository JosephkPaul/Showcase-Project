# Decision 8: a simple weighted model gives the warnings

**Decision:** logistic regression, a sum of 19 weighted numbers plus the part, ranks the vehicle parts.

## Options

We replayed 2019 to 2022 with 20 warnings a month. "Right" means recalled within 12 months.

| Way of ranking | Right | Idea |
| --- | --- | --- |
| Random pick | 3.2% | The floor |
| Most complaints | 5.4% | What most people would try first |
| More than similar vehicles | 7.4% | The method drug safety agencies use |
| Fastest growth | 9.0% | More complaints than its own yearly average |
| Jump against its own past | 9.8% | Growth, but careful with small numbers |
| Decision trees | 11.2% | The usual strong choice for tables |
| **Logistic regression** | **14.6%** | All of these numbers together |

In earlier tries, other settings for the trees reached up to 13.0%, and a mix of both models 13.4%.

## Why logistic regression

- **It was right most often.** Luck alone does not explain its lead. The lead is 5.9 to 12.5 points over counting, and 0.7 to 5.8 points over the trees (95% ranges). Because we picked the winner on these same years, only the later test years give a fair number. They are in the [stage 3 guide](../stage-3-detection.md).
- **There are few examples.** Only a few hundred noticeable recalls happen in these years. A flexible model starts to learn accidents. A simple one has less room to do so.
- **It can explain itself.** Each number has one weight, so every warning can say what raised it most.

## What we learned from drug safety

Agencies such as the FDA have the same problem as we do: many reports, but no count of how many people take the drug. They compare reports with each other. If 5% of all complaints are about steering, a vehicle with 200 complaints should have about 10 about steering.

They also distrust small numbers. Three complaints where one was expected can be luck. 300 where 100 were expected cannot. Both are three times as many, so the method lowers the first ratio a lot and the second only a little.

We use both ideas. Alone, the comparison with similar vehicles did only slightly better than counting. Many cars have a known weak part for years without a recall. A sudden change says more than a high level.

## What it costs

- Somebody has to choose the numbers that go in. The model cannot find a new kind of pattern by itself.
- The weights get old, because cars and the habits of drivers change.

## How old may the weights be?

We asked in January 2027 what happens if nobody trains the model again. It judged 2019 to 2022 once more, each year with weights that were learned one to five years earlier:

| Age of the weights | Right | Caught | 95% range of "right" against fresh weights, in points |
| --- | --- | --- | --- |
| Fresh | 13.5% | 16.0% | |
| 1 year | 13.6% | 15.3% | -0.7 to +1.0 |
| 2 years | 14.1% | 16.4% | -0.5 to +1.6 |
| 3 years | 12.4% | 14.4% | -2.3 to +0.1 |
| 4 years | 11.5% | 12.8% | -3.6 to -0.4 |
| 5 years | 11.0% | 11.6% | -4.4 to -0.5 |

**Nobody has to hurry.** For two years, nothing gets worse. After four years, the lead over the jump score (11.2%) is gone. In truth, the weights may age a little more slowly: our data begins in 2010, so the older ones also had fewer years to learn from.

Most models do get worse. A study of 32 data sets and four kinds of models saw it in 91% of all cases. So Google tells its engineers to measure how much worse a model is after a day, a week or a quarter, because this number says how much care it needs.

Our job in Databricks learns new weights every time it runs. It takes less than 20 seconds on a machine of GitHub, and a step that always happens is a step that nobody forgets. Everybody can print this table again: `python repeat.py --years 2019 2020 2021 2022 --ages 0 1 2 3 4 5`, as in the [stage 3 guide](../stage-3-detection.md#8-run-it-yourself).

## When to choose differently

With many more years of data, or with more exact answers than "recalled or not", the trees could overtake it. The replay would show that.

**Looked at again in January 2027.** One warning covers neighbouring model years now ([decision 27](0027-one-warning-for-neighbouring-years.md)), and nothing of this table holds without a doubt any more. The trees are as good as the weighted model on 2019 to 2022 (13.1% against 13.5% right) and on 2024 and 2025 (16.9% against 16.7%). The jump score alone is close behind both. The weighted model stays, because it can explain itself, and because it takes about twice as many false complaints to fool it as to fool the jump score ([decision 28](0028-a-second-final-test.md)). An even simpler one, without a weight for each part, [waits for its test](0036-a-simpler-model-waits-for-its-test.md).

## Sources

- [Conducting and interpreting disproportionality analyses](https://www.frontiersin.org/journals/drug-safety-and-regulation/articles/10.3389/fdsfr.2023.1323057/full), on what these methods can and cannot say
- [Oracle Empirica: data mining FAQs](https://docs.oracle.com/en/industries/life-sciences/empirica/9.2.3/userguide/data-mining-faqs.html), on careful ratios (EBGM and EB05)
- [Rules of machine learning](https://developers.google.com/machine-learning/rules-of-ml), rule 8: know how fresh your model has to be
- [Temporal quality degradation in AI models](https://pmc.ncbi.nlm.nih.gov/articles/PMC9270447/), the study with 32 data sets
