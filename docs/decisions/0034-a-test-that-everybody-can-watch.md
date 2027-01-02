# Decision 34: a test that everybody can watch

**Decision:** each list of warnings is written down in this project on the day when it is published, and nobody changes it any more. Every month, GitHub loads the newest recalls, counts how many of the warnings came true, and publishes the [website](https://josephkpaul.github.io/Showcase-Project/) with this number, good or bad.

## The problem

All our tests replay the past. We kept years apart and wrote down a plan, but a careful reader still has to believe us that no knowledge from later years got into the model. And no year is left that nobody has looked at.

One test cannot be spoiled: a list that is older than the recalls. Our list of November 2026 is the first one. Databricks keeps it and counts, but nobody outside can look into our workspace.

## Options

- **Option A: only Databricks counts.** It works, and no visitor sees it.
- **Option B: the browser of the visitor asks the agency.** That is always fresh. But the website promises that nothing leaves the browser, and it would stop working when the agency changes something.
- **Option C: GitHub counts, and builds the website again every month.** This needs no account and no server, and it costs nothing. The number can be a month old, so the page shows the date of the newest recall.

We chose C.

## How it works

- `data/published/2026-11.json` holds the list. Git shows every change of a file with its date. Somebody could forge the date of a change, but not the date of the tests that GitHub ran on it. And on every push, GitHub compares the list with its checksum, so nobody changes it by mistake.
- `data/scorecard.py` loads the public recall file and uses the same rules as Databricks. That takes ten seconds on a machine of GitHub. A recall counts if it is the first one for this part, and if the agency got it in the 12 months after the month of the list.
- The workflow `.github/workflows/demo.yml` starts on the 10th of each month, because a recall needs some days until it is in the file. On January 1, 2027, the newest one was nine days old.
- If the agency does not answer three times, the run is red, and the website keeps the number that it has. If not one of our vehicles is in the file, the program stops too, because then the names have changed, and it would count zero forever.

## What we expect

With one right warning in eight, as in our last test, two or three of the 20 will come true. With a random pick it would be about one.

The first count was 0 of 20, on January 1, 2027, the day when the list was published. The newest recall in the file was from December 23, 2026.

## What it costs

- **One list proves little.** Even a model that is right once in eight gets none of 20 right in seven of a hundred cases. Only many lists can show how good it is.
- **The warnings are not independent.** Four of the 20 are about the engine of a large vehicle from General Motors. One recall could make all four come true.
- **A recall of the same part can be about another defect.** The tests of the past have the same weakness, so the numbers can be compared.
- **The number may embarrass us.** That is the point. A test that can only look good is no test.
- **Somebody has to look whether the schedule still runs.** GitHub stops it when nothing has changed in a repository for 60 days. It writes an e-mail before, and one click is enough to go on. A program that invents a change every month could go around this rule. We do not do that, because the rule makes sense: nothing should run that everybody has forgotten.

## When to choose differently

If somebody bets money on such a list, a Git history is not enough. Then the list should get a signed time stamp from a public log.

## Sources

- Nosek and others, [The preregistration revolution](https://pmc.ncbi.nlm.nih.gov/articles/PMC5856500): why a prediction counts more than an explanation found afterwards
- GitHub, [Events that start a workflow](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows), also about the 60 days, and [what the e-mail says](https://github.com/orgs/community/discussions/184653)
