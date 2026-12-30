# Decision 23: sessions live in the database

**Decision:** the case service keeps its sign-ins in PostgreSQL, with Spring Session. Any copy of the service can answer any request, and a new version signs nobody out.

## Options

- **Option A: in the memory of the service, as before.** With two copies, the second one does not know who signed in at the first. Every release signs everybody out.
- **Option B: always send a person to the same copy.** This hides the problem until that copy stops, and it stops at every release.
- **Option C: a signed token in the browser (JWT).** No copy has to remember anything. But a token stays valid until it expires. If someone leaves the company at noon, you cannot take it back without a list, and then you have a database again.
- **Option D: Redis.** Fast, and made for this. It is one more system to run, to protect and to repair.
- **Option E: the PostgreSQL that we already have.** One more query for each request.

We chose E. The database is needed for every request anyway, so it adds no new way to fail.

## What we learned while building it

**Strangers could have filled the table.** Spring remembers the address that a stranger wanted to see, to send them there after the sign-in. For this it opens a session, and now every session was a row. A program that calls us a million times would have left a million rows. Our page does not use this feature, so we switched it off. A test sends a request without a sign-in and expects no new row.

## What it costs

- A frozen database now stops everything, even pages that need no data. The service answers with an error after a few seconds instead of hanging ([incident review](../incidents/2026-12-30-frozen-database.md)).
- Each request asks the database once more.

## When to choose differently

If the company has a sign-in service, use OpenID Connect and let it decide who may come in. With thousands of requests a second, move the sessions to Redis. The code stays the same.

## Sources

- Spring, [Sessions outside the memory of the service](https://docs.spring.io/spring-session/reference/http-session.html)
- OWASP, [Tokens and why it is hard to take them back](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_Cheat_Sheet.html)
