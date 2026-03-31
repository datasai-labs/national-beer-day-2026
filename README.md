# National Beer Day 2026

A Databricks demo that ingests U.S. beer industry data from public sources into Unity Catalog, building a medallion-architecture data foundation (bronze + silver + gold layers) with a full-stack web app for exploring the results.

**Data pipeline notebooks** scrape and ingest brewery listings, state craft beer statistics, federal TTB production reports, Census population data, and NOAA climate datasets -- then clean and join them into gold views the app queries directly.

**Web app** (FastAPI + React) surfaces brewery landscape, production trends, state-level exploration, and climate-beer correlation dashboards.

## Getting API Keys

Some data sources require free API keys. The demo runs without them (Census and NOAA steps skip gracefully), but for the full dataset:

| Source | Signup | Set Variable |
|--------|--------|-------------|
| Census API | <https://api.census.gov/data/key_signup.html> | `BUNDLE_VAR_census_api_key` |
| NOAA CDO | <https://www.ncdc.noaa.gov/cdo-web/token> | `BUNDLE_VAR_noaa_token` |
| api.data.gov | <https://api.data.gov/signup/> | `BUNDLE_VAR_api_data_gov_key` |

Open Brewery DB data is pulled from a [public GitHub CSV](https://github.com/openbrewerydb/openbrewerydb) -- no key needed.

## Quick Start

### 1. Install the Databricks CLI

```bash
brew install databricks/tap/databricks
```

### 2. Authenticate

```bash
databricks configure --profile my-workspace
```

### 3. Set Variables

```bash
cp .env.example .env
# Fill in your catalog, schema, and optional API keys
set -a && source .env && set +a
```

At minimum:

```bash
export BUNDLE_VAR_catalog=main
export BUNDLE_VAR_schema=beer_demo
export BUNDLE_VAR_volume=raw_landing
```

### 4. Deploy and Run

```bash
databricks bundle validate -t dev
databricks bundle deploy -t dev
databricks bundle run beer_day_ingestion -t dev
```

This runs notebooks in order: setup, public ingest, optional API ingest, NOAA climate ingest, silver processing, gold views, Genie space deployment, and validation.

## Data Sources

| Source | Key Required? | Bronze Table |
|--------|---------------|-------------|
| Open Brewery DB | No | `bronze_openbrewerydb_breweries` |
| Brewers Association | No | `bronze_ba_state_craft_stats` |
| TTB Beer Reports | No | `bronze_ttb_beer_*` (yearly, monthly, data, national report) |
| Census API (ACS 5yr) | Optional | `bronze_census_state_population` |
| NOAA CDO | Yes | `bronze_noaa_datasets_catalog` |

## Architecture

- **Medallion layers**: bronze (raw ingestion), silver (typed/cleaned), gold (app-ready views) -- all in one Unity Catalog schema with naming prefixes
- **Raw file landing**: every download is saved to a UC Volume before parsing
- **Idempotent**: safe to re-run; tables are overwritten cleanly
- **Serverless**: no cluster configuration needed
- **Databricks Asset Bundles**: fully parameterized via `databricks.yml` and `BUNDLE_VAR_` environment variables

## Project Structure

```
national-beer-day/
  databricks.yml                          # Bundle config and variables
  app.yaml                               # Databricks Apps manifest
  resources/jobs.yml                      # Job definition with chained tasks
  notebooks/
    00_config_and_helpers.py              # Config, schema setup, helpers
    01_ingest_public_sources.py           # Brewery DB, BA stats, TTB reports
    02_ingest_optional_api_sources.py     # Census (optional)
    02b_ingest_noaa_climate.py            # NOAA climate (optional)
    03_process_to_silver.py               # Bronze -> silver transforms
    04_build_gold_views.py                # Gold views for the app
    05_deploy_genie_space.py              # Genie space deployment
    99_validate.py                        # Row counts and assertions
  backend/                                # FastAPI backend
  frontend/                               # React + Vite + MUI frontend
  .env.example                            # Template for environment variables
```

## Local Development

```bash
# Backend
pip install -r requirements.txt
uvicorn backend.app:app --reload --port 8000

# Frontend (in a separate terminal)
cd frontend && npm install && npm run dev
```

The Vite dev server proxies `/api` requests to the backend automatically.
