from pyspark import pipelines as dp
from pyspark.sql import functions as F

from recall_radar import cleaning


@dp.temporary_view()
def checked_complaints():
    return cleaning.check_complaints(spark.readStream.table("bronze.complaint_lines"))  # noqa: F821


@dp.temporary_view()
def checked_recalls():
    return cleaning.check_recalls(spark.readStream.table("bronze.recall_lines"))  # noqa: F821


@dp.temporary_view()
def checked_investigations():
    return cleaning.check_investigations(spark.readStream.table("bronze.investigation_lines"))  # noqa: F821


@dp.temporary_view()
def checked_vehicles_built():
    return cleaning.check_vehicles_built(spark.readStream.table("bronze.vehicle_lines"))  # noqa: F821


@dp.temporary_view()
@dp.expect("received after the incident", "incident_date IS NULL OR incident_date <= received_date")
@dp.expect("known model year", "model_year IS NOT NULL")
def clean_complaints():
    return cleaning.clean_complaints(spark.readStream.table("checked_complaints"))  # noqa: F821


@dp.temporary_view()
def clean_recalls():
    return cleaning.clean_recalls(spark.readStream.table("checked_recalls"))  # noqa: F821


@dp.temporary_view()
def clean_investigations():
    return cleaning.clean_investigations(spark.readStream.table("checked_investigations"))  # noqa: F821


@dp.temporary_view()
def clean_vehicles_built():
    return cleaning.clean_vehicles_built(spark.readStream.table("checked_vehicles_built"))  # noqa: F821


# Every file repeats earlier records. Each record is kept once, in its newest version.
for table in ("complaints", "recalls", "investigations", "vehicles_built"):
    dp.create_streaming_table(f"silver.{table}")
    dp.create_auto_cdc_flow(
        target=f"silver.{table}",
        source=f"clean_{table}",
        keys=["record_key"],
        sequence_by=F.struct("snapshot", "source_row_id"),
        stored_as_scd_type=1,
    )


def rejected(view: str):
    return (
        spark.readStream.table(view)  # noqa: F821
        .where("problem IS NOT NULL")
        .select("problem", "column_count", "snapshot", "value")
    )


# These rows can contain personal details, so they stay in bronze with the raw lines.
@dp.table(name="bronze.rejected_complaints", comment="Complaint lines that broke a rule, and why")
def rejected_complaints():
    return rejected("checked_complaints")


@dp.table(name="bronze.rejected_recalls", comment="Recall lines that broke a rule, and why")
def rejected_recalls():
    return rejected("checked_recalls")


@dp.table(name="bronze.rejected_investigations", comment="The same for investigations")
def rejected_investigations():
    return rejected("checked_investigations")


@dp.table(name="bronze.rejected_vehicles_built", comment="The same for vehicles built")
def rejected_vehicles_built():
    return rejected("checked_vehicles_built")
