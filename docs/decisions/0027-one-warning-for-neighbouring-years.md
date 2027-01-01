# Decision 27: one warning covers the neighbouring model years

**Decision:** a warning is about one part of one model. It is named after the most suspicious model year and covers the three years before and after it.

## The problem

We looked at our own list like the person who has to work with it. The Honda Odyssey was on it three times, and more than one warning in four was about a model and a part that had been on the list before in the same year, only with another model year. Nobody opens five cases for one engine.

## Options

1. One warning for each model year, as before.
2. One warning for the neighbouring years.
3. One warning for all years of a model.

## Why option 2

We replayed 2019 to 2022, always with 20 warnings a month. "Caught" are the recalls with at least five complaints before them.

| A warning covers | Right | Caught | The same model and part again |
| --- | --- | --- | --- |
| its own year | 14.6% | 14.0% | 29% |
| one year before and after | 13.5% | 15.1% | 15% |
| **three years before and after** | **13.5%** | **16.1%** | **6%** |
| five years before and after | 13.4% | 16.8% | 1% |
| all years | 13.4% | 17.2% | 0% |

- **The same 20 places catch more.** The gain of option 2 is 2.1 points, with a 95% range from 0.7 to 3.6. The share of right warnings did not change beyond luck (2.9 points worse to 0.7 better).
- **The agency works like this.** Its 406 investigations since 2015 cover 3.7 model years of a model on average, and three out of four cover more than one.
- **All years are too many.** With option 3, the warning about the Odyssey of 2026 also covered the one of 2008. They share a name and not an engine. The table does not show this mistake, because a recall of any covered year counts as a success. So we chose by what a person needs, and not by the last half point.

## What changes in the product

A case keeps its model year, and the page shows the others. When another year leads the list in the next month, the warning belongs to the case that exists. Before anyone has worked on the case, it takes over the new year and its numbers. Afterwards it stays as the person has seen it.

## What it costs

- **A wider net catches more, even without skill.** When the 20 places are drawn at random, the gain is 1.2 points. So about half of our gain is the size of the net. We still count it, because a case costs a person the same work.
- **The lead over the simple jump score gets smaller.** With one warning for each year, our model was right 4.6 points more often than the jump score. With neighbouring years it is 2.3. The jump score gains more from the wider net.
- "Right" now means that any covered year was recalled. Numbers from before January 2027 are a little stricter and cannot be compared directly.
- The agents still read the complaints of one model year, and count the others.

Everybody can print this table again: `python repeat.py --years 2019 2020 2021 2022 --reach 0 1 3 5 99`, as in the [stage 3 guide](../stage-3-detection.md#8-run-it-yourself). [This run](https://github.com/JosephkPaul/Showcase-Project/actions/runs/53121752089) on a machine of GitHub took 16 minutes.

## When to choose differently

When the data tells which model years share a part. Makers know that, and we do not.
