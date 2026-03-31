# Databricks notebook source
# MAGIC %md
# MAGIC # 99 — Validate
# MAGIC Print row counts, schemas, and sample rows for every bronze and silver table.
# MAGIC Fail loudly if core tables are empty.

# COMMAND ----------

# MAGIC %run ./00_config_and_helpers

# COMMAND ----------

# MAGIC %md
# MAGIC ## Table Inventory

# COMMAND ----------

CORE_TABLES = [
    "bronze_openbrewerydb_breweries",
    "silver_openbrewerydb_breweries",
]

OPTIONAL_TABLES = [
    "bronze_ba_state_craft_stats",
    "bronze_ttb_beer_yearly_raw",
    "bronze_ttb_beer_monthly_raw",
    "bronze_ttb_beer_data_raw",
    "bronze_ttb_beer_national_report_raw",
    "bronze_census_state_population",
    "bronze_noaa_datasets_catalog",
    "bronze_noaa_state_climate",
    "silver_ba_state_craft_stats",
    "silver_ttb_beer_yearly",
    "silver_ttb_beer_monthly",
    "silver_census_state_population",
    "silver_noaa_state_climate",
    "gold_state_brewery_summary",
    "gold_brewery_type_by_state",
    "gold_climate_beer_correlation",
    "gold_national_production_trend",
]

ALL_TABLES = CORE_TABLES + OPTIONAL_TABLES

# COMMAND ----------

# MAGIC %md
# MAGIC ## Row Counts

# COMMAND ----------

results = {}
print(f"{'Table':<48} {'Rows':>10}  Status")
print("-" * 72)

for table_name in ALL_TABLES:
    full_name = fq(table_name)
    is_core = table_name in CORE_TABLES
    try:
        cnt = spark.read.table(full_name).count()
        results[table_name] = cnt
        status = "OK" if cnt > 0 else ("EMPTY — FAIL" if is_core else "EMPTY (optional)")
        print(f"  {table_name:<46} {cnt:>10,}  {status}")
    except Exception:
        results[table_name] = -1
        status = "MISSING — FAIL" if is_core else "MISSING (optional, ok)"
        print(f"  {table_name:<46} {'—':>10}  {status}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Schemas

# COMMAND ----------

for table_name in ALL_TABLES:
    if results.get(table_name, -1) >= 0:
        print(f"\n{'=' * 60}")
        print(f"Schema: {table_name}")
        print(f"{'=' * 60}")
        spark.read.table(fq(table_name)).printSchema()

# COMMAND ----------

# MAGIC %md
# MAGIC ## Sample Rows

# COMMAND ----------

for table_name in ALL_TABLES:
    if results.get(table_name, -1) > 0:
        print(f"\n{'=' * 60}")
        print(f"Sample: {table_name} (3 rows)")
        print(f"{'=' * 60}")
        display(spark.read.table(fq(table_name)).limit(3))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Assertions

# COMMAND ----------

failures = []
for table_name in CORE_TABLES:
    cnt = results.get(table_name, -1)
    if cnt <= 0:
        failures.append(table_name)

if failures:
    msg = f"VALIDATION FAILED — {len(failures)} core table(s) empty or missing: {failures}"
    print(msg)
    raise AssertionError(msg)
else:
    print("VALIDATION PASSED — all core tables have data")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Summary

# COMMAND ----------

total_bronze = sum(v for k, v in results.items() if k.startswith("bronze_") and v > 0)
total_silver = sum(v for k, v in results.items() if k.startswith("silver_") and v > 0)
print(f"Total bronze rows: {total_bronze:,}")
print(f"Total silver rows: {total_silver:,}")
print("99_validate: done")
