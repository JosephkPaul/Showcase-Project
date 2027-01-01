"""Bronze to silver: turns raw lines into clean records.

These are plain functions from one DataFrame to another, so they can be tested without Databricks.
"""

from pyspark.sql import Column, DataFrame
from pyspark.sql import functions as F

from recall_radar import layouts


def split_columns(lines: DataFrame, names: list[str]) -> DataFrame:
    """Gives each tab-separated value its name. Blank values become null."""
    values = F.split("value", "\t", -1)
    named = [F.nullif(F.trim(F.get(values, i)), F.lit("")).alias(n) for i, n in enumerate(names)]
    return lines.select("value", "snapshot", F.size(values).alias("column_count"), *named)


def to_date(name: str) -> Column:
    """An impossible date becomes null instead of stopping the pipeline."""
    return F.try_to_timestamp(F.col(name), F.lit("yyyyMMdd")).cast("date")


def to_int(name: str) -> Column:
    return F.col(name).try_cast("int")


def to_flag(name: str) -> Column:
    return F.coalesce(F.upper(name).isin("Y", "YES"), F.lit(False))


def model_year() -> Column:
    """NHTSA writes 9999 when the model year is unknown."""
    return F.when(to_int("YEARTXT") != 9999, to_int("YEARTXT"))


def component_group(name: str) -> Column:
    """'SERVICE BRAKES, HYDRAULIC:PEDALS' becomes 'SERVICE BRAKES'."""
    group = F.trim(F.split(F.upper(name), ":")[0])
    shared = F.create_map(*(F.lit(x) for pair in layouts.SHARED_COMPONENT.items() for x in pair))
    return F.coalesce(shared[group], group)


def key(*names: str) -> Column:
    return F.sha2(F.concat_ws("|", *(F.coalesce(F.upper(n), F.lit("")) for n in names)), 256)


def first_problem(rules: dict[str, Column]) -> Column:
    """The name of the first broken rule, or null if the row is fine."""
    broken = [F.when(~F.coalesce(ok, F.lit(False)), F.lit(name)) for name, ok in rules.items()]
    return F.coalesce(*broken)


def check_complaints(lines: DataFrame) -> DataFrame:
    rows = split_columns(lines, layouts.COMPLAINTS)
    return rows.withColumn(
        "problem",
        first_problem(
            {
                "too few columns": F.col("column_count") >= len(layouts.COMPLAINTS),
                "no complaint number": F.col("ODINO").isNotNull(),
                "no valid received date": to_date("LDATE").isNotNull(),
                "no component": F.col("COMPDESC").isNotNull(),
            }
        ),
    )


def clean_complaints(checked: DataFrame) -> DataFrame:
    """One row for each complaint, product and component.

    Personal details (city, vehicle number, dealer contacts) are left behind on purpose.
    """
    return checked.where("problem IS NULL").select(
        # CMPLID is not used as the key, because NHTSA can change it between files.
        key("ODINO", "PROD_TYPE", "MAKETXT", "MODELTXT", "YEARTXT", "COMPDESC").alias("record_key"),
        F.col("ODINO").alias("complaint_id"),
        F.col("CMPLID").alias("source_row_id"),
        F.col("PROD_TYPE").alias("product_type"),
        F.upper("MAKETXT").alias("make"),
        F.upper("MODELTXT").alias("model"),
        model_year().alias("model_year"),
        F.upper("COMPDESC").alias("component"),
        component_group("COMPDESC").alias("component_group"),
        to_date("FAILDATE").alias("incident_date"),
        to_date("LDATE").alias("received_date"),
        to_date("DATEA").alias("added_date"),
        F.col("STATE").alias("state"),
        to_int("MILES").alias("miles"),
        to_flag("CRASH").alias("crash"),
        to_flag("FIRE").alias("fire"),
        F.coalesce(to_int("INJURED"), F.lit(0)).alias("injured"),
        F.coalesce(to_int("DEATHS"), F.lit(0)).alias("deaths"),
        F.col("CDESCR").alias("description"),
        F.col("snapshot"),
    )


def check_recalls(lines: DataFrame) -> DataFrame:
    rows = split_columns(lines, layouts.RECALLS)
    return rows.withColumn(
        "problem",
        first_problem(
            {
                "too few columns": F.col("column_count") >= len(layouts.RECALLS),
                "no campaign number": F.col("CAMPNO").isNotNull(),
                "no valid report date": to_date("RCDATE").isNotNull(),
                "no component": F.col("COMPNAME").isNotNull(),
            }
        ),
    )


def clean_recalls(checked: DataFrame) -> DataFrame:
    """One row for each recall campaign, product and component.

    NHTSA repeats a row for every part number, tire size and production period. Those are merged.
    """
    return checked.where("problem IS NULL").select(
        key("CAMPNO", "RCLTYPECD", "MAKETXT", "MODELTXT", "YEARTXT", "COMPNAME").alias(
            "record_key"
        ),
        F.col("CAMPNO").alias("campaign"),
        F.col("RECORD_ID").alias("source_row_id"),
        F.col("RCLTYPECD").alias("product_type"),
        F.upper("MAKETXT").alias("make"),
        F.upper("MODELTXT").alias("model"),
        model_year().alias("model_year"),
        F.upper("COMPNAME").alias("component"),
        component_group("COMPNAME").alias("component_group"),
        to_date("RCDATE").alias("reported_date"),
        to_int("POTAFF").alias("vehicles_affected"),
        to_flag("DO_NOT_DRIVE").alias("do_not_drive"),
        to_flag("PARK_OUTSIDE").alias("park_outside"),
        F.col("DESC_DEFECT").alias("defect"),
        F.col("CONEQUENCE_DEFECT").alias("consequence"),
        F.col("CORRECTIVE_ACTION").alias("remedy"),
        F.col("snapshot"),
    )


def check_investigations(lines: DataFrame) -> DataFrame:
    rows = split_columns(lines, layouts.INVESTIGATIONS)
    return rows.withColumn(
        "problem",
        first_problem(
            {
                "too few columns": F.col("column_count") >= len(layouts.INVESTIGATIONS),
                "no investigation number": F.col("ACTION").isNotNull(),
                "no valid opening date": to_date("ODATE").isNotNull(),
                "no component": F.col("COMPNAME").isNotNull(),
            }
        ),
    )


def clean_investigations(checked: DataFrame) -> DataFrame:
    """One row for each investigation of the agency, product and component."""
    return checked.where("problem IS NULL").select(
        key("ACTION", "MAKETXT", "MODELTXT", "YEARTXT", "COMPNAME").alias("record_key"),
        F.col("ACTION").alias("number"),
        # These rows have no number of their own.
        F.sha2("value", 256).alias("source_row_id"),
        F.upper("MAKETXT").alias("make"),
        F.upper("MODELTXT").alias("model"),
        model_year().alias("model_year"),
        F.upper("COMPNAME").alias("component"),
        component_group("COMPNAME").alias("component_group"),
        to_date("ODATE").alias("opened_date"),
        # Empty while the agency is still working on it.
        to_date("CDATE").alias("closed_date"),
        F.col("CAMPNO").alias("campaign"),
        F.col("SUBJECT").alias("subject"),
        F.col("SUMMARY").alias("summary"),
        F.col("snapshot"),
    )


def check_vehicles_built(lines: DataFrame) -> DataFrame:
    rows = split_columns(lines, layouts.VEHICLES_BUILT)
    return rows.withColumn(
        "problem",
        first_problem(
            {
                "too few columns": F.col("column_count") >= len(layouts.VEHICLES_BUILT),
                "no make or model": F.col("MAKE").isNotNull() & F.col("MODEL").isNotNull(),
                "no model year": to_int("MODEL_YEAR").isNotNull(),
                "no number": to_int("BUILT").isNotNull(),
            }
        ),
    )


def clean_vehicles_built(checked: DataFrame) -> DataFrame:
    """One row for each line in the reports of the makers."""
    makes = F.create_map(*(F.lit(x) for pair in layouts.SHARED_MAKE.items() for x in pair))
    return checked.where("problem IS NULL").select(
        key(*(name for name in layouts.VEHICLES_BUILT if name != "BUILT")).alias("record_key"),
        F.sha2("value", 256).alias("source_row_id"),
        F.col("MANUFACTURER").alias("manufacturer"),
        F.coalesce(makes[F.upper("MAKE")], F.upper("MAKE")).alias("make"),
        F.upper("MODEL").alias("model"),
        to_int("MODEL_YEAR").alias("model_year"),
        (F.upper("FUEL").isin("HEV", "PHV") | F.upper("MODEL").contains("HYBRID")).alias("hybrid"),
        to_int("BUILT").alias("built"),
        # The report counts everything until the last day of its quarter.
        F.last_day(F.make_date(to_int("YEAR"), to_int("QUARTER") * 3, F.lit(1))).alias(
            "built_until"
        ),
        F.col("snapshot"),
    )
