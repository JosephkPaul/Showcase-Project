# Decision 11: search by meaning only where the question needs it

**Decision:** only the texts of past recalls go into the search index. Complaints about one vehicle are read with plain SQL.

## Options

1. Put everything into the index: 1.1 million complaints and 13,865 vehicle recalls.
2. Put only the recalls into the index.
3. No index. Hand the texts to a language model and let it look.

## Why option 2

The investigation asks two kinds of questions.

- **"Which recalls describe the same failure?"** needs meaning. A driver writes "the wheel felt loose". The recall says "the toe link adjuster may not have been tightened". They share almost no words. This is the work of a search index.
- **"What did drivers of this car say about its brakes?"** is exact. Vehicle, part and date are columns, so SQL finds every row and misses none. A search index would return the ten most similar and silently leave out the rest.

An index over all complaints would also cost far more. Every text needs an embedding, which is about 80 times the work, and the free workspace has a daily limit.

Option 3 does not fit. The recall texts together have more than a million words. Few language models can read that much at once, and we would pay for all of it with every question.

## One text for each recall

Long documents are usually cut into pieces before they are indexed. We do not cut. The description of the defect and its consequence have about 460 characters on average, and they describe one thing. Cutting would separate the cause from its effect.

Nearly every description begins with a list of the recalled vehicles. We tested the texts with and without it and kept it, see [decision 14](0014-filter-rewrite-then-search-both-ways.md).

The remedy is left out of the searched text. It mostly says that dealers will repair the part free of charge, which is the same in every recall and would make them look alike.

## What it costs

- "Find complaints like this one, on any car" is not possible yet. If the agents need it, the complaints of the vehicles on the warning list can be added, which is a small part of all.
- The text for the index lives in its own table, `gold.recall_documents`. That is one more table to keep up to date.

## When to choose differently

If the complaints had no vehicle or part, SQL would have nothing to filter by, and an index over all of them would be worth its price.

## Sources

- [Databricks AI Search](https://docs.databricks.com/aws/en/ai-search/ai-search)
- [Free Edition limits](https://docs.databricks.com/aws/en/getting-started/free-edition-limitations): one search endpoint with one search unit
