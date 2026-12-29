# Decision 6: one name for each vehicle part

**Decision:** a short, visible table translates part names from complaints and recalls into shared names.

## The problem

Drivers choose from a short list on the complaint form. Manufacturers' recalls use a longer list. The same part gets two names:

| Complaints say | Recalls say |
| --- | --- |
| ENGINE | ENGINE AND ENGINE COOLING |
| SERVICE BRAKES | SERVICE BRAKES, HYDRAULIC |
| FUEL/PROPULSION SYSTEM | FUEL SYSTEM, GASOLINE |

Nothing fails when these do not match. The pipeline runs, the tables fill, and brake recalls simply seem to come without warning. Only a look at the real files showed it.

## Options

1. Compare names as they are.
2. Let a language model match the names.
3. Write the translation down as a table.

## Why option 3

- **It matters.** For first recalls since 2021, matches with an earlier complaint about the same part rose from 2,493 to 3,044, or 22% more.
- **The list is short.** There are about 50 main part names, and 15 need translating. A person can check all of them, and a test covers the important ones.
- **It gives the same answer every time.** A language model adds cost and can change its mind. It is a better fit for the free text, in a later stage.

## What it costs

- NHTSA can add a new name, and somebody has to notice it. New names are not lost, they just stay unmatched.
- Some detail disappears. Air brakes and hydraulic brakes now share a name. The full part name is still in its own column.

## What it does not solve

Most recalls had no earlier complaint about the same part. Many concern buses, trucks and trailers that private drivers rarely report. Others can come from the manufacturer's own tests. The detection model can only be judged on recalls that drivers could have noticed.
