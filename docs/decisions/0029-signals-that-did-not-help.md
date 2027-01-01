# Decision 29: new signals stay out of the ranking, but a person sees two of them

**Decision:** the warning model keeps its 19 numbers. We tried seven other sources, and none of them found clearly more recalls. Two of them are shown next to a warning, because they help a person to judge it: how many vehicles were built, and whether the agency already investigates.

## What we tried

Each signal was added to the model of today and replayed on 2019 to 2022, with 20 warnings a month for single model years. Without any of them, 14.5% were right.

| New signal | Right | 95% range of the gain, in points |
| --- | --- | --- |
| Complaints and recalls since 2010 instead of 2015 | 14.6% | not measured |
| Service letters that the makers sent to dealers | 14.7% | -0.6 to +0.9 |
| Investigations that the agency opened | 13.8% | -2.9 to +1.2 |
| Words of alarm in the texts, such as "lost power on the highway" | 15.0% | -0.4 to +1.5 |
| How alike the texts about one part are | 14.7% | -0.5 to +1.0 |
| All signals from the texts together | 15.2% | -0.3 to +1.7 |
| Damage claims that the makers report | 14.5% | -0.5 to +0.6 |
| Complaints for each vehicle built | 15.2% | -0.2 to +1.7 |
| Vehicles built and words of alarm together | 15.4% | -0.1 to +2.0 |

We also let a model learn only what the agency itself opened or pushed for, instead of all recalls. It was right less often about recalls (11.0%, a loss of 0.5 to 7.1 points). About the agency's own cases it was not clearly better (10.1% instead of 7.8%, from 0.5 points worse to 5.1 better).

## Why we left them out

- **No range is above zero.** The best combination may be one point better. To be sure of one point, we would need about ten times as many warnings as four years have.
- **We tried many.** Who tries nine signals finds a lucky one sooner or later. The more we try, the more a single result has to prove.
- **Each one costs something every month:** another source that can fail or change, and another number that somebody has to explain.

## Why a person sees two of them

The model asks "what looks like past recalls?". A person asks "is this worth my time?". Two facts answer that in seconds.

- **Vehicles built.** The Honda Odyssey of 2026 has 5.8 complaints about its engine for every 10,000 vehicles built, and 0.55 would be usual for its age. 48 complaints alone say little.
- **An open investigation.** The agency already looks at 6 of the first 20 warnings of November 2026. For a maker or a fleet, that is good to know. For the agency, it means that the list points to the right places, and that these six are old news.

## We had said that this number does not exist

Until January 2027, the code said that nobody publishes how many vehicles of each model were built. That was wrong. The makers report it every quarter under the early warning rule, and NHTSA has an open interface for it. We found it when we searched again with other words. It comes half a year late and uses the names of the factories: a driver writes GRAND CHEROKEE L where the maker writes GRAND CHEROKEE L 4X4. The longest beginning of the name that drivers use decides. 19 of the first 20 warnings get a number that way.

Two traps were hidden in it, and we only found them because one number on the finished list looked odd. The newest report of a maker can leave versions out, so we compare the last four. And most drivers of a hybrid do not write HYBRID, so the short name counts all of them. For a few models this makes the rate look a little too low. That is the safer mistake, because a rate that is too high accuses somebody.

## What it costs

- For a car that is still being built, the number is too small and the rate too high. The same is true for the rate that we call usual, so the comparison is still fair.
- Many German cars have no number, because their makers report 3 SERIES or C CLASS where drivers write 328I or C300.

## When to choose differently

When there are more years to judge by, or when a new signal helps by several points. Then the same replay shows it.

## Sources

- [Early warning reporting](https://www.nhtsa.gov/vehicle-manufacturers/early-warning-reporting): who has to report what, and the search page
- [What these reports can and cannot say](https://www.nhtsa.gov/early-warning-reporting/ewr-frequently-asked-questions)
- [All files of the defect office](https://www.nhtsa.gov/node/102181), with complaints, recalls, investigations and service letters
