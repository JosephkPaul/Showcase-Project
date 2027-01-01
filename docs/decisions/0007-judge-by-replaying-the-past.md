# Decision 7: judge the warnings by replaying the past

**Decision:** go back to each past month, list the 20 vehicle parts that look most suspicious with what was known then, and count how many were recalled in the next 12 months.

## Options

1. Show a few famous recalls that the system would have seen early.
2. Split all examples at random into training and test, and report the accuracy.
3. Replay the past month by month.

## Why option 3

- **It matches the job.** An investigator has time for a fixed number of cases. The useful question is how many of those 20 were worth the time.
- **It cannot look into the future.** Scores, averages and models use only complaints and recalls that were public by that month. A test compares every number with a version of the data that ends in that month.
- **It includes the misses.** A paper presented at NHTSA's own safety conference tests its method on one famous case, the GM ignition switch, and says that it could not measure precision or recall. Real recalls give us an answer key, even if it is not a perfect one.

Accuracy would mislead here. Only about 3 in 100 of the vehicle parts we look at are recalled within a year, so a system that never warns would be 97% accurate.

## The rules we set before looking

- Models and settings are chosen on the years 2019 to 2022.
- The years 2024 and 2025 are used once, at the end. An early draft was tried on 2023, so that year counts for neither side.
- Added in January 2027: 2015 to 2018 were used once too, for a second test with its own written plan ([decision 28](0028-a-second-final-test.md)). No untouched year is left. The next fair test is the future, and [the scorecard](../stage-3-detection.md#3-the-result) keeps count.
- Everything a model learns must have been known before the first test month. The answers for a month need another 12 months, so there is a one year gap between training and test.
- Every way of ranking gets the same 20 warnings a month.

## What it costs

- A recall is not the only sign of a defect. A warning that counts as wrong here may still be a real problem that nobody has recalled yet.
- A recall of the same part can have a different cause than the complaints. The result shows a pattern, not proof.
- 20 warnings a month is our guess of what one investigator can read.
- One part is not a perfect replay. The text model that fills in missing parts learned from complaints up to the end of 2024, so for 2024 and earlier it has read later texts. It never saw a recall. Without its help the result on 2019 to 2022 was 14.4% instead of 14.6%, so it does not explain the result.

## Sources

- [A Check Engine Light for the Automotive Industry](https://static.nhtsa.gov/esv/pdf/ESV/Proceedings/28/ESV26-289.pdf), the conference paper
