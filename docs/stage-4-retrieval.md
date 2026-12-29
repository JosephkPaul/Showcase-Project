# Stage 4: finding past recalls

This guide explains how Recall Radar finds the past recall that matches a driver's story, and how we know whether the search is good. It ends with interview questions and model answers.

## 1. The path of a search

```
silver.recalls
   |  one text for each recall: the defect and what it can cause
   v
gold.recall_documents      13,865 recalls
   |  small open model: turn each text into 384 numbers
   v
AI Search index            finds texts by words, by meaning, or by both
   ^
   |  the question becomes 384 numbers too
"the front wheel felt loose and wobbled"
```

An investigator looks at a group of complaints and asks: has a maker already recalled this kind of failure? Drivers and engineers use different words, so a search for the same words is not enough.

| Job in Databricks | What it does | Results |
| --- | --- | --- |
| `recall-radar-search-index` | Writes the texts, turns new ones into numbers, brings the index up to date | `gold.recall_documents`, `gold.recalls_index` |
| `recall-radar-search-comparison` | Tries models and ways to search on real questions. Not part of the regular work | Experiment `recall-radar-search` |

## 2. How we judge it

The test uses real questions with known answers. Sometimes a driver, or the person who took the call, names the recall: "the contact related the failure to NHTSA Campaign Number 21V473000". We remove that sentence, search with the rest of the story, and check whether this recall comes up. [Decision 12](decisions/0012-real-questions-with-known-answers.md) lists the rules that keep the test fair.

An investigator asks two different questions, so there are two tests.

- **"Was this already recalled for this vehicle?"** We search only among the recalls of that vehicle. Typically there are six or seven of them. We count how often the right recall is in **first place**.
- **"Did other vehicles have a similar failure?"** We leave out the recalls of this vehicle. There is no single right answer now. So we count how many of the first five recalls are about the **same part**, such as the brakes, as the right recall.

## 3. The result

We chose the way to search on 300 questions received before 2025. Then we tested it once on 278 newer questions about other recalls:

| Way to search | This vehicle: right recall first | Other vehicles: same part |
| --- | --- | --- |
| Blind guess | 23% | 8% |
| Keywords | 64% | 49% |
| Meaning | 61% | 50% |
| **Both, the one we chose** | **66%** | **54%** |

- **For this vehicle, the right recall is in first place for two of three questions, and in the top 5 for 96%.** So an agent that reads five recalls almost always sees the right one.
- **For other vehicles, more than half of the first five are about the same part.** That is seven times as many as by chance.
- **Both together are better than either alone on other vehicles.** The lead is 2 to 8 points over keywords and 1 to 7 over meaning (95% ranges). For this vehicle, the lead over keywords can still be luck.
- **A search takes a tenth of a second.**

The numbers from the first 300 questions were almost the same, 62% and 55%. The choice did not just fit those questions.

## 4. What surprised us

**Our first good number was wrong.** We began with one test: search all recalls, and count how often the right one is among the first five. Meaning reached 66%, re-ranking even 78%. Then we hid the name of the car, and 66% became 8%. The search had mostly matched "Ford Explorer" with "Ford Explorer". A filter does that better. The number was not a mistake in the code. It answered a question that nobody had asked. [Decision 14](decisions/0014-filter-first-then-words-and-meaning.md) tells the whole story.

**Our fix was wrong too.** Before we understood this, we thought the list of cars at the start of every recall was in the way, and we removed it. The top 5 fell from 66% to 11%. That failure is what showed us the real cause. The old texts came back in a few seconds, because Delta Lake keeps earlier versions of a table.

**The wrong test would have picked the wrong search.** In the first test, meaning alone was slightly ahead of both together. In the two tests that match real questions, both together win.

**Re-ranking made it worse.** It is the usual next step, and guides promise about 15% better results. Our two small re-rankers pushed the right recall down. Our guess: they learned from web searches with short questions, and a driver's story is long and full of side remarks. In the first, wrong test they looked great, because they are good at spotting the same car name.

**The fastest model is not bad.** One model only averages the meaning of single words, 500 times faster than the others. For recognising failures it was as good as one of the well-known small models.

## 5. Five ideas to know well

### Embeddings

An embedding model turns a text into a list of numbers, here 384. It has learned from millions of examples to give similar numbers to texts that mean similar things. To search, we turn the question into numbers too and look for the texts whose numbers point in almost the same direction. Databricks uses an index called HNSW for this. It is a network of neighbours that finds the nearest texts without comparing all of them.

### Keyword search

It counts the words that the question and a text share. Rare words count more than common ones, and long texts get no advantage. The usual formula is called BM25. It is hard to beat for part numbers, error codes and names. It fails when two people use different words for the same thing.

### Hybrid search

Both searches run, and their two lists are merged. The usual rule is reciprocal rank fusion: a text gets one point divided by its place (plus a constant) from each list. The rule looks only at places, so it treats a weak list and a strong list alike.

### Re-ranking

An embedding model reads the question and the text apart, and only the numbers meet. A re-ranker reads both together, word by word, so it can judge more exactly. It is far too slow for thousands of texts. So the search picks a few, and the re-ranker only sorts those. It helps in many projects. In ours it did not.

### Filters

A condition on a column, such as the vehicle, is checked exactly and costs nothing. If we know something for certain, it belongs in a filter and not in the question. The search then has six recalls to choose from and not 13,865.

## 6. Where to look

| Question | File |
| --- | --- |
| What is the text of a recall? | `data/search/search/documents.py` |
| How are the test questions made? | `data/search/search/questions.py` |
| How do texts become numbers? | `data/search/search/embed.py` |
| Which ways to search are there? | `data/search/search/ways.py` |
| How does re-ranking work? | `data/search/search/rerank.py` |
| How is a search judged? | `data/search/search/judge.py` |
| How is the index brought up to date? | `data/search/build.py` |

## 7. Run it yourself

Open the **Web Terminal** as in [stage 2](stage-2-data.md), then:

```
cd data
databricks bundle deploy
databricks bundle run search_index
databricks bundle run search_comparison --only ways
```

The first run of `search_index` takes about 20 minutes. Later runs only read new and changed recalls. Then look at:

- **Catalog**, `workspace`, `gold`, `recalls_index`, to try a search of your own
- **Experiments**, `recall-radar-search`, to compare the ways to search

## 8. Interview questions and model answers

**What does your search do?**
It finds past recalls that match a driver's complaint. Drivers say "the wheel felt loose", recalls say "the toe link may not have been tightened". So I combine a keyword search with a search by meaning. First I filter by the vehicle, because that is known for certain.

**How do you know that it works?**
I found real questions with known answers. Some drivers name the recall in their complaint. I remove that sentence, search with the rest and check whether the recall comes up. In the final test on 278 questions that I had not used before, the right recall was in first place 66% of the time, and in the top five 96%. A blind guess would be first 23% of the time.

**Why not let a language model write the test questions?**
Because it writes them from the answer and borrows its words. Research shows that such tests make every search look better than it is. My questions have real spelling mistakes, detours and missing details.

**Tell me about a time when your numbers were misleading.**
My first test said the right recall was in the top 5 for 66% of the questions, and re-ranking raised it to 78%. I wanted to know what the search was matching, so I hid the car name. It fell to 8%. The search had recognised cars and not failures. I replaced the test with the two questions an investigator really asks, and the choice of the search changed. Since then I ask of every good number: what else could explain it?

**Why hybrid search?**
Because I measured it. For similar failures on other vehicles, 54% of the top five were about the right part. Keywords alone reached 49% and meaning alone 50%. It takes the same tenth of a second. Merging does not always help. When one of the two is much weaker, it pulls the other one down.

**How does the merge work?**
With reciprocal rank fusion. Each search gives a list, and a text gets one divided by its place plus 60 from each list. Then the points are added. It uses only the places, because the scores of the two searches are on different scales.

**Did you use re-ranking?**
I tested it and left it out. I tried two small open models. With the better one, the right recall came first for 52% of the questions instead of 62%, and a search took at least ten times as long. My guess is that these models learned from short web questions, and a complaint is a long story. With a graphics card I would try a stronger one on the same questions.

**Why did you not use the embedding model of the platform?**
I tried. In the free workspace it was limited to about one text per second, and loading would have taken four hours. A small open model in my own job needs twelve minutes. I compared six of them on my own questions. The one I chose recognises failures as well as models that need three times as long.

**What happens when a recall changes or a new one arrives?**
The job compares the texts with the table and writes only what is different. Only these texts get new numbers, and the index takes over only the changed rows. Each row also records which model made its numbers. If I change the model, every row is done again, because numbers of two models cannot be compared.

**Why no chunking?**
Chunking is for long documents. A recall text has about 460 characters and describes one defect and its consequence. Cutting it would separate the cause from the effect. For manuals or contracts I would cut along the headings and test the size.

**Why is there no index over the 1.1 million complaints?**
Questions about complaints have exact parts: this car, these brakes, this year. SQL finds every row. A search by meaning returns the most similar few and does not tell what it left out. I use it only where the words really differ.

**What would you do with more money?**
Use the hosted embedding and re-ranking models of the platform, test them on the same questions, and keep them only if they win. The test is the lasting part. The models are easy to replace.

**What is the weakest point?**
"Same part" is a rough measure, because two brake recalls can have different causes. I would let two people judge a few hundred results as useful or not and use that as a better answer key.
