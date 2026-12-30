# Stage 3: early warnings

This guide explains how Recall Radar decides which vehicle parts deserve a closer look, and how we know whether it works. It ends with interview questions and model answers.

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
```

Two models work here. The **text model** reads a complaint and names the part. The **warning model** looks at the counts and ranks the parts by how likely a recall is within 12 months.

| Job in Databricks | What it does | Results |
| --- | --- | --- |
| `recall-radar-part-reader` | Trains, measures, approves and serves the text model | `ml.part_reader`, `gold.suggested_parts` |
| `recall-radar-detection` | Replays past years, then trains the warning model and lists the warnings | `ml.recall_risk`, `gold.replay_results`, `gold.warnings` |

## 2. How we judge it

We go back to a past month, forget everything that came later, and name the 20 most suspicious parts. Then we look at what really happened in the next 12 months. This is repeated for every month of a year. A part is named only once.

- **Right** (precision): the share of warnings that were followed by a recall of that part within 12 months.
- **Caught** (recall): of the recalls that had at least five complaints before them, the share that we had warned about.
- **Lead time:** the months between a right warning and the recall.

The word "recall" has two meanings here, one from cars and one from statistics. In an interview, say "caught" for the second one.

The models were chosen on 2019 to 2022. The years 2024 and 2025 were used once, at the end. See [decision 7](decisions/0007-judge-by-replaying-the-past.md).

## 3. The result

The final test covers 2024 and 2025, with 20 warnings a month, 480 in total. "Right" means that the part was recalled within 12 months.

| Way of ranking | Right in 2019 to 2022 (used to choose) | Right in 2024 and 2025 (final test) | Caught in the final test |
| --- | --- | --- | --- |
| Random pick | 3.2% | 2.9% | 2% |
| Most complaints | 5.4% | 10.0% | 8% |
| More than similar vehicles | 7.4% | 10.2% | 8% |
| Decision trees | 11.2% | 13.3% | 10% |
| Fastest growth | 9.0% | 14.0% | 14% |
| Jump against its own past | 9.8% | 16.0% | 15% |
| **Recall Radar model** | **14.6%** | **17.5%** | **13%** |

What we can say:

- **It beats counting.** The lead in the final test is 7.5 points. The 95% range is 3.5 to 11.4 points, so luck does not explain it.
- **It is six times better than a random pick.** About one warning in six was followed by a recall. The typical right warning came 7 months ahead in 2024 and 2 months ahead in 2025.
- **It does not clearly beat the simple jump score.** The range there is from 2.1 points worse to 4.8 points better. In 2025 alone, the jump was right more often, 20.0% against 16.2%.
- **It misses most recalls.** With 20 warnings a month it caught 13% of the 372 recalls that drivers could have noticed.

We kept the model, because the choice was made before the test. Picking the winner after seeing the test would turn the test into part of the choice, and there would be no fair number left. If the jump score stays this close in the next two years, the simpler score should replace the model.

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

**Simple beat complex, twice.** Logistic regression beat decision trees, and counting words beat the neural networks that we could afford to train. More data closes the gap: the small network was 15 points behind with 5,000 examples and only 2 with 50,000.

**The model promises too much at the top.** Where it said "14% chance" on 2019 to 2022, 13% were recalled, which is honest. Where it said 38%, only 19% were, and where it said 62%, only 27%. So the dashboard shows the place on the list and no percentage. Checking whether stated chances hold is called calibration.

**Most warnings are about new cars.** The age of the vehicle is one of the strongest numbers in the model. With all other numbers equal, a newer car is more likely to be recalled. So the list says little about older cars, even though people complain about them too.

**Filling in missing parts hardly helped the warnings.** With it, 14.6% were right on 2019 to 2022, without it 14.4%. That difference is within luck. We kept it, because it does no harm and an investigator can use the suggestion.

**The two test years look very different.** The model was right 18.8% of the time in 2024 and 16.2% in 2025, while the jump score went from 12.1% to 20.0%. One good year proves little. This is why the ranges matter more than the averages.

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

## 7. Where to look

| Question | File |
| --- | --- |
| How is the past replayed? | `data/detection/detection/replay.py` |
| How is "unusual" measured? | `data/detection/detection/scores.py` |
| Which numbers does the warning model see? | `data/detection/detection/model.py` |
| How is the list of warnings made? | `data/detection/detection/today.py` |
| How are the ways of ranking compared? | `data/detection/detection/compare.py` |
| How are training and test separated for texts? | `data/part_reader/part_reader/examples.py` |
| When is a new text model approved? | `data/part_reader/main.py` |
| What does the neural network look like? | `data/part_reader/part_reader/cnn.py` |

## 8. Run it yourself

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

## 9. Interview questions and model answers

**What does your detection model do?**
Each month it ranks combinations of vehicle and part, such as the brakes of one model and year, by the chance of a recall in the next 12 months. It uses the number of complaints, how suddenly they grew, crashes and fires, and recalls of related vehicles. A person gets the top 20 with the reasons. The model says "worth a look", never "defective".

**How do you know it works?**
I replay the past. For each month, the model sees only what was public then and names 20 vehicle parts. Real recalls in the following year are the answer key. I chose the model on 2019 to 2022 and tested it once on 2024 and 2025. There, 17.5% of its warnings were followed by a recall, against 10% for simply counting complaints and 3% for a random pick.

**That is still wrong most of the time. Why is it useful?**
Because the alternative is worse. Only about 3% of the candidates are recalled within a year, and picking the most complained about parts was right 10% of the time. A warning costs an investigator some reading time, and a missed defect can cost lives. A wrong warning is also not always wrong. Some are real problems that nobody has recalled yet.

**Why logistic regression and not a stronger model?**
I tried boosted trees with several settings on the same replay, and the simple model won. There are only a few hundred recalls to learn from, so a flexible model learns accidents. The simple one also gives every number one weight, so I can tell the investigator why a part is on the list.

**Can I read the score of your model as a probability?**
No, and I checked. Below 30% the numbers hold, above that they are about twice as high as what really happened. The order is useful, the percentage is not, so people see only the place. With more recalls to learn from, I would correct the scores with a second small model, trained on later months.

**What did you do about missing sales numbers? A popular car always has more complaints.**
Drug safety agencies have the same problem, because nobody counts who takes a drug. They compare reports with each other: is the share of steering complaints on this car higher than on others of its age? I used that, plus the car's own past. The jump against its own past turned out to be the more useful of the two.

**Is your model better than a simple rule?**
Better than counting, clearly. Better than the best simple rule, I cannot prove it. A score for sudden jumps was right 16% of the time in the final test, and the range of the difference includes zero. I decided on the model before the test, so I kept it and wrote the doubt down. If the simple score keeps up, I would switch to it, because it is easier to run and explain.

**Give me an example of data leakage you avoided.**
The answer to "was it recalled within a year" takes a year to become known. If I had trained up to December 2023 and tested from January 2024, the training answers would have contained recalls from 2024. So I leave a gap of one year. I also remove repeated texts, so the text model is never tested on a complaint it has already read.

**Did you use deep learning?**
Yes, and I measured whether it was worth it. I trained a small convolutional network from zero and fine-tuned a small BERT model. With 5,000 examples each, BERT named the right part 75% of the time, the network 64% and a simple word model 79%. With 50,000 examples the network came within 2 points, 83% against 85%, but needed 7.5 minutes instead of 12 seconds. The word model learned from all 400,000 examples in two minutes, so that is what runs. I would look at it again with a graphics card.

**How do you release a new version of a model?**
The training job tests the new version and the approved one on the same recent complaints. The label moves only if the new one is as good. If it is worse, the job fails and nothing changes for the users. To go back, I move the label to the older version.

**When would you retrain?**
When the numbers fall, not by the calendar alone. The weekly data load brings new complaints, and the share of texts the model is sure about is easy to watch without any labels. If it drops, drivers are writing about something new. We do not watch this share automatically yet, so today a person would have to look.

**What is the weakest point of this work?**
The answer key. A recall of the same part is not proof that it was the same defect, and a missing recall is not proof that all is well. To improve it, I would read a sample of warnings by hand and compare the text of the complaints with the text of the recall. The agents in stage 5 do the first part of that work.
