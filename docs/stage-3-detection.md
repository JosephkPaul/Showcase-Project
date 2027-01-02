# Stage 3: early warnings

This guide explains how Recall Radar decides which vehicle parts deserve a closer look, and how we know whether it works.

## 1. The path of a warning

```
silver.complaints
   |  text model: name the part when the driver did not
   v
gold.suggested_parts
   |  count by month, together with gold.monthly_complaints
   v
history            one row per vehicle and part, one column per month
   |  19 numbers: level, jump, crashes, recalls of related vehicles...
   |  warning model: one weight per number
   v
gold.warnings      the parts where a recall looks most likely
   |  for the reader: how many vehicles were built, and does the agency investigate already?
   v
gold.published_warnings      the first 20 of each month, never changed again
   |  later recalls
   v
gold.scorecard     how many of them came true
```

Two models work here. The **text model** reads a complaint and names the part. The **warning model** looks at the counts and ranks the parts by how likely a recall is within 12 months.

| Job in Databricks | What it does | Results |
| --- | --- | --- |
| `recall-radar-part-reader` | Trains, measures, approves and serves the text model | `ml.part_reader`, `gold.suggested_parts` |
| `recall-radar-detection` | Replays past years, then trains the warning model and lists the warnings | `ml.recall_risk`, `gold.replay_results`, `gold.warnings`, `gold.scorecard` |

## 2. How we judge it

We go back to a past month, forget everything that came later, and name the 20 most suspicious parts. Then we look at what really happened in the next 12 months. This is repeated for every month of a year.

One warning covers a part of a model for seven model years: its own, and three before and after it ([decision 27](decisions/0027-one-warning-for-neighbouring-years.md)). A part is named only once.

- **Right** (precision): the share of warnings that were followed by a recall of that part within 12 months, for at least one of these model years.
- **Caught** (recall): of the recalls that had at least five complaints before them, the share that we had warned about.
- **Lead time:** the months between a right warning and the recall.

The word "recall" has two meanings here, one from cars and one from statistics. We say "caught" for the second one.

The models were chosen on 2019 to 2022. There were two final tests, each run once: 2024 and 2025 in December 2026, and 2015 to 2018 in January 2027. See [decision 7](decisions/0007-judge-by-replaying-the-past.md) and [decision 28](decisions/0028-a-second-final-test.md).

## 3. The result

| Way of ranking | Right in 2019 to 2022 (used to choose) | Right in 2024 and 2025 (first final test) | Right in 2015 to 2018 (second final test) | Caught in the second final test |
| --- | --- | --- | --- | --- |
| Random pick | 3.8% | 5.4% | 3.4% | 4% |
| More than similar vehicles | 8.0% | 9.0% | 5.8% | 7% |
| Most complaints | 8.2% | 11.5% | 7.9% | 9% |
| Fastest growth | 10.1% | 12.5% | 10.9% | 13% |
| Decision trees | 13.1% | 16.9% | 11.0% | 10% |
| Jump against its own past | 11.2% | 14.8% | 11.5% | 15% |
| **Recall Radar model** | **13.5%** | **16.7%** | **12.5%** | **15%** |

There are 20 warnings a month, so each way had 480 warnings in the first test and 960 in the second.

What we can say:

- **It beats counting.** In the second test, the lead is 4.6 points, and the 95% range is 2.0 to 7.3. In the first test it was 1.5 to 9.2. Luck does not explain it.
- **It is almost four times as good as a random pick.** One warning in eight was followed by a recall. The typical right warning came 3 or 4 months ahead.
- **It does not clearly beat the simple jump score.** That was already open after the first test. The second one was planned to answer it, with twice as many warnings, and the answer is no: 1.0 point better, with a range from 1.3 points worse to 3.4 better. [Both tests together](https://github.com/JosephkPaul/Showcase-Project/actions/runs/53154280293) do not settle it either (0.7 points worse to 3.4 better). To prove a lead this small, we would need about 15 years of warnings.
- **It misses most recalls.** With 20 warnings a month it caught 15% of the 531 recalls that drivers could have noticed. The jump score caught the same share.

**Why do we keep the model, if one line of code is about as good?** Because the plan said that nothing changes after the test, and because the jump score is easy to fool. Ten false complaints put a healthy car on its list in 82% of our tries, and on the list of the model in 22%. With twenty, the model is fooled in more than half of the tries too. [Decision 28](decisions/0028-a-second-final-test.md) has the whole table.

**Everybody can repeat these numbers.** `data/repeat.py` loads the public files and prints this table in about six minutes, without an account. Databricks gives slightly different numbers, because it also uses the parts that the text model suggested, and only complaints since 2015.

So the dashboard in Databricks says 18% for 2024 and 2025, where the table above says 16.7%. This was the dashboard on January 1, 2027. Where it says `null`, the agency has no open investigation, or we found no number of built vehicles:

![The dashboard in Databricks. Two numbers on top: 18% of the warnings were right, and the text model gave 12,105 complaints a part. Then a bar for each way of ranking. Then the highest places now, beginning with the 2026 Tesla Model Y and its back over prevention.](images/stage-3-dashboard.png)

**The next test has already begun, and everybody can watch it.** The list of November 2026 was published on January 1, 2027, and it does not change any more. Nobody can know today which of its 20 warnings are right. [Our website](https://josephkpaul.github.io/Showcase-Project/) counts the recalls that come until the end of November 2027. We expect two or three ([decision 34](decisions/0034-a-test-that-everybody-can-watch.md)).

### Where it is wrong

One number for all cars can hide a lot. So we also looked at each of the 2,640 warnings that the model would have given from 2015 to 2025, and at each of the 1,173 recalls that it missed. All these years are used up, so this describes the model and tests nothing.

**For years, it saw air bags everywhere.** From 2015 to 2017, 71% of its warnings were about air bags. In these years, one recall after the other came for the air bags of one supplier, Takata, about 67 million in the end. So the model learned that air bags mean a recall. It calmed down slowly: in 2025, it was 13%. Warnings about air bags were right in 11.5% of all cases, and the others in 16%. We tried three ideas against this. The simplest one helped most, and it now [waits for its test](decisions/0036-a-simpler-model-waits-for-its-test.md).

**It is not equally good for every maker.**

| Maker | Warnings | Right | 95% range against all others, in points |
| --- | --- | --- | --- |
| Tesla | 130 | 28% | +4.5 to +26.8 |
| Ram | 78 | 27% | +7.6 to +25.0 |
| All makers together | 2,640 | 14% | |
| Nissan | 129 | 6% | -12.7 to -1.7 |

For the other large makers, the difference can be luck. We compared 21 of them, so one or two can stand out by luck alone. We do not know what is special about Nissan. The air bags are not the whole answer: 5 of its 72 warnings about them were right, and 3 of its 57 others.

**Why it misses a recall:**

| What was in the way | Share of the missed recalls |
| --- | --- |
| Other cars looked worse, and there are only 20 places a month | 37% |
| We had warned about the same car, but about another part | 34% |
| Hardly anybody had complained in the year before | 21% |
| We had warned in the year before. Each year begins with an empty list, so the replay does not count it | 8% |

The second line is a hint for the reader of a warning: look at the whole car, not only at the part that we name.

`python repeat.py` with `--errors` prints all of this, and with `--make NISSAN` every single warning about this maker.

## 4. Reading what the driver wrote

About one complaint in ten that names a single part is filed under "unknown or other". The text model learned from 413,984 complaints received before 2025 and was tested on 88,550 newer ones that it had never seen:

| | Result |
| --- | --- |
| Named the right one of 24 parts | 86% |
| Right part among its first three guesses | 97% |
| Sure enough to fill in the part (80% or more) | 59% of complaints |
| Right when it was that sure | 97% |

Then it read 55,047 complaints that had no part. It was sure enough to name one for 12,105 of them, about 22%. That is much less than the 59% above, because these complaints are harder. Many are about something that is not on the list of parts. For the same reason, the 97% is measured on complaints with a known part and may be lower here.

It is a word model, not a neural network. We tried both, and [decision 9](decisions/0009-word-model-reads-complaints.md) shows the numbers.

## 5. What surprised us

**A sudden change says more than a high number.** Many cars have a known weak part for years, and nobody recalls it. The method of the drug safety agencies, which compares a car with similar cars, was only slightly better than counting. The jump against the car's own past was much better.

**Complex was never better.** Decision trees did not beat logistic regression, and a formula with one line nearly did as well as both. Counting words beat the neural networks that we could afford to train. More data closes that gap: the small network was 15 points behind with 5,000 examples and only 2 with 50,000.

**More signals did not help.** We tried investigations, service letters, damage claims, alarming words and the number of vehicles built. [Decision 29](decisions/0029-signals-that-did-not-help.md) shows what each of them did. Nothing was clearly better, so the model stays as it is.

**We had been wrong about a fact.** Our code said that nobody publishes how many vehicles of each model were built. NHTSA does. It took another search with other words to find it. The number did not make the ranking better, but it tells a reader at once whether 48 complaints are many.

**The model promises too much at the top.** Where it said "14% chance" on 2019 to 2022, 13% were recalled, which is honest. Where it said 38%, only 19% were, and where it said 62%, only 27%. So the dashboard shows the place on the list and no percentage. Checking whether stated chances hold is called calibration.

**Most warnings are about new cars.** The age of the vehicle is one of the strongest numbers in the model. With all other numbers equal, a newer car is more likely to be recalled. So the list says little about older cars, even though people complain about them too.

**Filling in missing parts hardly helped the warnings.** With it, 14.6% were right on 2019 to 2022, without it 14.4%. That difference is within luck. We kept it, because it does no harm and an investigator can use the suggestion.

**No two years look alike.** The model was right 7.5% of the time in 2016 and 18.8% in 2025. It was ahead of the jump score in eight of ten years, and behind it in two. One good year proves little. This is why the ranges matter more than the averages.

## 6. Four ideas to know well

### Leakage: when the answer sneaks into the question

A model can look brilliant because it saw something it should not know yet. Three examples from this project:

- The answer for January 2023 ("was it recalled within a year?") is only complete in January 2024. So a model that is tested from January 2024 on may not learn from any month after December 2022.
- Some drivers send the same text several times. If one copy is in training and one in the test, the model gets points for remembering.
- An average over all years contains the future. Every average here ends in the month that is being judged.

A test in `data/detection/tests` rebuilds the world as it looked in one month and checks that every number is identical.

### Precision against recall

With more warnings, we catch more recalls and waste more time on false ones. There is no best point without knowing the cost of each mistake. We fixed the number of warnings at 20 a month, because the reader's time is the real limit, and then compared who uses these 20 places best.

### Careful ratios

Three complaints where one is normal, and 300 where 100 are normal, are both "three times as many". Only the second is convincing. The careful ratio uses the low end of what is plausible. Statisticians call it shrinkage, or empirical Bayes. Drug safety agencies use it for side effects.

### A model is not finished when it is trained

MLflow keeps every run with its data size, settings and results. Unity Catalog keeps every version of the model. The label `approved` marks the one in use, and it only moves when a new version does as well on the same test. See [decision 10](decisions/0010-approve-models-by-measurement.md).

A model also gets old. Ours stays as good as new for two years without training, and after four years it is clearly worse. [Decision 8](decisions/0008-simple-model-for-warnings.md#how-old-may-the-weights-be) shows how we measured that.

## 7. Where to look

| Question | File |
| --- | --- |
| How is the past replayed? | `data/detection/detection/replay.py` |
| How is "unusual" measured? | `data/detection/detection/scores.py` |
| Which numbers does the warning model see? | `data/detection/detection/model.py` |
| How is the list of warnings made? | `data/detection/detection/today.py` |
| How are the ways of ranking compared? | `data/detection/detection/compare.py` |
| Where is the model wrong, and why? | `data/detection/detection/errors.py` |
| What does the reader learn besides the place on the list? | `data/detection/detection/context.py` |
| Did the published lists come true? | `data/detection/detection/published.py` |
| How easy is it to fool? | `data/detection/detection/flood.py` |
| How are training and test separated for texts? | `data/part_reader/part_reader/examples.py` |
| When is a new text model approved? | `data/part_reader/main.py` |
| What does the neural network look like? | `data/part_reader/part_reader/cnn.py` |

## 8. Run it yourself

### Without any account

You need Java 17 or newer, and about 2 GB of free space:

```
cd data
uv run --project detection --with pyspark --with pyarrow --with httpx --with fsspec python repeat.py --years 2015 2016 2017 2018
```

It downloads the files of the agency, cleans them with the code of stage 2, and replays the years. In a fork on GitHub, the workflow **Replay** does the same with one click.

To count how many published warnings have come true so far, as GitHub does every month for the website, you need no Java, and a minute is enough:

```
cd data
uv run --project detection --with httpx python scorecard.py
```

### In Databricks

Open the **Web Terminal** as in [stage 2](stage-2-data.md), then:

```
cd data
databricks bundle deploy
databricks bundle run part_reader
databricks bundle run detection
```

Run them in this order, because the warnings use the suggested parts. Then look at:

- **Dashboards**, **Recall Radar**, page **Early warning**
- **Experiments**, `recall-radar-detection`, to compare every way of ranking
- **Catalog**, `workspace`, `ml`, for the versions of each model
- **Serving**, `recall-radar-part-reader`, to send it a sentence of your own
