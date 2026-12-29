# Stage 2: vehicle complaint data

This guide follows one complaint from the NHTSA website to a table the detection model can use. It ends with interview questions and model answers.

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
| Bronze | `complaint_lines`, `recall_lines`, `rejected_complaints`, `rejected_recalls` |
| Silver | `complaints`, `recalls` |
| Gold | `monthly_complaints`, `first_recalls`, `warning_before_recall` |

One job, `recall-radar-refresh`, runs the fetcher and then the pipeline. Its weekly schedule is set up but paused.

## 2. What the real files taught us

The first version was built from NHTSA's description of its files and made-up rows. The real files changed it in three ways.

**The same part has two names.** Drivers report the `ENGINE`, and recalls name the `ENGINE AND ENGINE COOLING`. No error appears. The matches are just missing. A shared list of names raised the matches by 22%. See [decision 6](decisions/0006-one-name-for-each-part.md).

**Missing data can look like good news.** In the first load, complaints started in 2020, but recalls went back to 2010. A recall from 2015 would have shown "no complaints before", which only means that we have no data. The comparison now needs one full year of complaints before a recall.

**One row is not one event.** One complaint about brakes and steering is two rows. One tire recall can be thousands of rows. Every count has to say what it counts.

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

## 7. Interview questions and model answers

**Walk me through your pipeline.**
A job downloads three public files from the US road safety agency and keeps each original. Databricks loads every line unchanged into bronze. Rules set broken lines aside with a reason, and the good ones become typed records in silver, one for each real record. Gold counts complaints by month, vehicle and part, and compares them with the date of the first recall.

**Why keep the raw lines if you have the clean table?**
Because my cleaning code can be wrong, and the agency replaces its files every day. My first version missed that the two sources name the same part differently. I caught that before the first load. If I find the next mistake after months of loads, I can fix the code and rebuild every table from the stored lines.

**Every file repeats all the old rows. How do you avoid duplicates?**
Each record gets a key made from what it is about, not from the row number, because the agency can change that number. AUTO CDC keeps the newest version for each key. Bronze still grows with each load, which is one reason the job is weekly and not daily.

**Why not compare snapshots and delete what is missing?**
The complaints come in two files that are updated separately, so a record that is missing from one file was not necessarily withdrawn. For safety data, I would also rather keep a withdrawn complaint and see when it was last published.

**What happens when the agency changes the file layout?**
The fetcher checks that most rows have the expected number of columns. If they do not, it refuses the file, reports a failure, and the tables stay as they were. Extra columns at the end are fine. A single broken row does not stop the load. It goes to a rejected table with the reason.

**How do you know your results are not cheating by looking into the future?**
I count complaints by the date the agency received them, and I leave out the month of the recall. I also need a full year of data before a recall. One limit remains, and I say so openly: old records may have been corrected since, and I only have copies from the day I started.

**Is Databricks too much for this amount of data?**
For the size, yes. PostgreSQL could hold it. I chose it for the scheduling, table history, access rules and model tracking in one place, and because the free edition has no end date. If the project only needed these tables, I would use PostgreSQL.

**What was the hardest problem?**
One that produced no error. Complaints and recalls use different names for the same part, so brake recalls looked as if nobody had complained. I found it by comparing the real values from both files, before trusting any result. Shared names raised the matches by 22%.
