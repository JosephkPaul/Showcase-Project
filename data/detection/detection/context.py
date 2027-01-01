"""What a person wants to know next to a warning. It does not change the order of the list.

As numbers for the model, they found no more recalls than before. See decision 29.
"""

import pandas as pd

from detection.history import CELL, VEHICLE, History


def with_vehicles_built(
    warnings: pd.DataFrame, history: History, built: pd.DataFrame
) -> pd.DataFrame:
    """Adds how many vehicles were built, and how many complaints would be usual.

    Usual is the average of all vehicles of the same model year: complaints about the same part in
    12 months, for 10,000 vehicles. Those that nobody complains about count too.
    """
    last_full_month = len(history.months) - 2
    cells = history.cells.assign(all=history.window("complaints", last_full_month, 12))
    complaints = cells.merge(built, on=VEHICLE).groupby(["model_year", "component_group"])["all"]
    vehicles = built.groupby("model_year").year_total.first()
    usual = (complaints.sum() * 10_000 / vehicles).rename("usual").reset_index()
    rows = warnings.merge(built[[*VEHICLE, "built", "built_until"]], on=VEHICLE, how="left")
    rows = rows.merge(usual, on=["model_year", "component_group"], how="left")
    rows["usual"] = rows.usual.where(rows.built.notna())
    return rows.astype({"built": "Int64"})


def with_open_investigation(warnings: pd.DataFrame, investigations: pd.DataFrame) -> pd.DataFrame:
    """Adds the newest investigation that the agency has not closed yet, for any year covered."""
    still_open = investigations[investigations.closed_date.isna()]
    years = warnings.drop(columns="model_year").explode("model_years")
    years = years.rename(columns={"model_years": "model_year"}).astype({"model_year": int})
    found = years.merge(still_open, on=CELL).sort_values("opened_date")
    found = found.drop_duplicates("place", keep="last").rename(
        columns={
            "number": "investigation",
            "opened_date": "investigation_opened",
            "subject": "investigation_subject",
        }
    )
    columns = ["place", "investigation", "investigation_opened", "investigation_subject"]
    rows = warnings.merge(found[columns], on="place", how="left")
    return rows.astype(object).where(rows.notna(), None).astype(warnings.dtypes.to_dict())
