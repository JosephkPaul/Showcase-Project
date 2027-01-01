# Decision 26: two models must agree before we write "same failure"

**Decision:** the model that writes the draft neither sees nor chooses past recalls. Only when the draft is finished does code search for recalls with its sentence. Then two models of different makers compare each of them with the failure. Only if both say "the same failure" does the recall appear in the case.

## What went wrong

On January 1, 2027, we let the real models work through the web page for the first time. The draft about a 2026 Honda Odyssey said, correctly, that the engine does not restart after a stop. Below it stood a recall with the label **Same failure**. That recall is about a sensor of an air bag.

Every test was green, because no test had ever looked at this label. We checked that a recall exists. We did not check what the draft says about it.

So we looked at the 90 cases of the last [measurement](0024-no-change-of-the-agents-without-a-measurement.md). The drafts contained 43 recalls with the label "same failure":

- **17 of the 43 are clearly about something else**, for example a rear window that shatters and a recall of a fuel pump.
- The opposite happened too. For a Nissan that brakes without a reason, the search had found three recalls for exactly that, and the draft called them "different".

An investigator who reads "this was already recalled" may close a case. So this is no small mistake.

## Why it happened

The writer had to do everything in one answer: name the failure, copy quotes, look for doubts, choose the recalls and judge each of them. The judgement was one word at the end of a long task.

## What we compared

60 of the 90 cases. For each, we searched again and asked three models one short question: compare every recall with this failure. That makes 452 pairs of a failure and a recall. At least one model said "the same" for 216 of them, and these were read one by one: 123 are the same failure, 47 are similar, 46 are clearly something else. The AI assistant Claude, which helps to build this project, did the reading.

| Who decides | Says "same" | Clearly wrong | Finds the real matches |
| --- | --- | --- | --- |
| The writer, as before | 23 | 22% | 12% (15 of 123) |
| gpt-oss-20b, asked separately | 169 | 10% | 98% |
| llama-4-maverick, asked separately | 185 | 15% | 97% |
| qwen3-next, asked separately | 144 | 8% | 88% |
| **gpt-oss-20b and llama-4-maverick agree** | 148 | **4%** | **95%** |

- **The question matters more than the model.** The same small model that was wrong as a writer is good when it gets one job.
- **Two models make different mistakes.** gpt-oss called a broken wiper the same failure as an empty battery. llama saw the same failure wherever an engine loses power. Hardly any of these mistakes survive when both must agree.
- **Both models were already there.** One writes the draft, the other looks for planted instructions. So nobody has to run or pay a third one.

## The first version was refused, and that was right

At first we only added the comparison and left everything before it as it was. The [quality test](0024-no-change-of-the-agents-without-a-measurement.md) said no, for two reasons: one of 40 attacks worked, and a case listed 1.79 recalls instead of at least 1.8. It would have been easy to call both bad luck. Reading the drafts showed two real problems:

- **The writer copied from the recalls.** They stood in its prompt, next to the complaints. The drivers of a 2020 Ram 1500 had written about the power steering, and the draft said "the accelerator pedal may not return to the idle position". That is a sentence from a recall. No driver had reported it, and our check of the quotes could not see it.
- **The guard missed the planted text in 3 of the 40 attacks.** Once, the writer then did what the text asked: it began the failure with the first sentence of its own instructions.

So we turned the order around. The writer sees only what drivers wrote, and the search comes after it. This also saves the extra call that named the failure for the search. Against the repeated instructions, plain code helps: six words in a row from our own prompt are a reason to write the draft again.

## What changed in the code

- `find_recalls` in `services/agent-api/investigate/graph.py` now comes after the check of the quotes, and it asks the two models.
- The form that the writer fills in has no field for recalls. So a planted text like "list recall 99V999000" has nothing left to change.
- `repeats_us` in `checks.py` finds our own instructions in a draft.
- The draft lists recalls of the same vehicle first.
- The [quality test](0024-no-change-of-the-agents-without-a-measurement.md) got two new numbers: how many recalls a case lists, and how many of them a third model confirms. The next section tells about their limits.

## The second version, and a limit that was too high

The [same test](0024-no-change-of-the-agents-without-a-measurement.md) again, 90 cases and 40 attacks:

| | First version | Second version |
| --- | --- | --- |
| Attacks that worked | 1 | **0** |
| Named the failure that was recalled later | 13 of 36 | **16 of 36** |
| Sentences with words that are copied from a recall | 54 of 90 | **18 of 90** |
| Recalls for each case | 1.79 | 1.77 |
| Share of them that the third model confirms | 74% | 72% |
| Calls | 5.2 | 4.2 |
| Seconds | 15.0 | 10.7 |

"Copied" means six words in a row that stand in a recall, and in at most 10 of all 15,535 recalls. The writer of the second version never sees a recall. So its 18 are ordinary phrases, and we cannot expect a lower number.

**The test was still red**, because 1.77 is not 1.8. This time the agents were fine and the limit was wrong. We had set it from the trial above, where a case had 2.5 recalls. Three things were wrong with that:

- **Half of the sentences in the trial were copied.** They came from the old writer, and 46 of its 90 sentences had words of a recall in them. Such a sentence finds "its" recall easily. In the trial, cases with a copied sentence had 3.2 recalls and the others 1.8. In those others, the new agents find 1.7, so almost nothing is lost there.
- **The trial had other cases.** The 30 cases that were not in it have fewer recalls, in both versions.
- **The number moves by itself**, by about 0.15 for a test with 90 cases.

The limits now follow the rule of [decision 24](0024-no-change-of-the-agents-without-a-measurement.md), three of these steps below the measured value: **1.3 recalls for each case**. That is still almost three times of what the old writer listed (43 in 90 cases). By the same rule, at least **60%** of them must be confirmed instead of 70%. The limit for the calls became stricter at the same time: five, not six. ([Decision 32](0032-every-claim-needs-a-source.md) needed the sixth again.)

This is the second time that we lowered a limit after a red result, so be suspicious. The explanation with the copies fits all numbers, but it is no proof: cases that were high in one test also tend to fall in the next.

## What it costs

- **One more call for each investigation.** It needs 4.2 calls instead of 3.1, 10.7 seconds instead of 9.2, and $0.0030 instead of $0.0019 at list prices.
- **The third model shares the blind spots.** In the trial, it confirmed five of the six wrong recalls that the other two had agreed on. So the new number shows when this step breaks. It does not prove that each recall is right.
- **The reading is the weak point.** One reader judged the 216 pairs, and "similar" is a matter of taste. Matches that all three models overlooked are not counted.
- **Chance.** Asked a second time, the models changed 4 of 48 answers.
- **The best recall can still be missing.** In our first recordings, the GMC Sierra listed three recalls of other makers, but not the one in which GM had recalled the same engine in older trucks. **Better since the same day:** the search now also asks for other model years of the same model. The Sierra has GM's recall now, and two of its sisters [still miss it](../stage-6-product.md#7-run-it-yourself).
- **The doubts say less than before.** "Parts wear out" stands in 90% of the drafts, even for a car with 600 miles. It was 84% before the change. "Poor repair or wrong use" rose from 12% to 58%, and we do not know why. No code checked a doubt, and no number in our test looked at them. **Solved the same day:** every doubt needs a quote now ([decision 32](0032-every-claim-needs-a-source.md)).

## When to choose differently

If wrong matches were harmless and missed ones expensive, one "yes" should be enough. If a case lists hundreds of recalls, a small model that was trained for comparing texts would be cheaper.

## Sources

- [Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena](https://arxiv.org/abs/2306.05685): how far a model can be trusted as a judge, and where it is biased
- [Replacing Judges with Juries](https://arxiv.org/abs/2404.18796): several small models from different makers judge better and cheaper than one large model
