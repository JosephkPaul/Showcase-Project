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

Run once, on January 1, 2027, [on a machine of GitHub](https://github.com/JosephkPaul/Showcase-Project/actions/runs/53120966203). Each way had 960 warnings, and drivers could have noticed 531 recalls.

| Way of ranking | Right | Caught |
| --- | --- | --- |
| Random pick | 3.4% | 4% |
| More than similar vehicles | 5.8% | 7% |
| Most complaints | 7.9% | 9% |
| Fastest growth | 10.9% | 13% |
| Decision trees | 11.0% | 10% |
| Jump against its own past | 11.5% | 15% |
| **Recall Radar model** | **12.5%** | **15%** |

**First question: no.** The model was right 1.0 point more often than the jump score. The range goes from 1.3 points worse to 3.4 points better.

**Second question: no.** Both caught the same share, 15%. The range goes from 3.5 points worse to 3.4 points better.

**What is sure:** the model is better than listing the parts with the most complaints, by 2.0 to 7.3 points, and nearly four times as good as a random pick.

So in six years of tests, a formula with one line is about as good as our model with 19 numbers. We say it like this from now on, in the guide and on the first page.

## Why the model stays

The plan says that nothing changes after the test, and there is one more reason. The two are equal only as long as everybody is honest. We added false complaints to healthy cars of 2022 and looked at who gets on the list:

| False complaints about one car | On the list of the jump score | On the list of the model |
| --- | --- | --- |
| 5 | 3% | 7% |
| 10 | 82% | 22% |
| 20 | 99% | 58% |
| 30 | 100% | 79% |
| 50 | 100% | 95% |

Ten people with an email address each can put a rival's car on the list of the simple score. The model looks at other numbers too, so it takes about twice as many. That is harder to fool, and it is not safe. The real protection is the next step: a person reads the texts, and twenty invented ones look alike.

## When to choose differently

If nobody can file a false complaint, for example inside a company that knows its customers, take the jump score. It is one line of code, it needs no training, and everybody understands it.
