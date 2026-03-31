# Databricks notebook source
# MAGIC %md
# MAGIC # 02b — Ingest NOAA State Climate Data
# MAGIC Pull actual temperature and precipitation observations from the NOAA CDO API v2
# MAGIC (Global Summary of the Year — GSOY) for all US states.  Requires `NOAA_TOKEN`.

# COMMAND ----------

# MAGIC %run ./00_config_and_helpers

# COMMAND ----------

# MAGIC %md
# MAGIC ## State FIPS Lookup

# COMMAND ----------

STATE_FIPS = {
    "01": "Alabama", "02": "Alaska", "04": "Arizona", "05": "Arkansas",
    "06": "California", "08": "Colorado", "09": "Connecticut", "10": "Delaware",
    "11": "District of Columbia", "12": "Florida", "13": "Georgia", "15": "Hawaii",
    "16": "Idaho", "17": "Illinois", "18": "Indiana", "19": "Iowa",
    "20": "Kansas", "21": "Kentucky", "22": "Louisiana", "23": "Maine",
    "24": "Maryland", "25": "Massachusetts", "26": "Michigan", "27": "Minnesota",
    "28": "Mississippi", "29": "Missouri", "30": "Montana", "31": "Nebraska",
    "32": "Nevada", "33": "New Hampshire", "34": "New Jersey", "35": "New Mexico",
    "36": "New York", "37": "North Carolina", "38": "North Dakota", "39": "Ohio",
    "40": "Oklahoma", "41": "Oregon", "42": "Pennsylvania", "44": "Rhode Island",
    "45": "South Carolina", "46": "South Dakota", "47": "Tennessee", "48": "Texas",
    "49": "Utah", "50": "Vermont", "51": "Virginia", "53": "Washington",
    "54": "West Virginia", "55": "Wisconsin", "56": "Wyoming",
}

# COMMAND ----------

# MAGIC %md
# MAGIC ## Pull GSOY Climate Data
# MAGIC Query the CDO API for each state FIPS code.  The API returns station-level
# MAGIC annual observations which we aggregate to state means in the silver layer.

# COMMAND ----------

if not RUN_NOAA:
    print("NOAA climate ingest SKIPPED (run_noaa=false)")
    dbutils.notebook.exit("skipped")  # noqa: F821

if not NOAA_TOKEN:
    print("NOAA climate ingest SKIPPED — no NOAA token")
    print("  Get a free token at: https://www.ncdc.noaa.gov/cdo-web/token")
    dbutils.notebook.exit("skipped")  # noqa: F821

# COMMAND ----------

import pandas as pd

CDO_BASE = "https://www.ncei.noaa.gov/cdo-web/api/v2/data"
DATA_TYPES = "TAVG,TMAX,TMIN,PRCP"
START_DATE = "2018-01-01"
END_DATE = "2023-12-31"
CDO_HEADERS = {"token": NOAA_TOKEN}

all_records = []
errors = []

for fips, state_name in sorted(STATE_FIPS.items()):
    url = (
        f"{CDO_BASE}?datasetid=GSOY&datatypeid={DATA_TYPES}"
        f"&locationid=FIPS:{fips}&startdate={START_DATE}&enddate={END_DATE}"
        f"&units=standard&limit=1000"
    )
    try:
        resp = download_with_retry(url, headers=CDO_HEADERS, timeout=30)
        data = resp.json()
        results = data.get("results", [])
        for r in results:
            r["state_fips"] = fips
            r["state_name"] = state_name
        all_records.extend(results)
        print(f"  {state_name} (FIPS:{fips}): {len(results)} records")
        time.sleep(0.25)
    except Exception as e:
        errors.append(f"{state_name}: {e}")
        print(f"  {state_name} (FIPS:{fips}): FAILED — {e}")

print(f"\nTotal records: {len(all_records):,}")
if errors:
    print(f"Errors ({len(errors)}): {errors[:5]}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Write Bronze Table

# COMMAND ----------

if all_records:
    save_raw_to_volume(
        json.dumps(all_records).encode(),
        "noaa_state_climate_gsoy.json", "noaa"
    )
    pdf = pd.json_normalize(all_records)
    df_climate = spark.createDataFrame(pdf)
    df_climate = normalize_columns(df_climate)
    df_climate = add_metadata_columns(
        df_climate,
        source_url=CDO_BASE,
        source_file="noaa_state_climate_gsoy.json",
        source_system="noaa_cdo_gsoy",
    )
    write_bronze_table(df_climate, "bronze_noaa_state_climate")
else:
    print("WARNING: No NOAA climate records retrieved — table not created")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Summary

# COMMAND ----------

print("=" * 60)
print("02b_ingest_noaa_climate: complete")
print("=" * 60)
try:
    cnt = spark.read.table(fq("bronze_noaa_state_climate")).count()
    print(f"  bronze_noaa_state_climate: {cnt:,} rows")
except Exception:
    print("  bronze_noaa_state_climate: not created")
