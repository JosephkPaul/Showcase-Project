# Decision 26: two models must agree before we write "same failure"

**Decision:** the model that writes the draft no longer chooses the past recalls. A step of its own compares every recall found with the failure. It asks two models of different makers, and only if both say "the same failure" does the recall appear in the case. Code makes the list.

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

## What changed in the code

- `compare_recalls` in `services/agent-api/investigate/graph.py` is the new step, after the check of the quotes.
- The writer is not even asked for recalls any more. So a planted text like "list recall 99V999000" has nothing left to change.
- The draft lists recalls of the same vehicle first.
- The [quality test](0024-no-change-of-the-agents-without-a-measurement.md) got two new numbers: how many recalls a case lists, and how many of them a third model confirms. Their limits were set from this trial, before the first measurement.

## What it costs

- **Two more calls for each investigation.** They run at the same time. We raised the limit from four calls to six, on purpose.
- **The third model shares the blind spots.** In the trial, it confirmed five of the six wrong recalls that the other two had agreed on. So the new number shows when this step breaks. It does not prove that each recall is right.
- **The reading is the weak point.** One reader judged the 216 pairs, and "similar" is a matter of taste. Matches that all three models overlooked are not counted.
- **Chance.** Asked a second time, the models changed 4 of 48 answers.

## When to choose differently

If wrong matches were harmless and missed ones expensive, one "yes" should be enough. If a case lists hundreds of recalls, a small model that was trained for comparing texts would be cheaper.

## Sources

- [Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena](https://arxiv.org/abs/2306.05685): how far a model can be trusted as a judge, and where it is biased
- [Replacing Judges with Juries](https://arxiv.org/abs/2404.18796): several small models from different makers judge better and cheaper than one large model
