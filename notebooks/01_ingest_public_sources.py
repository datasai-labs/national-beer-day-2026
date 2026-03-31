# Databricks notebook source
# MAGIC %md
# MAGIC # 01 — Ingest Public Sources
# MAGIC Downloads and loads data from three keyless public sources:
# MAGIC 1. **Open Brewery DB** — CSV snapshot from GitHub
# MAGIC 2. **Brewers Association** — state craft beer stats scraped from public HTML
# MAGIC 3. **TTB Beer Reports** — CSV, JSON, XLSX assets discovered from the public reports page

# COMMAND ----------

# MAGIC %run ./00_config_and_helpers

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Open Brewery DB — Brewery Snapshot

# COMMAND ----------

print(f"Downloading Open Brewery DB snapshot from:\n  {OPENBREWERY_SNAPSHOT_URL}")
resp = download_with_retry(OPENBREWERY_SNAPSHOT_URL)
csv_path = save_raw_to_volume(resp.content, "openbrewerydb_breweries.csv", "openbrewerydb")

# COMMAND ----------

df_brewery = (
    spark.read
    .option("header", "true")
    .option("inferSchema", "false")   # keep everything as STRING in bronze
    .option("multiLine", "true")
    .option("escape", '"')
    .csv(csv_path)
)
df_brewery = normalize_columns(df_brewery)

# Documented source fields — select only these plus any extras the snapshot has
EXPECTED_BREWERY_COLS = [
    "id", "name", "brewery_type", "address_1", "address_2", "address_3",
    "city", "state_province", "postal_code", "country",
    "longitude", "latitude", "phone", "website_url", "state", "street",
]
existing_cols = [c for c in df_brewery.columns if c in EXPECTED_BREWERY_COLS]
extra_cols = [c for c in df_brewery.columns if c not in EXPECTED_BREWERY_COLS]
if extra_cols:
    print(f"  Extra source columns (preserved): {extra_cols}")

df_brewery = add_metadata_columns(
    df_brewery,
    source_url=OPENBREWERY_SNAPSHOT_URL,
    source_file="openbrewerydb_breweries.csv",
    source_system="openbrewerydb",
)
write_bronze_table(df_brewery, "bronze_openbrewerydb_breweries")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Brewers Association — State Craft Beer Stats

# COMMAND ----------

# MAGIC %pip install beautifulsoup4 lxml --quiet

# COMMAND ----------

from bs4 import BeautifulSoup
import pandas as pd

BA_URL = "https://www.brewersassociation.org/statistics-and-data/state-craft-beer-stats/"
print(f"Fetching Brewers Association state stats from:\n  {BA_URL}")

try:
    resp_ba = download_with_retry(BA_URL)
    save_raw_to_volume(resp_ba.content, "ba_state_craft_stats.html", "brewers_association")
    soup = BeautifulSoup(resp_ba.text, "lxml")

    # The page contains a data table with state-level metrics.
    # Look for the main stats table — typically the largest <table> on the page.
    tables = soup.find_all("table")
    if not tables:
        raise ValueError("No <table> elements found on the BA stats page — structure may have changed")

    # Use the table with the most rows as the primary data source
    best_table = max(tables, key=lambda t: len(t.find_all("tr")))
    rows_html = best_table.find_all("tr")
    print(f"  Found table with {len(rows_html)} rows")

    # Parse header
    header_row = rows_html[0]
    headers_raw = [th.get_text(strip=True) for th in header_row.find_all(["th", "td"])]

    # Parse data rows
    data_rows = []
    for tr in rows_html[1:]:
        cells = [td.get_text(strip=True) for td in tr.find_all(["th", "td"])]
        if len(cells) == len(headers_raw) and cells[0]:
            data_rows.append(cells)

    if not data_rows:
        raise ValueError("Parsed 0 data rows from BA table — check page structure")

    pdf_ba = pd.DataFrame(data_rows, columns=headers_raw)

    # Clean numeric strings (remove $, commas, etc.)
    def _clean_numeric(s):
        if not isinstance(s, str):
            return s
        return re.sub(r"[$,%]", "", s).replace(",", "").strip()

    # Map columns to our target schema.  Actual header text may vary; try common patterns.
    col_map = {}
    for h in headers_raw:
        hl = h.lower()
        if "state" in hl and "per" not in hl:
            col_map[h] = "state"
        elif "number" in hl and "brew" in hl or (hl.startswith("craft") and "brew" in hl):
            col_map[h] = "craft_breweries"
        elif "per capita" in hl and "brew" in hl:
            col_map[h] = "breweries_per_capita_21plus"
        elif "economic" in hl and "impact" in hl and "per" not in hl:
            col_map[h] = "economic_impact_million_usd"
        elif "impact" in hl and "per capita" in hl:
            col_map[h] = "impact_per_capita_usd"
        elif "barrel" in hl or "production" in hl:
            col_map[h] = "production_barrels"
        elif "gallon" in hl:
            col_map[h] = "gallons_per_21plus_adult"

    # If auto-mapping missed some, fall back to positional for the 7-column layout
    if len(col_map) < 2 and len(headers_raw) >= 7:
        positional = [
            "state", "craft_breweries", "breweries_per_capita_21plus",
            "economic_impact_million_usd", "impact_per_capita_usd",
            "production_barrels", "gallons_per_21plus_adult",
        ]
        col_map = dict(zip(headers_raw[:7], positional))
        print("  Fell back to positional column mapping")

    pdf_ba = pdf_ba.rename(columns=col_map)
    target_cols = [
        "state", "craft_breweries", "breweries_per_capita_21plus",
        "economic_impact_million_usd", "impact_per_capita_usd",
        "production_barrels", "gallons_per_21plus_adult",
    ]
    available = [c for c in target_cols if c in pdf_ba.columns]
    pdf_ba = pdf_ba[available].copy()

    # Coerce numeric columns
    for c in available:
        if c != "state":
            pdf_ba[c] = pdf_ba[c].apply(_clean_numeric)

    df_ba = spark.createDataFrame(pdf_ba)
    df_ba = add_metadata_columns(
        df_ba,
        source_url=BA_URL,
        source_file="ba_state_craft_stats.html",
        source_system="brewers_association",
    )
    write_bronze_table(df_ba, "bronze_ba_state_craft_stats")

except Exception as e:
    print(f"WARNING: Brewers Association scrape failed — {e}")
    print("  The page structure may have changed. Skipping BA ingest.")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. TTB Beer Reports
# MAGIC Discover download links dynamically from the TTB Beer Statistics page,
# MAGIC then download CSV, JSON, and XLSX assets.

# COMMAND ----------

TTB_BASE_URL = "https://www.ttb.gov"
TTB_STATS_URLS = [
    f"{TTB_BASE_URL}/regulated-commodities/beverage-alcohol/beer/statistics",
    f"{TTB_BASE_URL}/beer/statistics",
]

links = {}
ttb_ok = False
for ttb_url in TTB_STATS_URLS:
    print(f"Trying TTB Beer Report page: {ttb_url}")
    try:
        resp_ttb = download_with_retry(ttb_url)
        save_raw_to_volume(resp_ttb.content, "ttb_beer_statistics_page.html", "ttb")
        ttb_ok = True
        break
    except Exception as e:
        print(f"  {ttb_url} failed ({e}), trying next...")

if ttb_ok:
    soup_ttb = BeautifulSoup(resp_ttb.text, "lxml")
    for a in soup_ttb.find_all("a", href=True):
        href = a["href"].strip()
        text = a.get_text(strip=True).lower()
        if href.startswith("/"):
            href = TTB_BASE_URL + href
        if href.endswith(".csv"):
            if "year" in text or "yearly" in text or "year" in href.lower():
                links["yearly_csv"] = href
            elif "month" in text or "monthly" in text or "month" in href.lower():
                links["monthly_csv"] = href
            else:
                links.setdefault("other_csv", []).append(href)
        elif href.endswith(".json"):
            links["json"] = href
        elif href.endswith(".xlsx") or href.endswith(".xls"):
            links["xlsx"] = href

    if "yearly_csv" not in links and "other_csv" in links:
        csvs = links.pop("other_csv")
        if len(csvs) >= 1:
            links["yearly_csv"] = csvs[0]
        if len(csvs) >= 2:
            links["monthly_csv"] = csvs[1]
    print(f"  Discovered links: { {k: v for k, v in links.items() if not isinstance(v, list)} }")
else:
    print("WARNING: All TTB stats page URLs returned errors — skipping TTB ingest")

# COMMAND ----------

# MAGIC %md
# MAGIC ### 3a. TTB Beer Yearly CSV

# COMMAND ----------

if "yearly_csv" in links:
    try:
        url = links["yearly_csv"]
        print(f"Downloading TTB yearly CSV: {url}")
        r = download_with_retry(url)
        path = save_raw_to_volume(r.content, "ttb_beer_yearly.csv", "ttb")
        df_ttb_y = (
            spark.read.option("header", "true").option("inferSchema", "false")
            .option("multiLine", "true").option("escape", '"').csv(path)
        )
        df_ttb_y = normalize_columns(df_ttb_y)
        df_ttb_y = add_metadata_columns(df_ttb_y, source_url=url,
                                         source_file="ttb_beer_yearly.csv",
                                         source_system="ttb")
        write_bronze_table(df_ttb_y, "bronze_ttb_beer_yearly_raw")
    except Exception as e:
        print(f"WARNING: TTB yearly CSV download/load failed — {e}")
else:
    print("WARNING: TTB yearly CSV link not found on page")

# COMMAND ----------

# MAGIC %md
# MAGIC ### 3b. TTB Beer Monthly CSV

# COMMAND ----------

if "monthly_csv" in links:
    try:
        url = links["monthly_csv"]
        print(f"Downloading TTB monthly CSV: {url}")
        r = download_with_retry(url)
        path = save_raw_to_volume(r.content, "ttb_beer_monthly.csv", "ttb")
        df_ttb_m = (
            spark.read.option("header", "true").option("inferSchema", "false")
            .option("multiLine", "true").option("escape", '"').csv(path)
        )
        df_ttb_m = normalize_columns(df_ttb_m)
        df_ttb_m = add_metadata_columns(df_ttb_m, source_url=url,
                                         source_file="ttb_beer_monthly.csv",
                                         source_system="ttb")
        write_bronze_table(df_ttb_m, "bronze_ttb_beer_monthly_raw")
    except Exception as e:
        print(f"WARNING: TTB monthly CSV download/load failed — {e}")
else:
    print("WARNING: TTB monthly CSV link not found on page")

# COMMAND ----------

# MAGIC %md
# MAGIC ### 3c. TTB Beer Data JSON

# COMMAND ----------

if "json" in links:
    try:
        url = links["json"]
        print(f"Downloading TTB JSON: {url}")
        r = download_with_retry(url)
        path = save_raw_to_volume(r.content, "ttb_beer_data.json", "ttb")
        try:
            df_ttb_j = spark.read.option("multiLine", "true").json(path)
        except Exception as spark_e:
            print(f"  Spark JSON read failed ({spark_e}), trying pandas fallback")
            import pandas as pd
            raw = json.loads(r.text)
            if isinstance(raw, list):
                pdf = pd.json_normalize(raw)
            elif isinstance(raw, dict):
                for k, v in raw.items():
                    if isinstance(v, list) and len(v) > 0:
                        pdf = pd.json_normalize(v)
                        break
                else:
                    pdf = pd.json_normalize([raw])
            df_ttb_j = spark.createDataFrame(pdf)
        df_ttb_j = normalize_columns(df_ttb_j)
        df_ttb_j = add_metadata_columns(df_ttb_j, source_url=url,
                                         source_file="ttb_beer_data.json",
                                         source_system="ttb")
        write_bronze_table(df_ttb_j, "bronze_ttb_beer_data_raw")
    except Exception as e:
        print(f"WARNING: TTB JSON download/load failed — {e}")
else:
    print("WARNING: TTB JSON link not found on page")

# COMMAND ----------

# MAGIC %md
# MAGIC ### 3d. TTB Beer National Report XLSX

# COMMAND ----------

if "xlsx" in links:
    try:
        url = links["xlsx"]
        print(f"Downloading TTB XLSX: {url}")
        r = download_with_retry(url)
        ext = "xlsx" if url.endswith(".xlsx") else "xls"
        path = save_raw_to_volume(r.content, f"ttb_beer_national_report.{ext}", "ttb")

        import pandas as pd
        try:
            pdf_xl = pd.read_excel(path, engine="openpyxl" if ext == "xlsx" else None)
        except Exception:
            xls = pd.ExcelFile(path, engine="openpyxl" if ext == "xlsx" else None)
            for sheet in xls.sheet_names:
                pdf_xl = pd.read_excel(xls, sheet_name=sheet)
                if len(pdf_xl) > 0:
                    break

        df_ttb_x = spark.createDataFrame(pdf_xl.astype(str))
        df_ttb_x = normalize_columns(df_ttb_x)
        df_ttb_x = add_metadata_columns(df_ttb_x, source_url=url,
                                         source_file=f"ttb_beer_national_report.{ext}",
                                         source_system="ttb")
        write_bronze_table(df_ttb_x, "bronze_ttb_beer_national_report_raw")
    except Exception as e:
        print(f"WARNING: TTB XLSX download/load failed — {e}")
else:
    print("WARNING: TTB XLSX link not found on page")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Summary

# COMMAND ----------

print("=" * 60)
print("01_ingest_public_sources: complete")
print("=" * 60)
for t in [
    "bronze_openbrewerydb_breweries",
    "bronze_ba_state_craft_stats",
    "bronze_ttb_beer_yearly_raw",
    "bronze_ttb_beer_monthly_raw",
    "bronze_ttb_beer_data_raw",
    "bronze_ttb_beer_national_report_raw",
]:
    try:
        cnt = spark.read.table(fq(t)).count()
        print(f"  {t}: {cnt:,} rows")
    except Exception:
        print(f"  {t}: NOT CREATED (source may have been unavailable)")
