# Decision 35: a limit at the door, and no automatic scaling

**Decision:** we do not add copies automatically when many people come. Instead, nginx limits how often somebody may try a password, and it takes the password of the agents away from every request that comes from outside.

## The problem

"How many people can use this at the same time?" We had no answer. Kubernetes can start more copies when there is more to do, and it would look good in this project. But first we wanted to know what breaks.

So a program called k6 plays a crowd: each person loads the list, thinks for a moment, opens a case, and reads it. We measured on one computer with four processors, where the crowd ran too:

| People at the same time | 95 of 100 clicks take at most | Failed |
| --- | --- | --- |
| 200 | 17 ms | none |
| 1,000 | 79 ms | none |
| 2,000 | 1.9 seconds | one in three |

At 2,000 people, nginx opens a new connection to the case service for each of 900 clicks a second, and it runs out of free numbers for them. We tried the setting that keeps connections open. Then only four of a thousand clicks failed, and the processors were the next limit.

A team that looks after 20 warnings a month has perhaps ten people. So the number of people is not the problem.

## What we found instead

The slowest thing in the whole system is the check of a password. That is on purpose: whoever steals the list of passwords should need years to guess them. But everybody may knock at the door, and each knock costs 75 milliseconds of a processor. So we let one stranger guess, as fast as possible:

| 200 people work, and | Half of the clicks take at most | 95 of 100 take at most |
| --- | --- | --- |
| nobody guesses | 4 ms | 7 ms |
| a stranger guesses passwords | 79 ms | 512 ms |
| the same, with a limit at the door | 4 ms | 17 ms |

One stranger without an account made every click about 20 times slower. And nothing stopped the guessing itself, at more than 50 tries a second.

Then we looked at the door more closely, and found a second way in. The agents have an account of their own, and they send their password with each request. Nobody outside needs this account, but it worked there too. With its password, a stranger could have written drafts without our agents and without any of our checks.

## Options

- **Option A: more copies, started automatically.** They would only give the stranger more to waste.
- **Option B: lock an account after some wrong tries.** NIST asks for it, after 100 at the latest. But then a stranger can lock out a person on purpose, and we have only one account for a team.
- **Option C: a limit for each address in nginx.** Two tries a second and ten at once are more than a person needs.

We chose C. It needs a few lines, and nginx refuses a try in about a millisecond.

## How it stays like this

On every push, 200 people work while somebody guesses as fast as possible. If 95 of 100 clicks take longer than half a second, or if one in a thousand fails, GitHub is red. One more test tries the account of the agents from outside.

## What it costs

- **Somebody with a thousand addresses gets a thousand times the limit.** Only a service in front of the whole system can stop that.
- **Behind one shared address, all people share one limit.** If thirty people of one office sign in within the same five seconds, some of them have to wait a moment. The page says so.
- **We left the setting for 2,000 people out.** An open connection can break while a new version comes, and releases without an error matter more to us than people who do not exist.

## When to choose differently

If many people come, keep the connections open first, and then add copies. For live investigations, the limit is another one: the free workspace allows about one question a second to a language model, and one investigation needs five to seven. That is about ten investigations a minute, for everybody together.

## Sources

- OWASP, [Password storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): a slow check can be used to keep a server busy
- NIST, [Digital identity guidelines, authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators), on limits for wrong tries
- nginx, [limit_req](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html)
- [k6](https://grafana.com/docs/k6/latest/)
