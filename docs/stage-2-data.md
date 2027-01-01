# Stage 2: vehicle complaint data

This guide follows one complaint from the NHTSA website to a table the detection model can use.

## 1. The path of the data

```
NHTSA website
   |  fetcher: download if changed, check the layout
   v
archive volume     untouched original, with a checksum
   |  fetcher: unzip, convert to UTF-8 and gzip
   v
landing volume
   |  Auto Loader: read each new file once
   v
bronze             every line, exactly as published
   |  rules: set broken lines aside with the reason
   |  AUTO CDC: keep the newest version of each record
   v
silver             clean columns, no personal details
   |  count and compare
   v
gold               ready for dashboards and detection
```

| Layer | Tables |
| --- | --- |
| Bronze | `complaint_lines`, `recall_lines`, `investigation_lines`, `vehicle_lines`, and one `rejected_...` table for each |
| Silver | `complaints`, `recalls`, `investigations`, `vehicles_built` |
| Gold | `monthly_complaints`, `first_recalls`, `warning_before_recall`, `vehicles_built` |

One job, `recall-radar-refresh`, runs the fetcher and then the pipeline. Its weekly schedule is set up but paused.

This is how Databricks draws the pipeline from our code. Each of the four sources has its own row. A check puts broken lines into a table of their own, and the clean ones go on to the right:

![The pipeline in Databricks. Recalls, investigations, complaints and vehicles are read line by line, checked, and split into rejected and clean rows. The clean rows become tables, and these become the tables for the dashboard and the model.](images/stage-2-pipeline.png)

## 2. What the real files taught us

The first version was built from NHTSA's description of its files and made-up rows. The real files changed it in six ways.

**The same part has two names.** Drivers report the `ENGINE`, and recalls name the `ENGINE AND ENGINE COOLING`. No error appears. The matches are just missing. A shared list of names raised the matches by 22%. See [decision 6](decisions/0006-one-name-for-each-part.md).

**Missing data can look like good news.** In the first load, complaints started in 2020, but recalls went back to 2010. A recall from 2015 would have shown "no complaints before", which only means that we have no data. The comparison now needs one full year of complaints before a recall.

**One row is not one event.** One complaint about brakes and steering is two rows. One tire recall can be thousands of rows. Every count has to say what it counts.

**A file can change its name.** On January 1, 2027, the newest complaints moved from a file called 2025-2026 to one called 2025-2027. Our program knew only the old name. It would have found a file without any change, week after week, and reported that all is well. Now it knows the rule behind the names. It also looks at the newest row, and it stops with an error when three weeks bring nothing new.

**The same car has another name in every file.** A driver writes `GRAND CHEROKEE L`, and the maker reports `GRAND CHEROKEE L 4X4`. We take the longest beginning of the maker's name that drivers also use. On the real list this gives a number to 19 of the first 20 warnings. A wrong match would be worse than a missing one, so a name without a partner stays empty.

**The newest report is not always the best one.** Our first list said that 3,799 BMW X5 of 2026 were built. That looked wrong, and it was. The newest report of BMW had left out whole versions of the car, and most of the others were counted under X5 HYBRID, a name that almost no driver uses. Now we read the last four reports of each maker. A number of built cars can only grow, so the largest report is the most complete one. And a name without HYBRID counts the hybrids too. The list now says 77,689.

## 3. What the first load shows

Loaded on 29 December 2026. Stage 3 later added the complaints from 2015 to 2019, because a model needs a longer past to learn from. The numbers here are from the first load.

| | Rows in the files | Records in silver | Set aside |
| --- | --- | --- | --- |
| Complaints since 2020 | 649,815 | 649,738 | 2 |
| Recalls since 2010 | 250,329 | 115,676 | 0 |

The rows that are missing from silver are repeats. A separate count of the original files, without Databricks, gave the same numbers.

**An example to remember.** Ram recalled the brakes of its 2017 and 2018 heavy pickups on 27 November 2024 (campaign 24V896000), because a brake control unit could fail. By the end of October, drivers of the 2018 Ram 2500 alone had filed 1,630 complaints about the brakes. The first came 57 months before the recall.

**The honest limit.** There were 27,990 first recalls of a vehicle and part since 2021. Only 2,965 of them, about 11%, had any earlier complaint about the same part, and 902 had at least five. Many recalls concern trucks, buses and trailers that private drivers rarely report. An early warning from complaints can only help with the recalls that drivers could notice.

These counts do not prove that a complaint was about the recalled defect, only that it was about the same part. Stage 3 has to do better than counting.

**Two more sources since January 2027.** They do not change the ranking, because [they did not make it better](decisions/0029-signals-that-did-not-help.md). They answer the first two questions of a person who reads a warning.

| | Source | What it says |
| --- | --- | --- |
| Investigations | One file with every investigation of the agency | Does the agency already look at this part? Of the first 20 warnings, 6 |
| Vehicles built | An open interface with the quarterly reports of the makers | Are 40 complaints many? That depends on whether there are 5,000 such cars or 500,000 |

The second source is not a file but a series of questions and answers. The fetcher writes the answers into a file of its own, and from there they take the same way as everything else.

## 4. Three ideas to know well

### Safe to run twice

Every step can run again without harm. We ran the full job twice on the first day, and the second run added no rows. The fetcher skips a file that has not changed. Auto Loader remembers the files it has read. AUTO CDC writes the same key again instead of adding a row. If a run stops halfway, the repair is to run it again.

### Looking into the future by accident

To test an early warning, we pretend to stand at a past date. Any fact from after that date would make the result look better than it is. So we use the date NHTSA **received** a complaint, not the date of the incident, which can be months earlier. The month of the recall itself is left out too, because some of those complaints arrived after the news.

One limit remains. NHTSA can correct an old record, and we only have copies from today onward. The replay therefore uses today's text with the original received date.

### Personal details stop at bronze

The complaint files are public, but they contain the driver's city, part of the vehicle number and the dealer's contact details. Silver takes only the columns the project needs. A test checks that the others do not get through. The free text can still contain a name that somebody typed, so it is treated as sensitive in later stages.

## 5. Where to look

| Question | File |
| --- | --- |
| What gets downloaded? | `data/fetcher/fetcher/sources.py` |
| How is a changed file noticed? | `data/fetcher/fetcher/jobs.py` |
| How do the reports of the makers become one file? | `data/fetcher/fetcher/vehicles.py` |
| What are the rules for a good row? | `data/pipeline/src/recall_radar/cleaning.py` |
| How is the comparison calculated? | `data/pipeline/src/recall_radar/summaries.py` |
| How do the steps connect in Databricks? | `data/pipeline/src/transformations/` |
| What does the dashboard show? | `data/dashboard/overview.lvdash.json` |
| What gets created in Databricks? | `data/databricks.yml` and `data/resources/` |

The cleaning and counting code does not know about Databricks. It takes a table and returns a table, so its tests run on any computer in under a minute.

## 6. Run it yourself

Everything runs in the Databricks workspace, with nothing to install.

1. In Databricks, open **Workspace**, then the **Showcase-Project** folder.
2. Click the branch name next to the title, pull the newest version, and open **Web Terminal**.
3. Run:

```
cd data
databricks bundle deploy
databricks bundle run refresh
```

The first command creates or updates everything. The second downloads new files and fills the tables. Open **Jobs & Pipelines**, then **recall-radar**, to watch each table fill. The results are under **Dashboards**, in **Recall Radar**.
