"""Silver to gold: the tables that dashboards and the detection model read."""

from pyspark.sql import Column, DataFrame
from pyspark.sql import functions as F

from recall_radar import layouts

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

    This is the simple baseline for the detection model: it only counts complaints. The month of
    the recall is left out, because complaints in it may have come after the announcement. Recalls
    need a full year of complaint data before them, or "no complaints" could just mean "no data".
    """
    earlier = F.col("month") < F.trunc("first_recall_date", "month")
    enough_data = monthly.agg(F.add_months(F.min("month"), 12).alias("enough_data_from"))
    return (
        first.where("model_year IS NOT NULL")
        .crossJoin(enough_data)
        .where("first_recall_date >= enough_data_from")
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


def one_spelling(name: str) -> Column:
    """CR-V and CRV, TOWN & COUNTRY and TOWN AND COUNTRY, NEW TIGUAN and TIGUAN."""
    text = F.regexp_replace(F.replace(F.upper(name), F.lit("&"), F.lit(" AND ")), "[^A-Z0-9 ]", "")
    return F.trim(F.regexp_replace(F.regexp_replace(text, " +", " "), "^ ?(NEW|THE) ", ""))


def most_complete(reports: DataFrame, *of: str) -> DataFrame:
    """A number of built vehicles can only grow, so the largest report is the most complete one.

    The newest one sometimes leaves versions out. And a maker that changed its name has an old last
    report, which repeats the same vehicles.
    """
    return (
        reports.groupBy(*of, "model_year", "built_until")
        .agg(F.sum("built").alias("built"))
        .groupBy(*of, "model_year")
        .agg(F.max(F.struct("built", "built_until")).alias("most"))
        .select(*of, "model_year", "most.built", "most.built_until")
        .where("built > 0")
    )


def vehicles_built(reports: DataFrame, complaints: DataFrame) -> DataFrame:
    """How many vehicles were built, under the names that drivers use.

    A maker writes GRAND CHEROKEE L 4X4 where a driver writes GRAND CHEROKEE L. So the longest
    beginning of the maker's name decides that some driver has used. Most drivers of a hybrid leave
    this word out. So CR-V stands for all of them, and CR-V HYBRID only for the hybrids.

    `year_total` counts every vehicle of the model year once, no matter who knows its name.
    """
    makes = F.create_map(*(F.lit(x) for pair in layouts.SHARED_MAKE.items() for x in pair))
    drivers = (
        complaints.where("product_type = 'V'")
        .select("make", "model")
        .distinct()
        .withColumn("maker", F.coalesce(makes[F.col("make")], "make"))
        .withColumn("name", one_spelling("model"))
    )
    reports = reports.withColumnRenamed("make", "maker")
    words = F.array_remove(F.split(one_spelling("model"), " "), "HYBRID")
    beginnings = F.transform(
        F.sequence(F.lit(1), F.size(words)), lambda n: F.array_join(F.slice(words, 1, n), " ")
    )

    def longest_known(ending: str) -> DataFrame:
        return (
            reports.select("maker", "model", "hybrid")
            .distinct()
            .withColumn("name", F.explode(beginnings))
            .withColumn("name", F.concat("name", F.lit(ending)))
            .join(drivers.select("maker", "name").distinct(), ["maker", "name"])
            .groupBy("maker", "model", "hybrid")
            .agg(F.max_by("name", F.length("name")).alias("name"))
        )

    plain = longest_known("")
    # A plug-in that drivers call NIRO PLUG IN is not counted again as a NIRO HYBRID.
    hybrids = (
        longest_known(" HYBRID")
        .where("hybrid")
        .join(plain.withColumnRenamed("name", "plain"), ["maker", "model", "hybrid"], "left")
        .where("plain IS NULL OR startswith(name, plain)")
        .drop("plain")
    )
    names = plain.union(hybrids)
    built = most_complete(reports.join(names, ["maker", "model", "hybrid"]), "maker", "name")
    everything = most_complete(reports, "maker")
    year_total = everything.groupBy("model_year").agg(F.sum("built").alias("year_total"))
    return (
        drivers.join(built, ["maker", "name"])
        .join(year_total, "model_year")
        .select("make", "model", "model_year", "built", "built_until", "year_total")
    )
