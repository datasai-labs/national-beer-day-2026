# Databricks notebook source
# MAGIC %md
# MAGIC # 00 — Config & Helpers
# MAGIC Shared configuration resolution, schema/volume setup, and utility functions.
# MAGIC All other notebooks `%run` this file first.

# COMMAND ----------

# MAGIC %md
# MAGIC ## Configuration
# MAGIC Resolve from widget parameters (set by bundle `base_parameters`) with
# MAGIC environment-variable fallback for local/ad-hoc runs.

# COMMAND ----------

import os, re, time, json, pathlib
from datetime import date, datetime
from typing import Optional

def _resolve(widget_name: str, default: str = "") -> str:
    """Read config: try widget (set by job base_parameters), then env var, then default."""
    try:
        val = dbutils.widgets.get(widget_name)  # noqa: F821
        if val:
            return val
    except Exception:
        pass
    return os.environ.get(widget_name, "") or os.environ.get(f"BUNDLE_VAR_{widget_name}", "") or default

# Non-secret widgets — safe for interactive UI
try:
    dbutils.widgets.text("catalog", "main", "Catalog")  # noqa: F821
    dbutils.widgets.text("schema", "beer_demo", "Schema")  # noqa: F821
    dbutils.widgets.text("volume", "raw_landing", "Volume")  # noqa: F821
    dbutils.widgets.text("run_census", "true", "Run Census?")  # noqa: F821
    dbutils.widgets.text("run_noaa", "true", "Run NOAA?")  # noqa: F821
    dbutils.widgets.text("openbrewery_snapshot_url",  # noqa: F821
        "https://raw.githubusercontent.com/openbrewerydb/openbrewerydb/master/breweries.csv",
        "Open Brewery DB snapshot URL")
except Exception:
    pass

CATALOG = _resolve("catalog", "main")
SCHEMA  = _resolve("schema", "beer_demo")
VOLUME  = _resolve("volume", "raw_landing")

RUN_CENSUS = _resolve("run_census", "true").strip().lower() == "true"
RUN_NOAA   = _resolve("run_noaa", "true").strip().lower() == "true"

OPENBREWERY_SNAPSHOT_URL = _resolve(
    "openbrewery_snapshot_url",
    "https://raw.githubusercontent.com/openbrewerydb/openbrewerydb/master/breweries.csv",
)

# Secret keys — prefer env vars so they never need to appear in widget UI
CENSUS_API_KEY   = os.environ.get("census_api_key", "") or os.environ.get("BUNDLE_VAR_census_api_key", "") or _resolve("census_api_key")
NOAA_TOKEN       = os.environ.get("noaa_token", "") or os.environ.get("BUNDLE_VAR_noaa_token", "") or _resolve("noaa_token")
API_DATA_GOV_KEY = os.environ.get("api_data_gov_key", "") or os.environ.get("BUNDLE_VAR_api_data_gov_key", "") or _resolve("api_data_gov_key")

def fq(table: str) -> str:
    """Fully-qualified table name."""
    return f"{CATALOG}.{SCHEMA}.{table}"

VOLUME_PATH = f"/Volumes/{CATALOG}/{SCHEMA}/{VOLUME}"

print(f"Config: catalog={CATALOG}, schema={SCHEMA}, volume={VOLUME}")
print(f"  volume_path = {VOLUME_PATH}")
print(f"  run_census={RUN_CENSUS}, run_noaa={RUN_NOAA}")
print(f"  census_key={'set' if CENSUS_API_KEY else 'NOT set'}, noaa_token={'set' if NOAA_TOKEN else 'NOT set'}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Schema & Volume Setup

# COMMAND ----------

spark.sql(f"USE CATALOG {CATALOG}")
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {CATALOG}.{SCHEMA}")
spark.sql(f"CREATE VOLUME IF NOT EXISTS {CATALOG}.{SCHEMA}.{VOLUME}")
print(f"Schema {CATALOG}.{SCHEMA} ready")
print(f"Volume {VOLUME_PATH} ready")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Helper Functions

# COMMAND ----------

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

def _requests_session(max_retries: int = 3) -> requests.Session:
    """Session with automatic retries and backoff."""
    s = requests.Session()
    retries = Retry(total=max_retries, backoff_factor=0.5,
                    status_forcelist=[429, 500, 502, 503, 504])
    s.mount("https://", HTTPAdapter(max_retries=retries))
    s.mount("http://", HTTPAdapter(max_retries=retries))
    return s

_SESSION = _requests_session()


def download_with_retry(url: str, headers: Optional[dict] = None,
                        max_retries: int = 3, timeout: int = 120) -> requests.Response:
    """GET a URL with retry logic. Raises on final failure."""
    resp = _SESSION.get(url, headers=headers or {}, timeout=timeout)
    resp.raise_for_status()
    return resp


def save_raw_to_volume(content: bytes, filename: str, subfolder: str = "") -> str:
    """Write raw bytes to the UC Volume. Returns the full path."""
    dest_dir = f"{VOLUME_PATH}/{subfolder}" if subfolder else VOLUME_PATH
    os.makedirs(dest_dir, exist_ok=True)
    dest_path = f"{dest_dir}/{filename}"
    with open(dest_path, "wb") as f:
        f.write(content)
    print(f"  Saved {len(content):,} bytes -> {dest_path}")
    return dest_path

# COMMAND ----------

from pyspark.sql import DataFrame
import pyspark.sql.functions as F

def normalize_columns(df: DataFrame) -> DataFrame:
    """Rename columns to lowercase snake_case."""
    for col_name in df.columns:
        clean = re.sub(r"[^a-zA-Z0-9_]", "_", col_name.strip())
        clean = re.sub(r"_+", "_", clean).strip("_").lower()
        if clean != col_name:
            df = df.withColumnRenamed(col_name, clean)
    return df


def add_metadata_columns(df: DataFrame, *, source_url: str = "",
                         source_file: str = "", source_system: str = "") -> DataFrame:
    """Append the five standard metadata columns."""
    now = datetime.utcnow()
    return (
        df
        .withColumn("source_url", F.lit(source_url))
        .withColumn("source_file", F.lit(source_file))
        .withColumn("source_system", F.lit(source_system))
        .withColumn("ingested_at", F.lit(now).cast("timestamp"))
        .withColumn("load_date", F.lit(now.date()).cast("date"))
    )


def write_bronze_table(df: DataFrame, table_name: str) -> None:
    """Overwrite a bronze/silver Delta table."""
    full_name = fq(table_name)
    df.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(full_name)
    cnt = spark.read.table(full_name).count()
    print(f"  Wrote {cnt:,} rows -> {full_name}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Helpers available
# MAGIC - `fq(table)` — fully-qualified table name
# MAGIC - `download_with_retry(url, headers)` — HTTP GET with retries
# MAGIC - `save_raw_to_volume(content, filename, subfolder)` — persist raw bytes
# MAGIC - `normalize_columns(df)` — snake_case column names
# MAGIC - `add_metadata_columns(df, source_url, source_file, source_system)` — five metadata cols
# MAGIC - `write_bronze_table(df, table_name)` — overwrite Delta table

# COMMAND ----------

print("00_config_and_helpers: ready")
