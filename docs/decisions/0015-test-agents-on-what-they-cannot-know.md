# Decision 15: test the agents only on recalls they cannot know

**Decision:** we test on warnings from July 2024 and later, with a language model whose training data ends in June 2024. Every tool shows only what was known on the day of the warning.

## The problem

In [decision 7](0007-judge-by-replaying-the-past.md) we judged the warnings by replaying the past. For a language model, that is not enough. It has read news, forums and recall lists up to some day. Ask it about the 2016 Takata airbags, and it seems to foresee the recall. It only remembers.

Hiding later rows in the tables does not help, because the answer is inside the model. Research on stock prices tested the usual tricks. Telling the model "today is May 2015, use nothing later" failed. Replacing the names failed too, because the models could guess who was meant.

## What we compared

| Way to test | Problem |
| --- | --- |
| All past warnings since 2016 | The model knows most of these recalls. The result would look great and mean nothing |
| The same, with a hidden vehicle name | Models recognise the story. The agent also needs the vehicle to search |
| Wait for new recalls | Honest, but takes a year |
| **Only warnings after the end of the training data** | Fewer cases. We must know when the training data ends |

## Why this works

- **The end of the training data is documented.** The maker of gpt-oss-20b and gpt-oss-120b states June 2024. For most open models, no exact month is published.
- **There are enough cases.** Our replay gives warnings for every month up to the end of 2025.
- **Choosing and testing stay apart.** We choose on warnings from July to December 2024. The warnings from 2025 are used once, at the end.
- **The tools have no future either.** The day of the warning is part of every question to the data. It is filled in by code, so the model cannot change it. See [decision 16](0016-one-server-for-all-evidence.md).

## What it costs

- **We cannot simply take the newest model.** Claude Haiku 5.5, for example, [learned until June 2026](https://platform.claude.com/docs/en/models/haiku-5-5/overview). It may write better cases, but it may also know every recall in our test, so we could not prove it. For daily use, that is no problem: new warnings are always newer than the model. For the test, it is.
- **The cases to choose from are a mix.** Late 2024 has few recalls. So we took the warnings of all our ways to rank vehicles, and picked the cases so that 40% had a recall. The final test uses the warnings of the real model, as an investigator would have received them.

## When to choose differently

If the task has no "before" and "after", such as summing up a contract, any model can be tested on old examples. It is still worth asking whether the examples were published. Our own search for [planted instructions](0018-assume-the-model-obeys-the-wrong-person.md) is such a task, because we invented the attacks ourselves. There, the newest model is welcome.

## Sources

- [The Memorization Problem: Can We Trust LLMs' Economic Forecasts?](https://arxiv.org/abs/2504.14765) Models recall past numbers from before the end of their training, and neither instructions nor hidden names prevent it
- OpenAI on [gpt-oss-20b](https://developers.openai.com/api/docs/models/gpt-oss-20b) and [gpt-oss-120b](https://developers.openai.com/api/docs/models/gpt-oss-120b), with the end of their training data
