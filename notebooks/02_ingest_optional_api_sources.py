# Databricks notebook source
# MAGIC %md
# MAGIC # 02 — Ingest Optional API Sources
# MAGIC Loads data from API sources that require (or benefit from) an API key:
# MAGIC 1. **Census API** — state population from the ACS 5-year estimates
# MAGIC 2. **NOAA CDO** — dataset catalog (requires a NOAA token)
# MAGIC
# MAGIC Both sources are optional and skip gracefully if credentials are absent or
# MAGIC the corresponding `run_*` flag is false.

# COMMAND ----------

# MAGIC %run ./00_config_and_helpers

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Census API — State Population

# COMMAND ----------

if not RUN_CENSUS:
    print("Census ingest SKIPPED (run_census=false)")
else:
    CENSUS_YEAR = "2022"
    CENSUS_BASE = f"https://api.census.gov/data/{CENSUS_YEAR}/acs/acs5"
    params = "get=NAME,B01003_001E&for=state:*"

    if CENSUS_API_KEY:
        census_url = f"{CENSUS_BASE}?{params}&key={CENSUS_API_KEY}"
        print(f"Calling Census API with key for ACS {CENSUS_YEAR}")
    else:
        census_url = f"{CENSUS_BASE}?{params}"
        print(f"WARNING: No Census API key — attempting keyless request (may be rate-limited)")

    try:
        resp = download_with_retry(census_url)
        raw_json = resp.json()
        save_raw_to_volume(resp.content, "census_state_population.json", "census")

        # Census returns a list-of-lists: first row is headers, rest are data
        headers = raw_json[0]  # e.g. ["NAME", "B01003_001E", "state"]
        data = raw_json[1:]

        import pandas as pd
        pdf = pd.DataFrame(data, columns=headers)

        # Rename to target schema
        rename_map = {
            "NAME": "state_name",
            "B01003_001E": "population_total",
            "state": "state_fips",
        }
        pdf = pdf.rename(columns=rename_map)
        pdf["dataset_year"] = int(CENSUS_YEAR)

        target_cols = ["state_name", "population_total", "state_fips", "dataset_year"]
        pdf = pdf[[c for c in target_cols if c in pdf.columns]]

        df_census = spark.createDataFrame(pdf)
        df_census = add_metadata_columns(
            df_census,
            source_url=CENSUS_BASE,
            source_file="census_state_population.json",
            source_system="census_acs5",
        )
        write_bronze_table(df_census, "bronze_census_state_population")

    except Exception as e:
        print(f"WARNING: Census API ingest failed — {e}")
        print("  Continuing without Census data.")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. NOAA CDO — Dataset Catalog

# COMMAND ----------

if not RUN_NOAA:
    print("NOAA ingest SKIPPED (run_noaa=false)")
elif not NOAA_TOKEN:
    print("NOAA ingest SKIPPED — no NOAA token provided")
    print("  Get a free token at: https://www.ncdc.noaa.gov/cdo-web/token")
else:
    NOAA_URL = "https://www.ncdc.noaa.gov/cdo-web/api/v2/datasets"
    print(f"Calling NOAA CDO datasets API: {NOAA_URL}")

    try:
        resp = download_with_retry(NOAA_URL, headers={"token": NOAA_TOKEN})
        raw = resp.json()
        save_raw_to_volume(resp.content, "noaa_datasets_catalog.json", "noaa")

        results = raw.get("results", raw if isinstance(raw, list) else [raw])

        import pandas as pd
        pdf = pd.json_normalize(results)
        df_noaa = spark.createDataFrame(pdf)
        df_noaa = normalize_columns(df_noaa)
        df_noaa = add_metadata_columns(
            df_noaa,
            source_url=NOAA_URL,
            source_file="noaa_datasets_catalog.json",
            source_system="noaa_cdo",
        )
        write_bronze_table(df_noaa, "bronze_noaa_datasets_catalog")

    except Exception as e:
        print(f"WARNING: NOAA CDO ingest failed — {e}")
        print("  Continuing without NOAA data.")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Summary

# COMMAND ----------

print("=" * 60)
print("02_ingest_optional_api_sources: complete")
print("=" * 60)
for t, required in [
    ("bronze_census_state_population", False),
    ("bronze_noaa_datasets_catalog", False),
]:
    try:
        cnt = spark.read.table(fq(t)).count()
        print(f"  {t}: {cnt:,} rows")
    except Exception:
        print(f"  {t}: not created (optional)")
