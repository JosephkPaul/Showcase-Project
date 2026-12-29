"""The texts that can be found: one document for each vehicle recall."""

import re

# One word for each vehicle, such as 2013_FORD_FOCUS, because the search filter compares words.
VEHICLE = "trim(BOTH '_' FROM regexp_replace(upper({text}), '[^A-Z0-9]+', '_'))"

# Nearly every description starts with "Ford is recalling certain 2013-2014 Focus vehicles."
# The vehicles have their own column. In the text, they would hide what failed.
WHO_AND_WHICH = r"^.{0,150}?\b(recall|RECALL)(ing|ING|s|S)?\b.*?\.\s+(?=[A-Z])"
CUT = f"regexp_replace(defect, r'(?s){WHO_AND_WHICH}', '')"
# Doubled, because the text below is filled in a second time with the name of the catalog.
FAILURE = CUT.replace("{", "{{").replace("}", "}}")

RECALLS = f"""
SELECT campaign,
       first(concat_ws(' ', {FAILURE}, consequence)) AS text,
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
  reported_date DATE,
  embedding ARRAY<FLOAT> COMMENT 'The meaning of the text as numbers',
  embedded_by STRING COMMENT 'The model that made the numbers'
)
COMMENT 'One searchable text for each vehicle recall'
TBLPROPERTIES (delta.enableRowTracking = true)
"""

# Only new and changed recalls are written. A changed text loses its numbers and gets new ones.
MERGE = f"""
MERGE INTO {{catalog}}.gold.recall_documents AS old
USING ({RECALLS}) AS new
ON old.campaign = new.campaign
WHEN MATCHED AND struct(old.text, old.parts, old.vehicles, old.reported_date)
  IS DISTINCT FROM struct(new.text, new.parts, new.vehicles, new.reported_date)
  THEN UPDATE SET text = new.text, parts = new.parts, vehicles = new.vehicles,
    reported_date = new.reported_date,
    embedded_by = CASE WHEN old.text = new.text THEN old.embedded_by END
WHEN NOT MATCHED THEN INSERT (campaign, text, parts, vehicles, reported_date)
  VALUES (new.campaign, new.text, new.parts, new.vehicles, new.reported_date)
WHEN NOT MATCHED BY SOURCE THEN DELETE
"""

TO_EMBED = """
SELECT campaign, text FROM {catalog}.gold.recall_documents
WHERE embedded_by IS DISTINCT FROM '{model}'
"""

SAVE_EMBEDDINGS = """
MERGE INTO {catalog}.gold.recall_documents AS old
USING new_embeddings AS new
ON old.campaign = new.campaign
WHEN MATCHED THEN UPDATE SET embedding = new.embedding, embedded_by = '{model}'
"""


def vehicle_word(year: int, make: str, model: str) -> str:
    return re.sub(r"[^A-Z0-9]+", "_", f"{year} {make} {model}".upper()).strip("_")
