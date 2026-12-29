# Decision 10: a new model must be as good as the old one

**Decision:** MLflow records every training run. A new model replaces the approved one only if it does as well on the same test.

## How it works

1. The training job measures the new model on complaints from 2025 on, which it never learns from.
2. It measures the approved model on exactly the same complaints.
3. It saves the new model in Unity Catalog as a new version, with its numbers.
4. If the new version is at most half a point worse, it gets the label `approved`. If not, the job fails and the old version keeps the label.
5. The web address (serving endpoint) always runs the version with the label.

## Options

1. Save the model as a file and overwrite it each time.
2. Save versions, and let a person move the label.
3. Save versions, and let a measurement move the label.

## Why option 3

- **A new model can be worse without any error.** New complaints can contain a wave about one topic, or a column can change its meaning. A file that is overwritten hides this.
- **The old number is not enough.** Comparing today's score with a score from last month compares two different tests. So both models take the same test, at the same time.
- **Going back is one step.** Every version stays, and moving the label back is enough.

A person would add judgment to the check. For a model that only suggests a part name, the measurement is enough. The people come in later, where a warning becomes a case.

## Why both a web address and a table

The suggestions for all old complaints are calculated in one go and written to a table. That is cheaper and faster than asking a web address a hundred thousand times. The address is for single new complaints, while somebody waits. It sleeps when nobody asks, so the first answer after a pause is slow.

The model for the warnings has no web address. It gives one new list each month, and a table is all it takes.

## What it costs

- Two models are measured in every run.
- The test years are looked at again with each new version. After many versions, the test would slowly become part of the choice. Then it needs a newer period.

## Sources

- [Manage model lifecycle in Unity Catalog](https://docs.databricks.com/aws/en/machine-learning/manage-model-lifecycle/index)
- [Create custom model serving endpoints](https://docs.databricks.com/machine-learning/model-serving/create-manage-serving-endpoints)
