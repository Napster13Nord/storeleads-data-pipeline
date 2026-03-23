import duckdb
from pathlib import Path
import sys
import re
from datetime import datetime

# =========================
# CONFIG
# =========================
# Paths relative to this script's parent → project root → Data
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_DIR = SCRIPT_DIR.parent
DATA_DIR = PROJECT_DIR / "Data"

CSV_WOOCOMMERCE = DATA_DIR / "Woocommerce_Storeleads_4.4 Million data-001.csv"
CSV_SHOPIFY     = DATA_DIR / "Shopify_Storeleads_3.5 Million data-002.csv"
CSV_OTHER       = DATA_DIR / "All Platforms_StoreLeads_6.2 Million data ( Expect Shopify, Woocommerce)-003.csv"

# =========================
# HELPERS
# =========================
def now_stamp() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def fmt(n: int) -> str:
    return f"{n:,}"

def escape_sql_path(p: Path) -> str:
    """Escape single quotes in file paths for DuckDB SQL."""
    return str(p).replace("'", "''")

# =========================
# PROCESS ONE SOURCE
# =========================
def process_source(con, csv_path: Path, country_code: str, label: str, out_dir: Path, report_lines: list):
    """
    Filters a CSV by country_code, saves:
      - {label}_{CC}.csv               (all rows for this country)
      - {label}_clean_with_linkedin_{CC}.csv   (rows with LinkedIn)
      - {label}_clean_without_linkedin_{CC}.csv (rows without LinkedIn)
    Returns dict with counts.
    """
    safe_path = escape_sql_path(csv_path)

    out_all     = out_dir / f"{label}_{country_code}.csv"
    out_with_li = out_dir / f"{label}_clean_with_linkedin_{country_code}.csv"
    out_no_li   = out_dir / f"{label}_clean_without_linkedin_{country_code}.csv"

    print(f"[{now_stamp()}] 📂 Processing: {label.upper()}")
    print(f"[{now_stamp()}]    Source: {csv_path.name}")

    # Step 1: Filter by country
    view_name = f"v_{label}_country"
    con.execute(f"""
    CREATE OR REPLACE VIEW {view_name} AS
    SELECT *
    FROM read_csv_auto('{safe_path}', HEADER=True, IGNORE_ERRORS=True, ALL_VARCHAR=True)
    WHERE UPPER(TRIM(CAST(country_code AS VARCHAR))) = '{country_code}';
    """)

    n_total = con.execute(f"SELECT COUNT(*) FROM {view_name};").fetchone()[0]
    print(f"[{now_stamp()}]    ├─ Total rows for {country_code}: {fmt(n_total)}")

    # Export all rows
    con.execute(f"""
    COPY (SELECT * FROM {view_name})
    TO '{escape_sql_path(out_all)}' (HEADER, DELIMITER ',');
    """)

    # Step 2: LinkedIn split
    view_li = f"v_{label}_linkedin"
    con.execute(f"""
    CREATE OR REPLACE VIEW {view_li} AS
    SELECT *,
      CASE
        WHEN linkedin_url IS NOT NULL AND TRIM(CAST(linkedin_url AS VARCHAR)) <> '' THEN 1
        WHEN linkedin_account IS NOT NULL AND TRIM(CAST(linkedin_account AS VARCHAR)) <> '' THEN 1
        ELSE 0
      END AS has_linkedin
    FROM {view_name};
    """)

    n_with_li    = con.execute(f"SELECT COUNT(*) FROM {view_li} WHERE has_linkedin = 1;").fetchone()[0]
    n_without_li = con.execute(f"SELECT COUNT(*) FROM {view_li} WHERE has_linkedin = 0;").fetchone()[0]

    print(f"[{now_stamp()}]    ├─ With LinkedIn:    {fmt(n_with_li)}")
    print(f"[{now_stamp()}]    └─ Without LinkedIn: {fmt(n_without_li)}")

    # Export with LinkedIn (exclude has_linkedin helper column)
    con.execute(f"""
    COPY (SELECT * EXCLUDE (has_linkedin) FROM {view_li} WHERE has_linkedin = 1)
    TO '{escape_sql_path(out_with_li)}' (HEADER, DELIMITER ',');
    """)

    # Export without LinkedIn
    con.execute(f"""
    COPY (SELECT * EXCLUDE (has_linkedin) FROM {view_li} WHERE has_linkedin = 0)
    TO '{escape_sql_path(out_no_li)}' (HEADER, DELIMITER ',');
    """)

    print(f"[{now_stamp()}]    ✅ Saved 3 files for {label.upper()}\n")

    # Add to report
    report_lines.append(f"  {label.upper()}")
    report_lines.append(f"    Source file:      {csv_path.name}")
    report_lines.append(f"    Total rows:       {fmt(n_total)}")
    report_lines.append(f"    With LinkedIn:    {fmt(n_with_li)}")
    report_lines.append(f"    Without LinkedIn: {fmt(n_without_li)}")
    report_lines.append(f"    Output files:")
    report_lines.append(f"      - {out_all.name}")
    report_lines.append(f"      - {out_with_li.name}")
    report_lines.append(f"      - {out_no_li.name}")
    report_lines.append("")

    return {
        "label": label,
        "total": n_total,
        "with_linkedin": n_with_li,
        "without_linkedin": n_without_li,
    }

# =========================
# MAIN
# =========================
def main():
    start_ts = now_stamp()
    print(f"\n[{start_ts}] 🚀 StoreLeads Pipeline\n")

    # --- Get country code from arg or prompt ---
    if len(sys.argv) >= 2:
        country_code = sys.argv[1].strip().upper()
    else:
        while True:
            country_code = input("Digite o country_code (ex: AE, PT, BR): ").strip().upper()
            if re.fullmatch(r"[A-Z]{2}", country_code):
                break
            print("❌ country_code inválido. Use 2 letras (ex: AE).")

    if not re.fullmatch(r"[A-Z]{2}", country_code):
        print(f"❌ country_code inválido: '{country_code}'. Use 2 letras (ex: AE).")
        sys.exit(1)

    # --- Validate source files ---
    for label, path in [("WooCommerce", CSV_WOOCOMMERCE), ("Shopify", CSV_SHOPIFY), ("Other Platforms", CSV_OTHER)]:
        if not path.exists():
            print(f"❌ Arquivo não encontrado: {path}")
            sys.exit(1)

    # --- Output directory ---
    out_dir = PROJECT_DIR / "output" / country_code
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"[{now_stamp()}] 🌍 Country: {country_code}")
    print(f"[{now_stamp()}] 📁 Output:  {out_dir}\n")

    # --- DuckDB connection ---
    con = duckdb.connect()
    try:
        con.execute("PRAGMA enable_progress_bar;")
        con.execute("PRAGMA enable_print_progress_bar;")
    except Exception:
        pass

    # --- Report header ---
    report = []
    report.append("=" * 50)
    report.append("  StoreLeads Pipeline Report")
    report.append("=" * 50)
    report.append(f"  Start:        {start_ts}")
    report.append(f"  Country code: {country_code}")
    report.append("")
    report.append("-" * 50)
    report.append("  RESULTS BY PLATFORM")
    report.append("-" * 50)
    report.append("")

    # --- Process each source ---
    results = []

    print(f"{'='*50}")
    print(f"  PROCESSING WOOCOMMERCE")
    print(f"{'='*50}")
    r = process_source(con, CSV_WOOCOMMERCE, country_code, "woocommerce", out_dir, report)
    results.append(r)

    print(f"{'='*50}")
    print(f"  PROCESSING SHOPIFY")
    print(f"{'='*50}")
    r = process_source(con, CSV_SHOPIFY, country_code, "shopify", out_dir, report)
    results.append(r)

    print(f"{'='*50}")
    print(f"  PROCESSING OTHER PLATFORMS")
    print(f"{'='*50}")
    r = process_source(con, CSV_OTHER, country_code, "other_platforms", out_dir, report)
    results.append(r)

    con.close()

    # --- Summary ---
    end_ts = now_stamp()
    grand_total = sum(r["total"] for r in results)
    grand_with  = sum(r["with_linkedin"] for r in results)
    grand_no    = sum(r["without_linkedin"] for r in results)

    report.append("-" * 50)
    report.append("  GRAND TOTALS")
    report.append("-" * 50)
    report.append(f"  Total stores in {country_code}:  {fmt(grand_total)}")
    report.append(f"    WooCommerce:       {fmt(results[0]['total'])}")
    report.append(f"    Shopify:           {fmt(results[1]['total'])}")
    report.append(f"    Other Platforms:   {fmt(results[2]['total'])}")
    report.append("")
    report.append(f"  With LinkedIn:       {fmt(grand_with)}")
    report.append(f"  Without LinkedIn:    {fmt(grand_no)}")
    report.append("")
    report.append(f"  End: {end_ts}")
    report.append("=" * 50)
    report.append("")
    report.append("Output files:")
    for f in sorted(out_dir.iterdir()):
        if f.is_file() and f.suffix == ".csv":
            report.append(f"  - {f.name}")
    report.append("")

    # --- Save report ---
    out_report = out_dir / f"00_report_{country_code}.txt"
    out_report.write_text("\n".join(report), encoding="utf-8")

    print(f"\n[{end_ts}] 📝 Report saved: {out_report}")
    print(f"\n[{end_ts}] 🎯 Done! — {fmt(grand_total)} total stores for {country_code}")
    print(f"    WooCommerce:     {fmt(results[0]['total'])}")
    print(f"    Shopify:         {fmt(results[1]['total'])}")
    print(f"    Other Platforms: {fmt(results[2]['total'])}\n")


if __name__ == "__main__":
    main()
