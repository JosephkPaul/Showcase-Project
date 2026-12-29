"""Turns complaints into examples: what the driver wrote, and the part it was filed under."""

import pandas as pd

UNKNOWN = "UNKNOWN OR OTHER"
QUERY = """
SELECT complaint_id, min(received_date) AS received, first(description) AS text,
       array_sort(collect_set(component_group)) AS parts
FROM {catalog}.silver.complaints
WHERE product_type = 'V' AND length(description) >= 40
GROUP BY complaint_id
-- A complaint about several parts cannot teach which words belong to which part.
HAVING size(parts) = 1
"""


def one_known_part(complaints: pd.DataFrame, minimum: int = 200) -> pd.DataFrame:
    """Complaints filed under exactly one part. Parts with very few examples are left out."""
    single = complaints[complaints.parts.map(len) == 1]
    single = single.assign(part=single.parts.map(lambda parts: parts[0]))
    single = single[single.part != UNKNOWN]
    enough = single.part.value_counts()
    return single[single.part.isin(enough[enough >= minimum].index)]


def split_by_time(examples: pd.DataFrame, choose_from: str, test_from: str):
    """Train on the past, choose on the next period, test on the last one.

    Some drivers send the same text many times. A text that was seen before is removed from the
    later periods, or the test would reward remembering.
    """
    ordered = examples.assign(
        received=pd.to_datetime(examples.received),
        key=examples.text.str.lower().str.replace(r"[^a-z]+", " ", regex=True).str.strip(),
    ).sort_values(["received", "complaint_id"])
    ordered = ordered.drop_duplicates("key").drop(columns="key")
    choose, test = pd.Timestamp(choose_from), pd.Timestamp(test_from)
    return (
        ordered[ordered.received < choose],
        ordered[(ordered.received >= choose) & (ordered.received < test)],
        ordered[ordered.received >= test],
    )
