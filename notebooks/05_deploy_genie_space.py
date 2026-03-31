# Databricks notebook source
# MAGIC %md
# MAGIC # 05 — Deploy Genie Space
# MAGIC Create or update a Databricks Genie space with all bronze, silver, and gold
# MAGIC tables from this demo.  Idempotent: patches if a space with the same title
# MAGIC already exists, otherwise creates a new one.

# COMMAND ----------

# MAGIC %run ./00_config_and_helpers

# COMMAND ----------

# MAGIC %md
# MAGIC ## Configuration

# COMMAND ----------

try:
    dbutils.widgets.text("genie_title", "National Beer Day Explorer", "Genie Space Title")  # noqa: F821
    dbutils.widgets.text("warehouse_id", "", "SQL Warehouse ID (blank = auto)")  # noqa: F821
except Exception:
    pass

title = _resolve("genie_title", "National Beer Day Explorer")
warehouse_id = _resolve("warehouse_id", "")

print(f"Genie title: {title}")
print(f"Warehouse ID: {warehouse_id or '(auto-detect)'}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Initialize WorkspaceClient & Resolve Warehouse

# COMMAND ----------

from databricks.sdk import WorkspaceClient

ws = WorkspaceClient()

if not warehouse_id:
    warehouses = ws.api_client.do("GET", "/api/2.0/sql/warehouses").get("warehouses", [])
    for wh in warehouses:
        if wh.get("state") in ("RUNNING", "STARTING", "STOPPED"):
            warehouse_id = wh["id"]
            print(f"Auto-selected warehouse: {wh['name']} ({warehouse_id}) [{wh['state']}]")
            break
    if not warehouse_id:
        raise RuntimeError("No SQL warehouse found. Provide warehouse_id widget.")
else:
    print(f"Using provided warehouse_id: {warehouse_id}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Discover Data Sources

# COMMAND ----------

table_names = []
rows = spark.sql(f"SHOW TABLES IN {CATALOG}.{SCHEMA}").collect()
for r in rows:
    tbl = r["tableName"]
    table_names.append(f"{CATALOG}.{SCHEMA}.{tbl}")

table_names = sorted(table_names)
print(f"Discovered {len(table_names)} tables:")
for t in table_names:
    print(f"  {t}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Build Genie Space Config

# COMMAND ----------

sample_questions = [
    "Which state has the most breweries per capita?",
    "What is the total economic impact of craft beer by state?",
    "Show the top 10 states by brewery count",
    "Is there a correlation between average temperature and brewery density?",
    "Which states have the most brewpubs vs microbreweries?",
    "What are the production barrels for the top 5 producing states?",
    "Compare brewery density between warm and cold climate states",
    "Which state has the highest economic impact per capita from craft beer?",
    "Show the brewery type distribution for California",
    "What is the average number of breweries per 100k people nationwide?",
]

serialized_space = {
    "version": 2,
    "data_sources": {
        "tables": [{"identifier": t} for t in table_names]
    },
}

# COMMAND ----------

# MAGIC %md
# MAGIC ## Create or Update Genie Space

# COMMAND ----------

existing_spaces = ws.api_client.do("GET", "/api/2.0/genie/spaces").get("spaces", [])
matched = [s for s in existing_spaces if s.get("title") == title]

payload = {
    "title": title,
    "description": (
        "Explore US brewery data, craft beer economics, production trends, "
        "and climate correlations using natural language. Data sourced from "
        "Open Brewery DB, Brewers Association, TTB, US Census, and NOAA."
    ),
    "warehouse_id": warehouse_id,
    "serialized_space": json.dumps(serialized_space),
}

if matched:
    space_id = matched[0]["space_id"]
    print(f"Updating existing Genie space: {space_id}")
    ws.api_client.do("PATCH", f"/api/2.0/genie/spaces/{space_id}", body=payload)
else:
    print("Creating new Genie space...")
    result = ws.api_client.do("POST", "/api/2.0/genie/spaces", body=payload)
    space_id = result["space_id"]

host = ws.config.host.rstrip("/")
genie_url = f"{host}/genie/rooms/{space_id}"
print(f"\nGenie Space ID: {space_id}")
print(f"Genie URL: {genie_url}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Set Task Values

# COMMAND ----------

try:
    dbutils.jobs.taskValues.set(key="genie_space_id", value=space_id)  # noqa: F821
    dbutils.jobs.taskValues.set(key="genie_space_url", value=genie_url)  # noqa: F821
except Exception:
    pass

print("=" * 60)
print("05_deploy_genie_space: complete")
print(f"  Genie URL: {genie_url}")
print("=" * 60)
