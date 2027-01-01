from pyspark import pipelines as dp

from recall_radar import summaries


@dp.materialized_view(
    name="gold.monthly_complaints",
    comment="Complaints received each month by vehicle and component group",
)
def monthly_complaints():
    return summaries.monthly_complaints(spark.read.table("silver.complaints"))  # noqa: F821


@dp.materialized_view(
    name="gold.first_recalls",
    comment="First recall date by vehicle and component group",
)
def first_recalls():
    return summaries.first_recalls(spark.read.table("silver.recalls"))  # noqa: F821


@dp.materialized_view(
    name="gold.warning_before_recall",
    comment="Complaints received before each first recall: the baseline for detection",
)
def warning_before_recall():
    return summaries.warning_before_recall(
        spark.read.table("gold.monthly_complaints"),  # noqa: F821
        spark.read.table("gold.first_recalls"),  # noqa: F821
    )


@dp.materialized_view(
    name="gold.vehicles_built",
    comment="Vehicles built so far, from the reports of the makers, under the names of drivers",
)
def vehicles_built():
    return summaries.vehicles_built(
        spark.read.table("silver.vehicles_built"),  # noqa: F821
        spark.read.table("silver.complaints"),  # noqa: F821
    )
