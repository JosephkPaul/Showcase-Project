# Incident review: the database froze, and the service hung with it

**Date:** December 30, 2026. **Kind:** a rehearsal on our own computer. Nobody was harmed, but both mistakes were real.
**In one sentence:** when the database accepted connections and never answered, the case service waited for 30 seconds each time, and later it blamed the person with "403, forbidden".

This review looks for causes in the system, not for somebody to blame. The next person would have made the same mistakes, because the normal settings lead there.

## What a person would have noticed

- Before the first repair, each click hangs for 30 seconds and then fails. After a short time, all places for requests are taken by waiting ones.
- Before the second repair, the page says that the person has no right to see the cases. They would ask for access, and nobody would look at the database.

## What happened

| When | What |
| --- | --- |
| Stage 6 | We stop the database. The service says "not ready" in 30 milliseconds. All is well |
| Stage 6 | We **freeze** it instead (`docker pause`). The health check takes 30 seconds |
| Stage 6 | We set three limits. A new test freezes a real database. It still fails: our limit of 10 seconds for a running query is too long for a health check that has 5. We take 3 seconds, and the test is green |
| Stage 7 | Monitoring is new. We freeze the database again, to see if an alarm rings |
| Stage 7 | The alarm rings. But the list answers **403**, and the monitoring says **500**. Two sources that disagree are a gift |
| Stage 7 | We write a test that expects 500 and gets 403, repair the cause, and the test is green |
| Stage 7 | We measure the alarm once more, with somebody at work: it rings 94 seconds after the freeze. One minute of that is on purpose, so that a short hiccup wakes nobody |

## Why it happened

**Why did it hang?** The connection pool waits 30 seconds for a connection by default. The driver of PostgreSQL waits for an answer without any limit. A dead database closes the connection, so nobody notices these settings. A frozen one does not.

**Why did our tests not find it?** They stopped the database. We tested the failure that is easy to imagine.

**Why "403"?** When something breaks inside the service, Spring calls an error page. Spring Security looks at this second call too, and our last rule says: everything that is not on the list is forbidden. The error page was not on the list. So the rule that protects us turned each of our errors into the fault of the person.

**Why did nobody see that earlier?** Our tests used a tool that never calls the error page. Only a real request over the network does.

## What went well

- We found both mistakes ourselves, before anybody used the system.
- After the first repair, the limits held in the second freeze: the service answered within seconds and recovered by itself.
- The monitoring showed the truth when the page did not.

## What we changed

| Change | Protects against |
| --- | --- |
| Limits: 2 seconds for a connection, 1 to test an old one, 3 for a running query | Hanging |
| A test freezes a real database on every push, and asks over the network | Both mistakes coming back |
| Error pages are allowed for everybody. They contain no data | "403" instead of "500" |
| An alarm for errors of the case service | Nobody noticing |

## What is still open

- **All eggs in one basket.** There is one database. While it restarts, everything stands still, for about 4 seconds in our rehearsal. A company would use a managed one with a second copy.
- **A finished draft can get lost** if the database dies in the moment when the agents save it. The person must click again. Trying to save it again for half a minute would help.
- **A long migration would be cut off** by the limit of 3 seconds. The next one that needs longer must bring its own limit.

## What to remember

**Dead is easy, slow is hard.** Set a time limit for every call to somebody else, and test it by freezing, not by stopping.
