# Databricks notebook source
# MAGIC %md
# MAGIC # 04 — Build Gold Views
# MAGIC Join silver tables into analytics-ready gold tables for the dashboard and Genie.
# MAGIC Uses Databricks AI SQL functions (`ai_classify`, `ai_query`) to enrich with insights.

# COMMAND ----------

# MAGIC %run ./00_config_and_helpers

# COMMAND ----------

import pyspark.sql.functions as F

def _table_exists(table_name: str) -> bool:
    try:
        return spark.catalog.tableExists(fq(table_name))
    except Exception:
        return False

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. gold_brewery_type_by_state
# MAGIC Brewery type distribution per state from Open Brewery DB.

# COMMAND ----------

if _table_exists("silver_openbrewerydb_breweries"):
    df = spark.read.table(fq("silver_openbrewerydb_breweries"))

    state_col = "state_province" if "state_province" in df.columns else "state"
    df_typed = (
        df.filter(F.col(state_col).isNotNull() & F.col("brewery_type").isNotNull())
        .withColumn("state_key", F.upper(F.trim(F.col(state_col))))
        .withColumn("state_name", F.initcap(F.trim(F.col(state_col))))
        .groupBy("state_key", "state_name", "brewery_type")
        .agg(F.count("*").alias("count"))
    )

    from pyspark.sql.window import Window
    w = Window.partitionBy("state_key")
    df_typed = df_typed.withColumn("state_total", F.sum("count").over(w))
    df_typed = df_typed.withColumn("pct_of_state_total", F.round(F.col("count") / F.col("state_total") * 100, 1))
    df_typed = df_typed.drop("state_total")

    write_bronze_table(df_typed, "gold_brewery_type_by_state")
else:
    print("SKIP: silver_openbrewerydb_breweries not found")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. gold_state_brewery_summary
# MAGIC One row per state joining brewery counts, BA craft stats, Census population,
# MAGIC and NOAA climate data.  Includes computed per-capita metrics.

# COMMAND ----------

if _table_exists("silver_openbrewerydb_breweries"):
    df_brew = spark.read.table(fq("silver_openbrewerydb_breweries"))
    state_col = "state_province" if "state_province" in df_brew.columns else "state"

    df_counts = (
        df_brew
        .filter(F.col(state_col).isNotNull())
        .withColumn("state_key", F.upper(F.trim(F.col(state_col))))
        .groupBy("state_key")
        .agg(
            F.count("*").alias("brewery_count"),
            F.countDistinct("brewery_type").alias("type_variety"),
        )
    )

    result = df_counts

    if _table_exists("silver_ba_state_craft_stats"):
        df_ba = spark.read.table(fq("silver_ba_state_craft_stats")).select(
            "state_key", "state",
            "craft_breweries", "economic_impact_million_usd",
            "production_barrels", "gallons_per_21plus_adult",
        ).withColumnRenamed("state", "state_name_ba")
        result = result.join(df_ba, "state_key", "left")

    if _table_exists("silver_census_state_population"):
        df_pop = spark.read.table(fq("silver_census_state_population")).select(
            "state_key", "state_name", "population_total", "state_fips",
        )
        result = result.join(df_pop, "state_key", "left")

    if _table_exists("silver_noaa_state_climate"):
        df_clim = (
            spark.read.table(fq("silver_noaa_state_climate"))
            .groupBy("state_key")
            .agg(
                F.round(F.avg("avg_temp_f"), 1).alias("avg_temp_f"),
                F.round(F.avg("max_temp_f"), 1).alias("max_temp_f"),
                F.round(F.avg("min_temp_f"), 1).alias("min_temp_f"),
                F.round(F.avg("annual_precip_inches"), 2).alias("annual_precip_inches"),
            )
        )
        result = result.join(df_clim, "state_key", "left")

    coalesce_parts = []
    if "state_name" in result.columns:
        coalesce_parts.append(F.col("state_name"))
    if "state_name_ba" in result.columns:
        coalesce_parts.append(F.col("state_name_ba"))
    coalesce_parts.append(F.initcap(F.col("state_key")))
    result = result.withColumn("state_name", F.coalesce(*coalesce_parts))
    for drop_col in ["state_name_ba"]:
        if drop_col in result.columns:
            result = result.drop(drop_col)

    has_pop = "population_total" in result.columns
    has_prod = "production_barrels" in result.columns
    has_econ = "economic_impact_million_usd" in result.columns

    if has_pop:
        result = result.withColumn(
            "breweries_per_100k",
            F.when(
                F.col("population_total").isNotNull() & (F.col("population_total") > 0),
                F.round(F.col("brewery_count") / F.col("population_total") * 100000, 2)
            )
        )
    if has_pop and has_prod:
        result = result.withColumn(
            "production_per_capita",
            F.when(
                F.col("population_total").isNotNull() & (F.col("population_total") > 0) & F.col("production_barrels").isNotNull(),
                F.round(F.col("production_barrels").cast("double") / F.col("population_total"), 4)
            )
        )
    if has_pop and has_econ:
        result = result.withColumn(
            "economic_impact_per_capita",
            F.when(
                F.col("population_total").isNotNull() & (F.col("population_total") > 0) & F.col("economic_impact_million_usd").isNotNull(),
                F.round(F.col("economic_impact_million_usd") * 1000000 / F.col("population_total"), 2)
            )
        )

    write_bronze_table(result, "gold_state_brewery_summary")
else:
    print("SKIP: silver_openbrewerydb_breweries not found — cannot build gold_state_brewery_summary")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. AI-Enriched Columns
# MAGIC Use Databricks AI SQL functions to classify states and generate insights.
# MAGIC These run as SQL against the gold table we just created.

# COMMAND ----------

if _table_exists("gold_state_brewery_summary"):
    df_gold = spark.read.table(fq("gold_state_brewery_summary"))
    gold_cols = df_gold.columns

    desc_parts = ["'State: ', coalesce(state_name, state_key)"]
    if "brewery_count" in gold_cols:
        desc_parts.append("', breweries: ', coalesce(cast(brewery_count as string), '?')")
    if "breweries_per_100k" in gold_cols:
        desc_parts.append("', per 100k: ', coalesce(cast(breweries_per_100k as string), '?')")
    if "economic_impact_million_usd" in gold_cols:
        desc_parts.append("', impact $M: ', coalesce(cast(round(economic_impact_million_usd,0) as string), '?')")
    if "avg_temp_f" in gold_cols:
        desc_parts.append("coalesce(concat(', temp ', cast(avg_temp_f as string), 'F'), '')")
    concat_expr = "concat(" + ", ".join(desc_parts) + ")"

    try:
        spark.sql(f"""
            CREATE OR REPLACE TABLE {fq('gold_state_brewery_summary')} AS
            SELECT *,
                ai_classify(
                    {concat_expr},
                    ARRAY('Craft Beer Leader', 'Growing Market', 'Emerging Scene', 'Untapped Potential')
                ) AS beer_tier,
                ai_query(
                    'databricks-meta-llama-3-3-70b-instruct',
                    concat('In one concise sentence (max 25 words), describe this US state craft beer scene: ', {concat_expr})
                ) AS ai_insight
            FROM {fq('gold_state_brewery_summary')}
        """)
        print("AI columns (beer_tier, ai_insight) added to gold_state_brewery_summary")
    except Exception as e:
        print(f"WARNING: AI SQL enrichment failed — {e}")
        print("  This is expected if AI functions are not enabled on this workspace.")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. gold_climate_beer_correlation
# MAGIC Pre-joined scatter-plot-ready table for the Climate & Beer dashboard page.

# COMMAND ----------

if _table_exists("gold_state_brewery_summary"):
    df = spark.read.table(fq("gold_state_brewery_summary"))

    corr_cols = [
        "state_key", "state_name", "brewery_count", "breweries_per_100k",
        "population_total", "economic_impact_million_usd", "economic_impact_per_capita",
        "production_barrels", "production_per_capita", "gallons_per_21plus_adult",
        "avg_temp_f", "max_temp_f", "min_temp_f", "annual_precip_inches",
    ]
    available = [c for c in corr_cols if c in df.columns]
    df_corr = df.select(*available).filter(F.col("avg_temp_f").isNotNull())

    if df_corr.count() > 0:
        write_bronze_table(df_corr, "gold_climate_beer_correlation")
    else:
        print("WARNING: No states with climate data — gold_climate_beer_correlation not created")
else:
    print("SKIP: gold_state_brewery_summary not found")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. gold_national_production_trend
# MAGIC Reshape TTB yearly data for time series charting.

# COMMAND ----------

if _table_exists("silver_ttb_beer_yearly"):
    df = spark.read.table(fq("silver_ttb_beer_yearly"))
    meta_cols = {"source_url", "source_file", "source_system", "ingested_at", "load_date"}
    data_cols = [c for c in df.columns if c not in meta_cols]
    df_trend = df.select(*data_cols)
    write_bronze_table(df_trend, "gold_national_production_trend")
else:
    print("SKIP: silver_ttb_beer_yearly not found — gold_national_production_trend not created")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Summary

# COMMAND ----------

print("=" * 60)
print("04_build_gold_views: complete")
print("=" * 60)
gold_tables = [
    "gold_state_brewery_summary",
    "gold_brewery_type_by_state",
    "gold_climate_beer_correlation",
    "gold_national_production_trend",
]
for t in gold_tables:
    try:
        cnt = spark.read.table(fq(t)).count()
        print(f"  {t}: {cnt:,} rows")
    except Exception:
        print(f"  {t}: not created")
