"""The texts that can be found: one document for each vehicle recall."""

import re

# One word for each vehicle, such as 2013_FORD_FOCUS, because the search filter compares words.
VEHICLE = "trim(BOTH '_' FROM regexp_replace(upper({text}), '[^A-Z0-9]+', '_'))"

RECALLS = f"""
SELECT campaign,
       first(concat_ws(' ', defect, consequence)) AS text,
       concat_ws('; ', array_sort(collect_set(component_group))) AS parts,
       concat_ws(' ', array_sort(collect_set({
    VEHICLE.format(text="concat_ws(' ', model_year, make, model)")
}))) AS vehicles,
       min(reported_date) AS reported_date
FROM {{catalog}}.silver.recalls
WHERE product_type = 'V' AND defect IS NOT NULL
GROUP BY campaign
"""

CREATE = """
CREATE TABLE IF NOT EXISTS {catalog}.gold.recall_documents (
  campaign STRING NOT NULL PRIMARY KEY, text STRING, parts STRING, vehicles STRING,
  reported_date DATE
)
COMMENT 'One searchable text for each vehicle recall'
TBLPROPERTIES (delta.enableRowTracking = true)
"""

# Only new and changed recalls are written, so only those need new embeddings.
MERGE = f"""
MERGE INTO {{catalog}}.gold.recall_documents AS old
USING ({RECALLS}) AS new
ON old.campaign = new.campaign
WHEN MATCHED AND struct(old.text, old.parts, old.vehicles, old.reported_date)
  IS DISTINCT FROM struct(new.text, new.parts, new.vehicles, new.reported_date) THEN UPDATE SET *
WHEN NOT MATCHED THEN INSERT *
WHEN NOT MATCHED BY SOURCE THEN DELETE
"""


def vehicle_word(year: int, make: str, model: str) -> str:
    return re.sub(r"[^A-Z0-9]+", "_", f"{year} {make} {model}".upper()).strip("_")
