# Retail Sales Analytics Dashboard

An end-to-end analytics project: a messy raw sales export → cleaning pipeline
→ SQLite database → SQL analysis → interactive Streamlit dashboard.

**Scope:** 3 years (2023–2025) of retail order data, ~1,200 customers, 4 regions,
3 product categories. Data is synthetic (I generated it myself) but built to have
realistic patterns — seasonality, category-specific margins, discounts eating
into margin, occasional returns — and the kind of messiness a real export
usually has. See [Data Quality](#data-quality-issues-found--fixed) below.

## Project structure
```
retail-analytics-dashboard/
├── data/
│   ├── generate_data.py       # generates the raw (intentionally messy) export
│   ├── raw_sales_export.csv   # raw data, as a business user would hand it to you
│   ├── clean_and_load.py      # cleaning pipeline -> sales.db (SQLite)
│   ├── export_for_dashboard.py
│   └── sales.db
├── sql/
│   └── analysis_queries.sql   # 7 business questions, CTEs + window functions
├── dashboard/
│   ├── app.py                 # Streamlit dashboard (deployable)
│   └── data.json              # pre-computed query results
└── README.md
```

## How to run
```bash
pip install pandas numpy streamlit plotly
python data/generate_data.py        # regenerate raw data (optional, already included)
python data/clean_and_load.py       # clean + load into sales.db
streamlit run dashboard/app.py      # launch the dashboard
```

## Data quality issues found & fixed
This is the part that felt closest to actual analyst work — the raw export
wasn't clean out of the box:

| Issue | Fix |
|---|---|
| Two different date formats in one column (`2024-01-09` and `09-01-2024`) | Parsed both formats explicitly before doing any date math |
| Inconsistent category text (`" Furniture "`, `"furniture"`, `"Furniture"`) | Stripped whitespace + normalized casing |
| 154 exact duplicate rows (double-submitted order lines) | Dropped via `drop_duplicates()` |
| ~78 rows with a null `sales` value | Recomputed from `unit_price × quantity × (1 − discount)` instead of dropping the rows |
| Missing `region` on ~2% of rows | Backfilled using that customer's most common region from their other orders |
| Negative-quantity rows (returns) | Flagged with an `is_return` column instead of deleting - kept as signal for Q6 |

## Key findings

**1. Discounting is quietly expensive.** Average margin drops from **46.3%** on
undiscounted orders to **23.5%** on orders discounted 21%+ — a ~23-point margin
loss, while the revenue from those heavily discounted orders is still meaningful
(~$183K). Probably worth flagging to whoever owns discount policy.

**2. Margin varies more by sub-category than by region.** Labels (67.4%) and
Art (62.1%) run high-margin; Paper (46.0%) is comparatively thin. Region-level
margin spread is much smaller (South 28.1% vs Central 28.2%) — category mix
seems to matter more than which region you sell in.

**3. South is the top-performing region** by both revenue ($1.52M) and profit
($427K), but the gap to the lowest region (Central) is only ~15%, so no single
region is carrying the business — a healthier spread than I expected going in.

**4. Office Supplies has the highest return rate** at 3.1%, vs. 2.6% for
Furniture. Worth a follow-up (packaging? a specific sub-category?) rather than
reading too much into it on its own.

**5. Revenue is seasonal**, with a clear Nov/Dec spike each year, consistent
with a holiday-driven retail pattern - relevant for inventory/staffing
planning too, not just a sales story.

## SQL techniques used
- **Window functions:** `LAG()` for month-over-month growth, `RANK()` for
  the regional leaderboard
- **CTEs** for the multi-step cohort logic (first-order month → repeat behavior)
- **Conditional aggregation** (`CASE WHEN` inside `SUM`) for return-rate and
  discount-bucket analysis
- **Joins** for bringing in customer region/segment for the top-customers query

## Note on the cohort analysis
The retention query (Q4) shows a fairly high repeat rate because "repeat" here
just means "ordered again at any point in the 3-year window," which is a pretty
loose definition. A stricter version (e.g. "repeat within 90 days") would give
a more decision-useful number — calling this out since I think it's important
to be upfront about a metric's limitations rather than just presenting the number.
