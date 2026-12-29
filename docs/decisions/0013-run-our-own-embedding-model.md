# Decision 13: run our own small embedding model

**Decision:** the job itself turns the recall texts into numbers, with the open model `snowflake-arctic-embed-s`. The search index stores these numbers and does not call a model.

An embedding model turns a text into a list of numbers. Texts with a similar meaning get similar numbers, so "the wheel felt loose" lands near "the wheel nuts may not be tight".

## Options

1. Let Databricks do it. The index calls a hosted model for every new text and every question.
2. Run a small open model inside our own job.
3. Pay for a hosted model of another company.

## Why option 2

Option 1 is less code, and it was our first plan. In the free workspace the hosted models are slowed down to about one text per second. Our first index would have needed four hours for 13,865 recalls, so we stopped it. Option 3 needs a credit card, which this project does not use.

A small model runs on a normal processor. It also makes the search independent of one supplier: the same model can run in the case service, on a laptop or in another cloud.

## Which model

Six open models read the same 300 real questions from [decision 12](0012-real-questions-with-known-answers.md) and a sample of 2,000 recalls. The two measures belong to the two questions of an investigator, which [decision 14](0014-filter-rewrite-then-search-both-ways.md) explains. Every question was compared with every text, without a search index, so only the model made the difference.

| Model | This vehicle: right recall first | Other vehicles: same part | Texts per second |
| --- | --- | --- | --- |
| Blind guess | 52% | 8% | |
| potion-retrieval-32M | 77% | 40% | 7,135 |
| bge-small-en-v1.5 | 82% | 40% | 14 |
| granite-embedding-small-english-r2 | 82% | 43% | 8 |
| **snowflake-arctic-embed-s** | **82%** | **45%** | **15** |
| snowflake-arctic-embed-m | 81% | 45% | 4 |
| bge-base-en-v1.5 | 83% | 45% | 4 |

- **`arctic-embed-s` is as good as the larger models and more than three times as fast.** On other vehicles it is certainly better than `bge-small`, by 2 to 8 points (95% range). With one vehicle, all models except `potion` are too close to call.
- **`potion` is the surprise.** It only averages the meaning of single words, which makes it 500 times faster, and it recognises failures as well as `bge-small`. It would be our choice for millions of texts. With 13,865 recalls, speed is not the problem, so we take the better model.

These numbers are only for comparing models. With 2,000 recalls, a vehicle typically has three and not six, so the right one is easier to find. The numbers for all recalls are in decision 14.

## What it costs

- We store and update the model ourselves. The job keeps a copy in a Unity Catalog volume, so it does not depend on a download.
- The first load is slow, about 12 minutes for all recalls. We tried to spread the work with Spark. In the free workspace that saved only two minutes, so it was not worth the extra code. The job runs on one machine and saves after every 1,000 texts. Later runs only read new and changed recalls.
- Every question must be turned into numbers by the same model. Numbers from two models cannot be compared. Each row therefore records which model made its numbers, and a new model makes the job redo all of them.
- The model reads English only, and at most 512 tokens, which is about 380 words. Recall texts fit. The end of a very long complaint is cut off.

## When to choose differently

With a paid workspace, the hosted model is less work and the first thing to try. With texts in several languages, a multilingual model is needed.

## Sources

- [Arctic-embed, the models and their open licence](https://www.snowflake.com/en/blog/introducing-snowflake-arctic-embed-snowflakes-state-of-the-art-text-embedding-family-of-models/)
- [Granite embedding models](https://arxiv.org/abs/2508.21085), with a comparison of small models on public test sets
- [AI Search indexes with your own embeddings](https://docs.databricks.com/aws/en/ai-search/ai-search)
