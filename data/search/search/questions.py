"""Real questions with known answers.

Some drivers name the recall that they think caused their failure. We hide that part and keep the
rest of their words. A good search finds the recall without the number.
"""

import re

import pandas as pd

from search.documents import vehicle_word

QUERY = """
SELECT complaint_id, min(received_date) AS received, first(description) AS text,
       first(make) AS make, first(model) AS model, first(model_year) AS model_year
FROM {catalog}.silver.complaints
WHERE product_type = 'V' AND model_year IS NOT NULL
  AND description RLIKE '(?i)related the failure to[^.]{{0,40}}campaign'
GROUP BY complaint_id
"""

NUMBER = re.compile(r"\b(\d{2})V[- ]?(\d{3})", re.IGNORECASE)
GIVES_IT_AWAY = re.compile(r"campaign|recall", re.IGNORECASE)


def named_recalls(text: str) -> set[str]:
    return {f"{year}V{number}000" for year, number in NUMBER.findall(text)}


def without_the_answer(text: str) -> str:
    """Removes every sentence that mentions a recall or its number."""
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    keep = [s for s in sentences if not GIVES_IT_AWAY.search(s) and not NUMBER.search(s)]
    return " ".join(keep)


def without_the_vehicle(question: str, vehicle: str) -> str:
    """Removes year, make and model. Shows how much a search owes to the name of the car."""
    names = "|".join(vehicle.split("_"))
    return re.sub(rf"\b({names})\b", "", question, flags=re.IGNORECASE)


def make_questions(
    complaints: pd.DataFrame, documents: pd.DataFrame, per_recall: int = 2, minimum: int = 150
) -> pd.DataFrame:
    """One known answer each. A popular recall may appear only a few times."""
    covered = dict(zip(documents.campaign, documents.vehicles.str.split().map(set), strict=True))
    rows = []
    for row in complaints.itertuples():
        named = named_recalls(row.text)
        question = without_the_answer(row.text)
        vehicle = vehicle_word(int(row.model_year), row.make, row.model)
        if len(named) != 1 or len(question) < minimum:
            continue
        answer = named.pop()
        # If the recall does not cover this car, the driver named the wrong one.
        if vehicle in covered.get(answer, ()):
            rows.append((row.complaint_id, pd.Timestamp(row.received), question, vehicle, answer))
    columns = ["complaint_id", "received", "question", "vehicle", "answer"]
    table = pd.DataFrame(rows, columns=columns).drop_duplicates("question")
    mixed = table.sample(frac=1, random_state=0)
    return mixed[mixed.groupby("answer").cumcount() < per_recall].reset_index(drop=True)


def split(questions: pd.DataFrame, final_from: str = "2025-01-01"):
    """Older questions choose the best way. Newer ones, about other recalls, test it once."""
    newer = questions.received >= final_from
    choose, final = questions[~newer], questions[newer]
    final = final[~final.answer.isin(choose.answer)]
    return choose.reset_index(drop=True), final.reset_index(drop=True)


def load_questions(spark, catalog: str, documents: pd.DataFrame):
    complaints = spark.sql(QUERY.format(catalog=catalog)).toPandas()
    print(f"{len(complaints)} complaints name a recall")
    return split(make_questions(complaints, documents))


def sample_with(documents: pd.DataFrame, answers: pd.Series, size: int) -> pd.DataFrame:
    """The right recalls and enough others, drawn at random, to reach `size`."""
    right = documents.campaign.isin(answers)
    others = documents[~right].sample(size - right.sum(), random_state=0)
    return pd.concat([documents[right], others]).reset_index(drop=True)
