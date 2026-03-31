# Databricks notebook source
# MAGIC %md
# MAGIC # 03 — Process Bronze to Silver
# MAGIC Standardize, type-cast, deduplicate, and lightly clean bronze tables into
# MAGIC silver equivalents. Transformations are minimal and transparent — no analytics
# MAGIC marts are built here.

# COMMAND ----------

# MAGIC %run ./00_config_and_helpers

# COMMAND ----------

import pyspark.sql.functions as F
import pyspark.sql.types as T

def _table_exists(table_name: str) -> bool:
    """Check if a Delta table exists in the catalog (works on Spark Connect / serverless)."""
    try:
        return spark.catalog.tableExists(fq(table_name))
    except Exception:
        return False

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. silver_openbrewerydb_breweries
# MAGIC Deduplicate on `id`, trim strings, normalize blanks to null, and safely cast
# MAGIC latitude/longitude to DOUBLE.

# COMMAND ----------

if _table_exists("bronze_openbrewerydb_breweries"):
    df = spark.read.table(fq("bronze_openbrewerydb_breweries"))

    # Trim all string columns and convert empty strings to null
    for c in df.columns:
        if df.schema[c].dataType == T.StringType():
            df = df.withColumn(c, F.when(F.trim(F.col(c)) == "", None).otherwise(F.trim(F.col(c))))

    # Deduplicate on id (keep first occurrence)
    df = df.dropDuplicates(["id"])

    # Safe cast lat/lon to DOUBLE — invalid values become null
    df = (
        df
        .withColumn("latitude", F.col("latitude").cast("double"))
        .withColumn("longitude", F.col("longitude").cast("double"))
    )

    # Refresh metadata for silver lineage
    df = (
        df
        .withColumn("source_system", F.lit("openbrewerydb"))
        .withColumn("ingested_at", F.current_timestamp())
        .withColumn("load_date", F.current_date())
    )

    write_bronze_table(df, "silver_openbrewerydb_breweries")
else:
    print("SKIP: bronze_openbrewerydb_breweries does not exist")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. silver_ba_state_craft_stats
# MAGIC Cast numeric columns to appropriate types and add a normalized `state_key`
# MAGIC for downstream joins.

# COMMAND ----------

if _table_exists("bronze_ba_state_craft_stats"):
    df = spark.read.table(fq("bronze_ba_state_craft_stats"))

    # Trim state and build a join key
    df = df.withColumn("state", F.trim(F.col("state")))
    df = df.withColumn("state_key", F.upper(F.trim(F.col("state"))))

    # Cast numeric columns
    numeric_casts = {
        "craft_breweries": "bigint",
        "breweries_per_capita_21plus": "double",
        "economic_impact_million_usd": "double",
        "impact_per_capita_usd": "double",
        "production_barrels": "bigint",
        "gallons_per_21plus_adult": "double",
    }
    for col_name, col_type in numeric_casts.items():
        if col_name in df.columns:
            df = df.withColumn(col_name, F.col(col_name).cast(col_type))

    df = (
        df
        .withColumn("source_system", F.lit("brewers_association"))
        .withColumn("ingested_at", F.current_timestamp())
        .withColumn("load_date", F.current_date())
    )

    write_bronze_table(df, "silver_ba_state_craft_stats")
else:
    print("SKIP: bronze_ba_state_craft_stats does not exist")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. silver_ttb_beer_yearly
# MAGIC Preserve source-native TTB columns, normalize types where obvious (numeric
# MAGIC strings). Since TTB file layouts can evolve, we avoid imposing a rigid schema.

# COMMAND ----------

def _auto_cast_numeric_strings(df: DataFrame) -> DataFrame:
    """Try to cast obviously numeric string columns to DOUBLE."""
    for c in df.columns:
        if df.schema[c].dataType == T.StringType() and c not in (
            "source_url", "source_file", "source_system"
        ):
            sample = df.select(c).filter(F.col(c).isNotNull()).limit(20).collect()
            vals = [r[0] for r in sample]
            # Heuristic: if >50% of non-null samples look numeric, cast
            num_count = sum(1 for v in vals if v and re.match(r'^-?[\d,]+\.?\d*$', v.strip().replace(",", "")))
            if vals and num_count / max(len(vals), 1) > 0.5:
                cleaned = F.regexp_replace(F.col(c), ",", "")
                df = df.withColumn(c, cleaned.cast("double"))
    return df

if _table_exists("bronze_ttb_beer_yearly_raw"):
    df = spark.read.table(fq("bronze_ttb_beer_yearly_raw"))
    df = _auto_cast_numeric_strings(df)

    # Trim string columns
    for c in df.columns:
        if df.schema[c].dataType == T.StringType():
            df = df.withColumn(c, F.when(F.trim(F.col(c)) == "", None).otherwise(F.trim(F.col(c))))

    df = (
        df
        .withColumn("source_system", F.lit("ttb"))
        .withColumn("ingested_at", F.current_timestamp())
        .withColumn("load_date", F.current_date())
    )
    write_bronze_table(df, "silver_ttb_beer_yearly")
else:
    print("SKIP: bronze_ttb_beer_yearly_raw does not exist")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. silver_ttb_beer_monthly

# COMMAND ----------

if _table_exists("bronze_ttb_beer_monthly_raw"):
    df = spark.read.table(fq("bronze_ttb_beer_monthly_raw"))
    df = _auto_cast_numeric_strings(df)

    for c in df.columns:
        if df.schema[c].dataType == T.StringType():
            df = df.withColumn(c, F.when(F.trim(F.col(c)) == "", None).otherwise(F.trim(F.col(c))))

    df = (
        df
        .withColumn("source_system", F.lit("ttb"))
        .withColumn("ingested_at", F.current_timestamp())
        .withColumn("load_date", F.current_date())
    )
    write_bronze_table(df, "silver_ttb_beer_monthly")
else:
    print("SKIP: bronze_ttb_beer_monthly_raw does not exist")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. silver_census_state_population (optional)
# MAGIC Cast `population_total` to BIGINT, add a normalized `state_key` for joins.

# COMMAND ----------

if _table_exists("bronze_census_state_population"):
    df = spark.read.table(fq("bronze_census_state_population"))

    df = (
        df
        .withColumn("population_total", F.col("population_total").cast("bigint"))
        .withColumn("dataset_year", F.col("dataset_year").cast("int"))
        .withColumn("state_name", F.trim(F.col("state_name")))
        .withColumn("state_key", F.upper(F.trim(F.col("state_name"))))
    )

    df = (
        df
        .withColumn("source_system", F.lit("census_acs5"))
        .withColumn("ingested_at", F.current_timestamp())
        .withColumn("load_date", F.current_date())
    )
    write_bronze_table(df, "silver_census_state_population")
else:
    print("SKIP: bronze_census_state_population does not exist (optional)")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 6. silver_noaa_state_climate (optional)
# MAGIC Aggregate station-level GSOY records to state-level annual means for
# MAGIC TAVG, TMAX, TMIN, and PRCP.

# COMMAND ----------

if _table_exists("bronze_noaa_state_climate"):
    df = spark.read.table(fq("bronze_noaa_state_climate"))

    if "datatype" in df.columns and "value" in df.columns and "state_fips" in df.columns:
        df = df.withColumn("value", F.col("value").cast("double"))
        df = df.withColumn("year", F.year(F.col("date").cast("date")))

        pivoted = (
            df.groupBy("state_fips", "state_name", "year")
            .pivot("datatype", ["TAVG", "TMAX", "TMIN", "PRCP"])
            .agg(F.round(F.avg("value"), 2))
        )

        pivoted = (
            pivoted
            .withColumnRenamed("TAVG", "avg_temp_f")
            .withColumnRenamed("TMAX", "max_temp_f")
            .withColumnRenamed("TMIN", "min_temp_f")
            .withColumnRenamed("PRCP", "annual_precip_inches")
            .withColumn("state_key", F.upper(F.trim(F.col("state_name"))))
            .withColumn("source_system", F.lit("noaa_cdo_gsoy"))
            .withColumn("ingested_at", F.current_timestamp())
            .withColumn("load_date", F.current_date())
        )
        write_bronze_table(pivoted, "silver_noaa_state_climate")
    else:
        print("SKIP: bronze_noaa_state_climate missing expected columns (datatype, value, state_fips)")
else:
    print("SKIP: bronze_noaa_state_climate does not exist (optional)")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Summary

# COMMAND ----------

print("=" * 60)
print("03_process_to_silver: complete")
print("=" * 60)
silver_tables = [
    "silver_openbrewerydb_breweries",
    "silver_ba_state_craft_stats",
    "silver_ttb_beer_yearly",
    "silver_ttb_beer_monthly",
    "silver_census_state_population",
    "silver_noaa_state_climate",
]
for t in silver_tables:
    try:
        cnt = spark.read.table(fq(t)).count()
        print(f"  {t}: {cnt:,} rows")
    except Exception:
        print(f"  {t}: not created")
