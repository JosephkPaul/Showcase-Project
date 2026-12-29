"""Silver to gold: the tables that dashboards and the detection model read."""

from pyspark.sql import DataFrame
from pyspark.sql import functions as F

VEHICLE_COMPONENT = ["make", "model", "model_year", "component_group"]


def monthly_complaints(complaints: DataFrame) -> DataFrame:
    """Complaints received each month for each vehicle and component group.

    One complaint can list several components in the same group. It is reduced to one row first, so
    it counts once, and so do its injuries.
    """
    per_complaint = (
        complaints.where("product_type = 'V'")
        .groupBy(*VEHICLE_COMPONENT, "complaint_id")
        .agg(
            F.min("received_date").alias("received_date"),
            F.max("crash").alias("crash"),
            F.max("fire").alias("fire"),
            F.max("injured").alias("injured"),
            F.max("deaths").alias("deaths"),
        )
    )
    return per_complaint.groupBy(
        *VEHICLE_COMPONENT, F.trunc("received_date", "month").alias("month")
    ).agg(
        F.count("*").alias("complaints"),
        F.count_if("crash").alias("crashes"),
        F.count_if("fire").alias("fires"),
        F.sum("injured").alias("injured"),
        F.sum("deaths").alias("deaths"),
    )


def first_recalls(recalls: DataFrame) -> DataFrame:
    """When each vehicle and component group was first recalled."""
    return (
        recalls.where("product_type = 'V'")
        .groupBy(*VEHICLE_COMPONENT)
        .agg(
            F.min("reported_date").alias("first_recall_date"),
            F.count_distinct("campaign").alias("campaigns"),
        )
    )


def warning_before_recall(monthly: DataFrame, first: DataFrame) -> DataFrame:
    """What drivers had already reported when each recall came.

    This is the simple baseline for the detection model: it only counts complaints. The month of the
    recall is left out, because complaints in it may have come after the announcement.
    """
    earlier = F.col("month") < F.trunc("first_recall_date", "month")
    return (
        first.where("model_year IS NOT NULL")
        .join(monthly, VEHICLE_COMPONENT, "left")
        .groupBy(*VEHICLE_COMPONENT, "first_recall_date")
        .agg(
            F.coalesce(F.sum(F.when(earlier, F.col("complaints"))), F.lit(0)).alias(
                "complaints_before"
            ),
            F.min(F.when(earlier, F.col("month"))).alias("first_complaint_month"),
        )
        .withColumn(
            "months_of_warning",
            F.months_between(F.trunc("first_recall_date", "month"), "first_complaint_month").cast(
                "int"
            ),
        )
    )
