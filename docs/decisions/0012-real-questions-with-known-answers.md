# Decision 12: test the search with real questions

**Decision:** the test questions are real complaints in which the driver named the recall. We hide that part and check whether the search finds the recall from the rest of the story.

## Options

1. Try a few searches and see whether the results look good.
2. Let a language model invent a question for each recall.
3. Write questions and answers by hand.
4. Use complaints that already contain the answer.

## Why option 4

- **The questions are real.** They have the words, the detours and the missing details of real drivers. Invented questions are built from the answer, so they borrow its words. Research on such test sets finds that they make every search look better than it is.
- **The answers come from people.** When someone calls the agency, the operator often notes "the contact related the failure to NHTSA Campaign Number 21V473000". A person made that link.
- **It costs nothing**, and there are thousands. By hand we might have managed fifty, and fifty questions cannot show a difference of five points.

## How we keep it fair

- Every sentence that mentions a recall or its number is removed.
- The recall must cover the driver's car. Otherwise the driver named the wrong one, and the question is dropped.
- Complaints that name two recalls are dropped, because the right answer is not clear.
- A recall appears at most twice, so one famous recall cannot decide the result.
- Complaints received before 2025 are used to choose the best way to search. Those from 2025 on, about other recalls, are used once at the end.

## What we measure

- **Right recall in the top 5.** An investigator, or an agent, reads about five results.
- **Right recall in first place**, and the average of one divided by the place (mean reciprocal rank), which rewards a better order.
- **Seconds per search.**

## What it costs

- Only one recall counts as right. A manufacturer sometimes recalls the same defect twice, and finding the sister recall counts as a miss. So the real quality is a little higher than the number.
- The answer can be wrong. The driver guessed, and nobody checked it.
- These drivers already knew about the recall. Drivers who never heard of one may describe the failure differently.

## Sources

- [Towards Understanding Bias in Synthetic Data for Evaluation](https://arxiv.org/abs/2506.10301v2): absolute scores can mislead, comparisons between systems less so
- [Synthetic Test Collections for Retrieval Evaluation](https://arxiv.org/html/2405.07767v1): invented questions make systems score higher than real ones
