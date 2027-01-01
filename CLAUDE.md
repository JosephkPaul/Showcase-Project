# Rules for the AI coding agent

This project is built with Claude Code, and it reads this file first. The file holds only what the code does not show. The overview is in `docs/architecture.md`.

GitHub enforces the rules that may have no exception. The checks turn red if somebody changes the agents without a measurement, changes a published list, adds a package with a known hole, or writes a link that leads nowhere.

## Check your work

- Python, in the folder of each part: `uv run ruff check . && uv run ruff format --check . && uv run pytest -q`
- `services/case-service`: `mvn -B -ntp verify` (needs Docker)
- `services/web`: `npm test && npm run build`, and for the public website `npm run demo && npm run demo:e2e`
- The whole system: the jobs `whole-system` and `kubernetes` in `.github/workflows/ci.yml`

## Tests that may not be used twice

Whoever looks at a test again and again ends up with a choice that fits only this test.

- **Ranking:** choose on 2019 to 2022. The years 2015 to 2018 and 2023 to 2025 are used up. Describe their results, but choose nothing by them.
- **Agents:** choose with `--part=choose`. The warnings of 2025 and the eight new attacks, `--part=final`, are used up.
- **The simpler model** gets one test: the year 2026, once, in January 2028 (decision 36). Until then, do not try it on any other new year.
- **The published list**, `data/published/2026-11.json`, never changes. The website counts in public how many of these warnings come true (decision 34).

## Numbers

- Say the second half of each number too: chance, luck, or the simple way that it was compared with. Results that were worse than we hoped go into the guides as well.
- Do not lower a limit in `services/agent-api/evaluation/quality.py` to turn a check green. A limit comes from measurements of the same code (decision 24).
- A test that fails only sometimes has found something. Read its log before you start it again, and never skip it.

## What breaks without an error

- Use the day when the agency received a complaint, never the day of the incident. Otherwise the replay sees the future.
- During a release, the old and the new version run at the same time. So tables only get additions (decision 22), and the evidence server goes out before the agents that need something new from it.
- `databricks bundle deploy` removes every job that the current branch does not know. Read `databricks bundle plan` first.

## Never

- No service that costs money or asks for a credit card, and no program that only imitates a real product.
- Nothing private, because everybody can read this repository: no e-mail address, no token, no address of a Databricks workspace. No text of a complaint in the log of a workflow, because people write their names into them.

## How we write

- Simple words and short sentences. For many readers, English is a second language.
- An important choice gets a record in `docs/decisions/`: what else was possible, why we chose this, what it costs, when to choose differently, and the sources. Add a line to the list there.
- The first line of a commit says what changes, and the text below it says why.
