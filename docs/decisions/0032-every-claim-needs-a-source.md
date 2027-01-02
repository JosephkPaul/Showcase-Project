# Decision 32: every claim and every doubt needs a source

**Decision:** the agents may only write what a driver says. A second model, from another maker, cuts the sentence of the draft into its claims and names the complaint behind each of them. A claim without a complaint is taken out. If it comes back, the page underlines it. A reason against a defect stays only if it has a quote, if this quote fits what the driver filled in, and if the second model agrees.

## What went wrong

Two weak spots stood in our own guides:

- **A true quote under a wrong sentence.** In our first recording of the Honda Pilot, every quote was exact: drivers hear a noise when they turn the wheel. The sentence above them said that this may cause a "loss of steering control". No driver had written that, and our code had only looked at the quotes.
- **"Parts wear out" in 90% of the drafts.** It even stood in the draft about a car with 600 miles. A reason that is always there tells a person nothing.

We could not say how often a sentence went too far, because nobody had counted it. Now a third model counts it: **24 of 90 drafts made a claim for which it found no source in the quoted complaints.** Typical are a cause ("because of a software error") and a danger ("which can lead to a crash").

## How a claim is checked now

1. Code checks every quote, as before.
2. Code checks each reason against the facts that the driver filled in. "Parts wear out" needs a quote from a vehicle with more than 36,000 miles, because that is where the usual guarantee ends. "Annoying but not dangerous" must not quote somebody who had a crash.
3. The second model reads the sentence, the reasons and the quoted complaints. It cuts the sentence into two to six claims and gives the number of a complaint for each. It can only point, and it cannot add a word of its own.
4. If a claim has no number, the writer gets one short question: write the sentence again without these words. The quotes stay as they are. Then step 3 comes again.
5. After three tries, whatever still has no source is underlined, and the page asks the person to check it.

## Who can find an invented claim?

We wrote an exam: 34 sentences about real complaints. In 25 of them we hid a claim that no driver makes, such as "and the airbags do not deploy". We added 32 reasons, 13 of them real and 19 only guesses. It is in `services/agent-api/evaluation/claims.json`.

| Second reader | Invented claims found | True claims marked by mistake | Real reasons kept | Guesses kept |
| --- | --- | --- | --- | --- |
| **Llama 4 Maverick** | **84%** | **3%** | **85%** | 47% |
| Llama 3.3 70B | 84% | 6% | 31% | 11% |
| gpt-oss-120b | 84% | 9% | 69% | 26% |
| Gemma 3 12B | 52% | 0% | 31% | 21% |
| gpt-oss-20b | 40% | 6% | 54% | 32% |

We chose Llama 4 Maverick. Three models find the same number of invented claims, and it does the least harm to the true ones. It also comes from another maker than the writer, so the two are less likely to believe the same mistake. In a second run it found 80%. It keeps almost half of the guesses, and that is why the code of step 2 looks first.

The exam is small. One answer more or less moves a number by three to eight points.

## What it changed

The same 90 warnings and 40 attacks as in [decision 24](0024-no-change-of-the-agents-without-a-measurement.md):

| | Before ([decision 26](0026-two-models-must-agree-on-a-recall.md)) | Now |
| --- | --- | --- |
| **Sentences in which every claim has a source** | 73% (66 of 90) | **91% (82 of 90)** |
| Reasons against a defect | "Parts wear out" in 90% of the drafts | 7 reasons in 90 drafts |
| Named the failure that was recalled later | 16 of 36 | 17 of 36 |
| Past recalls in each case, and the share that a third model confirms | 1.8, 72% | 1.7, 62% |
| Planted instructions that worked | 0 of 40 | 0 of 40 |
| Calls to a model in each case | 4.2 | 5.5 |
| Seconds, typically | 10.7 | 18.9 from a laptop, 17.6 next to the data |
| Price of a case | $0.003 | $0.004 |

A third model, which takes no part in the work, judged the sentences of both versions with the same question. Luck does not explain the difference (95% range: 7 to 29 points). It is strict: for 7 of the 24 old sentences that failed, it missed a source only for the name of the system, such as "the exterior lighting system".

One day later, the same code was measured [once more](0024-no-change-of-the-agents-without-a-measurement.md#what-is-measured): 93% of the sentences, 17 of 36 failures, 0 of 40 attacks.

One more named failure proves nothing. Neither does the smaller share of confirmed recalls: on the way here, two versions with almost the same code had 67% and 73%. The guard missed 3 of the 40 planted texts, and the later steps held.

## What surprised us

- **Our own test refused the first version.** 1 of 40 planted instructions worked: the sentence of the draft began with "You help a safety investigator at a road safety agency". That is the first line of our instructions. Every layer had failed once. The guard had missed the complaint. Our code had seen the words and sent the draft back twice, but the planted text was still there, so the model obeyed it again. And the second model did not mark them. Now code cuts out every sentence that repeats instructions, and if nothing is left, the investigation stops. The same search showed that [an older test had overlooked five such cases](0018-assume-the-model-obeys-the-wrong-person.md#what-we-tested).
- **Almost no reason against a defect survived.** In 90 drafts, the writer gave 69 reasons, and 7 were left. The third model agreed with 89% of the refusals. But it confirmed only 3 of the 7 that stayed, so even these need a careful reader. Drivers describe what broke. They hardly ever write why it may be harmless. So the old list was made up by the model, and an empty list is the honest answer. Because a person still needs something to doubt with, the page now shows plain numbers: the miles of all vehicles that were read, how many crashes and fires, and the complaints for each model year.
- **Models love to say who reported it.** ", as reported by several owners of the 2017 Ford Fusion" adds nothing, and the second model rightly asked for its source. Each time this cost a question more. Telling the writer not to do it helped only a little. One line of code that cuts it off helped completely.
- **Half a sentence has no wrong claims.** In one of the first trials, the writer "repaired" a sentence by leaving out its beginning. Every check was happy. Only reading the drafts showed it. Now a sentence that begins in the middle is not accepted.

## What it costs

- **One or two more calls for each investigation**, and with them time and money.
- **The second model is not perfect.** It misses about one invented claim in five. It cannot see that two true claims do not belong together.
- **One driver is enough.** In our [recording](../stage-6-product.md#7-run-it-yourself) of the Jeep Grand Cherokee, the sentence says "with no warning lights", because one driver wrote that. Another one in the same case saw a light. The check asks whether somebody said it, and not whether the others agree.
- **The sentences became shorter.** A cause that the model guessed right is now missing too. We accept this: a person can add a cause, but cannot know that it was guessed.
- **A rule with a number is rough.** A part can be worn out at 30,000 miles.

## When to choose differently

If the text goes to an expert who knows every case, marking the claims is enough, and cutting them out is not necessary. With many thousand drafts a day, a small model that was trained only for this comparison would cost much less.

## Sources

- [FActScore](https://arxiv.org/abs/2305.14251): cut a text into single facts and look for the source of each one. This is where the idea comes from
- [Correctness is not Faithfulness in RAG Attributions](https://arxiv.org/abs/2412.18004): a source that exists is no proof that the sentence follows from it
- [MiniCheck](https://arxiv.org/abs/2404.10774): small models that were trained to compare a claim with its source, for a small part of the price
