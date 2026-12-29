# Decision 9: a word model reads the complaints

**Decision:** word counts and one weight per word (TF-IDF with logistic regression) name the part from what the driver wrote.

## The problem

About one complaint in ten is filed under "unknown or other". It says "the brake pedal went to the floor", but no table connects it to the brakes. The warnings miss it.

## Options

All of them learned from complaints before 2024 and were judged on 20,000 complaints from 2024. There are 24 parts to choose from.

RESULTS_TABLE

## Why the word model

- **It wins on the data we have.** With hundreds of thousands of examples, the words themselves say most of it: "pedal", "airbag light", "stalled".
- **It is hundreds of times faster.** The free workspace has no graphics card for training and a daily limit. The language model read about 22 complaints a second. Two rounds over all examples would take more than nine hours. The word model learns from all of them in under two minutes.
- **It is easy to run anywhere.** It needs no graphics card and answers in milliseconds.

This does not show that language models are worse at this task. It shows that they are not worth their cost here. A larger one, trained on all examples with a graphics card, would probably win by a few points.

## When the model is allowed to speak

It only fills in a part when it is at least 80% sure. That covers 59% of complaints, and there it was right 97% of the time on the years 2025 and 2026. All other complaints stay "unknown". The original entry of the driver is never changed. The suggestion lives in its own table.

## A safety detail

The first version of the language model came in an older file format that can run hidden code when it is opened. The library refused to load it. We load a version in the safetensors format, which holds only numbers, instead of switching the check off.

## When to choose differently

If a graphics card were free, or if the task needed the meaning of whole sentences and not only the topic. Stage 4 uses a language model for exactly that, to find similar complaints.

## Sources

- [The record is part of the task](https://arxiv.org/pdf/2609.16267), which compares simple and deep text models on NHTSA recall texts and finds that the text you give a model matters more than the model
- [Databricks Free Edition limits](https://docs.databricks.com/aws/en/getting-started/free-edition-limitations)
