# Decision 28: a second final test, planned before it runs

**Decision:** we test the finished ranking once more, on four years that nobody has looked at: 2015 to 2018.

## Why another test

The first final test (2024 and 2025) left a question open: is our model better than a simple score that only looks for a jump in the number of complaints? It was right 1.5 points more often, and the range went from 2.1 points worse to 4.8 points better. With 480 warnings, no test can see such a small difference.

Since then, warnings cover neighbouring model years ([decision 27](0027-one-warning-for-neighbouring-years.md)), and nobody has tested that on fresh data either.

## The plan

Written and committed on January 1, 2027, before the first run on these years.

- **Years:** 2015 to 2018. Every choice was made on 2019 to 2022, and 2023 to 2025 are used up.
- **Data:** complaints from 2010 on and recalls of all years. For each year, every way learns only from what was known before it.
- **Warnings:** 20 a month, 960 for each way of ranking. That is twice as many as in the first test.
- **First question:** is the model right more often than the jump score? We say yes only if the whole 95% range is above zero.
- **Second question:** does it catch more of the recalls that drivers could have noticed? The same rule holds.
- **After the test, nothing changes.** If the simple score wins, we write that down, and the model stays until the next choice is made on other years.

Anybody can run it: `data/repeat.py` loads the public files and prints the table, without Databricks and without an account.

## The result

Not run yet.
