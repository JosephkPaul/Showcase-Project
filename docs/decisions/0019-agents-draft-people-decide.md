# Decision 19: agents draft, people decide, and the database remembers

**Decision:** the agents can only add a draft to a case. Only a person can open or close it, always with a reason. Every step goes into an audit trail that can only grow, and the database itself guards that rule.

## The problem

A case can start an investigation of a car maker, or bury a real danger. Months later somebody will ask: who decided this, what did they see, and why? "The AI said so" is no answer.

## Three choices

### 1. Who may do what

We give rights to roles, and the case service checks them on every call.

| Step | Agents | Investigator |
| --- | --- | --- |
| Read cases | yes | yes |
| Add a draft | yes | no |
| Open, close or send back | **no** | yes, with a reason |

A person may not add drafts either. Otherwise the trail could show a text as the work of the agents that a person wrote.

A rule in the prompt, "do not close cases", would be weaker. A model can be tricked ([decision 18](0018-assume-the-model-obeys-the-wrong-person.md)). A right that does not exist cannot be misused.

### 2. What if two things happen at once?

A person reads draft 1. In the meantime, somebody sends the case back, and the agents write draft 2. Now the person clicks "Close". Which text did they decide about?

- **Option A: lock the case while somebody reads it.** Then a person who goes to lunch blocks everybody.
- **Option B: the last click wins.** Then the trail can show a decision about a text that nobody has read.
- **Option C: the decision names its draft.** If there is a newer one, the service refuses and the page asks to read again.

We chose C. It is called an optimistic lock: we expect no conflict, and check at the end. It costs one number in the request and one condition in the SQL statement.

### 3. How the trail is protected

- **Option A: a rule in the Java code.** It does not hold for a script, a second service or a tired person with a database client.
- **Option B: a trigger in the database.** It refuses every update and every delete on the trail and on the drafts, for every program.
- **Option C: a chain of checksums, or a special ledger database.** This would also show changes by the owner of the database.

We chose B. It stops mistakes, and most attacks need more than that rule to be careless.

## What it costs

- **Corrections are new lines.** A typo in a reason stays for ever. The next line can say what is right.
- **The owner of the database can still switch off the trigger.** For a court, option C or a copy in a storage that nobody can change would be needed.
- **Personal data must stay out of the trail,** because it cannot be deleted there. The texts of the agency are already cleaned of names and vehicle numbers.

## When to choose differently

If a wrong decision costs little and can be undone, such as sorting mail, let the agents decide and let people check samples. If many people work on the same case at the same time, conflicts become normal, and a real lock or shared editing is kinder.

## Sources

- Martin Fowler, [Optimistic Offline Lock](https://www.martinfowler.com/eaaCatalog/optimisticOfflineLock.html)
- PostgreSQL, [Triggers](https://www.postgresql.org/docs/17/triggers.html)
