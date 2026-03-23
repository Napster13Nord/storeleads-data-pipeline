# StoreLeads Data Pipeline

This is a Python-based pipeline for processing large datasets from StoreLeads. It takes massive CSV data dumps (e.g. WooCommerce, Shopify, and other platforms), filters them by country code, and splits the results into detailed lists (all leads, leads with LinkedIn, leads without LinkedIn).

## Features
- **Fast Performance:** Uses DuckDB to parse and filter millions of rows (5-10GB+ CSVs) efficiently without loading everything into memory.
- **Multiple Sources:** Processes WooCommerce, Shopify, and 'Other' platform lists simultaneously.
- **LinkedIn Splitting:** Automatically detects whether leads have a valid LinkedIn URL or account name, providing pre-cleaned lists.
- **Reporting:** Automatically generates a comprehensive text report with all execution counts and row validations.
- **Easy Windows Usage:** Includes a `.bat` file for simple interactive execution.

## Setup Requirements
1. Python 3.9+
2. Install dependencies:
   ```bash
   pip install duckdb
   ```
3. Place your large StoreLeads CSV files in the `Data/` directory.

## File Structure
```
StoreLeads-Data-Pipeline/
├── Data/                 # (Ignored) Place your input CSV files here
├── Script/               # Contains the Python logic and Batch runner
│   ├── pipeline_country_clean2.py
│   └── RUN_pipeline.bat
└── output/               # (Ignored) Generated output CSVs and reports
```

## How to Run
1. Double click the `Script/RUN_pipeline.bat` file.
2. Enter the 2-letter country code (e.g. `US`, `BR`, `AE`) when prompted.
3. The script will generate 9 filtered CSV files and 1 summary report inside the `output/[COUNTRY_CODE]/` folder.
