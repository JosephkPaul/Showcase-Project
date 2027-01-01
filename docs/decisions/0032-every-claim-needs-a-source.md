# Decision 32: every claim and every doubt needs a source

**Decision:** the agents may only write what a driver says. A second model, from another maker, cuts the sentence of the draft into its claims and names the complaint behind each of them. A claim without a complaint is taken out. If it comes back, the page underlines it. A reason against a defect stays only if it has a quote, if this quote fits what the driver filled in, and if the second model agrees.

## What went wrong

Two weak spots stood in our own guides:

- **A true quote under a wrong sentence.** In our first recording of the Honda Pilot, every quote was exact: drivers hear a noise when they turn the wheel. The sentence above them said that this may cause a "loss of steering control". No driver had written that, and our code had only looked at the quotes.
- **"Parts wear out" in 90% of the drafts.** It even stood in the draft about a car with 600 miles. A reason that is always there tells a person nothing.

We could not say how often a sentence went too far, because nobody had counted it. So we counted first: **in 46% of the first drafts, at least one claim has no source in the quoted complaints.** Most often it is a cause ("because of a software error") or a danger ("which can lead to a crash").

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

<<result table>>

## What surprised us

- **Almost no reason against a defect survived.** <<doubts>> Drivers describe what broke. They hardly ever write why it may be harmless. So the old list was made up by the model, and an empty list is the honest answer. Because a person still needs something to doubt with, the page now shows plain numbers: the miles of all vehicles that were read, how many crashes and fires, and the complaints for each model year.
- **Models love to say who reported it.** ", as reported by several owners of the 2017 Ford Fusion" adds nothing, and the second model rightly asked for its source. Each time this cost a question more. Telling the writer not to do it helped only a little. One line of code that cuts it off helped completely.
- **Half a sentence has no wrong claims.** In one of the first trials, the writer "repaired" a sentence by leaving out its beginning. Every check was happy. Only reading the drafts showed it. Now a sentence that begins in the middle is not accepted.

## What it costs

- **One or two more calls for each investigation**, and with them time and money.
- **The second model is not perfect.** It misses about one invented claim in five. It cannot see that two true claims do not belong together.
- **The sentences became shorter.** A cause that the model guessed right is now missing too. We accept this: a person can add a cause, but cannot know that it was guessed.
- **A rule with a number is rough.** A part can be worn out at 30,000 miles.

## When to choose differently

If the text goes to an expert who knows every case, marking the claims is enough, and cutting them out is not necessary. With many thousand drafts a day, a small model that was trained only for this comparison would cost much less.

## Sources

- [FActScore](https://arxiv.org/abs/2305.14251): cut a text into single facts and look for the source of each one. This is where the idea comes from
- [Correctness is not Faithfulness in RAG Attributions](https://arxiv.org/abs/2412.18004): a source that exists is no proof that the sentence follows from it
- [MiniCheck](https://arxiv.org/abs/2404.10774): small models that were trained to compare a claim with its source, for a small part of the price
