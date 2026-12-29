# Decision 9: a word model reads the complaints

**Decision:** word counts and one weight per word (TF-IDF with logistic regression) name the part from what the driver wrote.

## The problem

About one complaint in ten that names a single part is filed under "unknown or other". It says "the brake pedal went to the floor", but no table connects it to the brakes. The warnings miss it.

## Options

All of them learned from complaints before 2024 and were judged on 20,000 complaints from 2024. There are 24 parts to choose from.

| Way of reading | Learned from | Right part | Among first three | Training time |
| --- | --- | --- | --- | --- |
| Always the most common part | | 5% | | none |
| Small text network (CNN), from zero | 5,000 | 64% | 79% | 1 minute |
| Small language model (BERT), fine-tuned | 5,000 | 75% | 89% | 7 minutes |
| Word model | 5,000 | 79% | 92% | a few seconds |
| Small text network (CNN), from zero | 50,000 | 83% | 95% | 7.5 minutes |
| Word model | 50,000 | 85% | 96% | 12 seconds |
| **Word model** | **373,774** | **87%** | **97%** | **2 minutes** |

## Why the word model

- **It wins at every size we could try.** The words themselves say most of it: "pedal", "airbag light", "stalled".
- **It is hundreds of times faster.** The free workspace has no graphics card for training and a daily limit. The language model read about 22 complaints a second. Two rounds over all examples would take more than nine hours. The word model learns from all of them in under two minutes.
- **It is easy to run anywhere.** It needs no graphics card and answers in milliseconds.

The network learns fast. With 5,000 examples it was 15 points behind, with 50,000 only 2. So this does not show that neural networks are worse at this task. It shows that they are not worth their cost here. A larger language model, trained on all examples with a graphics card, would probably win by a few points.

## When the model is allowed to speak

It only fills in a part when it is at least 80% sure. When it was that sure on complaints from 2025 and 2026 with a known part, it was right 97% of the time. Complaints without a part are harder. It named one for 12,105 of 55,047, and the rest stay "unknown". The original entry of the driver is never changed. The suggestion lives in its own table.

## A safety detail

The first version of the language model came in an older file format that can run hidden code when it is opened. The library refused to load it. We load a version in the safetensors format, which holds only numbers, instead of switching the check off.

## When to choose differently

If a graphics card were free, or if the task needed the meaning of whole sentences and not only the topic. Stage 4 uses a language model for exactly that, to find similar complaints.

## Sources

- [The record is part of the task](https://arxiv.org/pdf/2609.16267), which compares simple and deep text models on NHTSA recall texts and finds that the text you give a model matters more than the model
- [Databricks Free Edition limits](https://docs.databricks.com/aws/en/getting-started/free-edition-limitations)
