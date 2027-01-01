from pyspark import pipelines as dp
from pyspark.sql import functions as F

LANDING = spark.conf.get("landing")  # noqa: F821 - Databricks provides spark


def new_lines(dataset: str):
    """Auto Loader remembers which files it has read, so each file is loaded once."""
    return (
        spark.readStream.format("cloudFiles")  # noqa: F821
        .option("cloudFiles.format", "text")
        .option("lineSep", "\n")
        .option("recursiveFileLookup", "true")
        .load(f"{LANDING}/{dataset}")
        .select(
            "value",
            F.regexp_extract("_metadata.file_name", r"^(\w+)", 1).alias("snapshot"),
            F.col("_metadata.file_path").alias("source_file"),
            F.current_timestamp().alias("loaded_at"),
        )
    )


@dp.table(name="bronze.complaint_lines", comment="Complaint files, one row per line, unchanged")
def complaint_lines():
    return new_lines("complaints")


@dp.table(name="bronze.recall_lines", comment="Recall files, one row per line, unchanged")
def recall_lines():
    return new_lines("recalls")


@dp.table(name="bronze.investigation_lines", comment="Investigation files, one row per line")
def investigation_lines():
    return new_lines("investigations")


@dp.table(name="bronze.vehicle_lines", comment="What the makers reported, one row per line")
def vehicle_lines():
    return new_lines("vehicles_built")
