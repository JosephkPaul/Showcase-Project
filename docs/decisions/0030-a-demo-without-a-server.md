# Decision 30: the public demonstration has no server

**Decision:** everybody can try the page at one address, without installing anything. It is a website of plain files on GitHub Pages. The warnings and the recorded investigations are inside it, and a small file in the browser answers in place of our four services.

## Why we need it

Until now, somebody who wanted to see the product had to install Docker and wait three minutes. A recruiter on a phone cannot do that, and most people never clone a repository.

## Options

- **Option A: a video or a few pictures.** They always work. But nobody can click, and a video is old after the next change.
- **Option B: run the real system in the cloud for free.** We looked for a place that is free for good, takes no credit card, and runs four services and a database. We found none. The free offers go to sleep after a few minutes, delete the database after a month, or ask for a card.
- **Option C: a development machine in the browser (GitHub Codespaces).** The visitor needs an account, waits for minutes, and uses up their own free hours.
- **Option D: the real page, with a stand-in for the services in the browser.**

We chose D. GitHub Pages is free for public repositories, and nothing in it can sleep, break or cost money.

## How we keep it honest

- **It is the same page.** The demonstration loads the files of `services/web/src`, and not a copy. When the page changes, the website changes with it.
- **It shows the same data.** The warnings come from the SQL file that fills the real database, and the investigations are the recordings that the real agent service plays.
- **It says what it is.** The first page says that the visitor watches a recording, and that nothing they write leaves the browser. One line in the page forbids every connection, so the browser itself makes sure of it.
- **A test goes the whole way** from a warning to a decision, without any server.

## What it costs

- The rules of the case service exist twice: in Java, and in about a hundred lines for the browser. The second version is only for show. If both disagree, Java is right.
- A visitor cannot see the parts that need a server: the sign-in, the roles and two people at the same time. Docker Compose shows those.

## When to choose differently

When the system has real users, it needs a real place to run. The Helm chart is ready for it.

## Sources

- GitHub, [What GitHub Pages is](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages) and [how a workflow publishes to it](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)
- [The state of free hosting](https://snapdeploy.dev/state-of-free-hosting), a comparison of free offers
- GitHub, [What Codespaces costs](https://docs.github.com/en/billing/concepts/product-billing/github-codespaces)
