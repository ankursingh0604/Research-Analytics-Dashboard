import pandas as pd
import sqlite3
import numpy as np

RAW_PATH = "/home/claude/retail-analytics-dashboard/data/raw_sales_export.csv"
DB_PATH = "/home/claude/retail-analytics-dashboard/data/sales.db"

df = pd.read_csv(RAW_PATH)
before = len(df)

df = df.drop_duplicates()

df["category"] = df["category"].str.strip().str.title()

# order_date had two different formats in the raw file (YYYY-MM-DD and DD-MM-YYYY),
# so I try both instead of assuming one
def parse_date(s):
    for fmt in ("%Y-%m-%d", "%d-%m-%Y"):
        try:
            return pd.to_datetime(s, format=fmt)
        except (ValueError, TypeError):
            continue
    return pd.NaT

df["order_date"] = df["order_date"].apply(parse_date)
df["ship_date"] = pd.to_datetime(df["ship_date"], format="%Y-%m-%d", errors="coerce")

# some rows had a missing sales value, so recompute it instead of dropping the row
recompute_mask = df["sales"].isna()
df.loc[recompute_mask, "sales"] = (
    df.loc[recompute_mask, "unit_price"]
    * df.loc[recompute_mask, "quantity"]
    * (1 - df.loc[recompute_mask, "discount"])
).round(2)

# negative quantity = a return, keeping it as a flag instead of deleting the row
df["is_return"] = df["quantity"] < 0

# if region is missing for a row, use that same customer's region from another
# order (a customer's region shouldn't really change between orders)
region_lookup = (
    df.dropna(subset=["region"])
    .groupby("customer_id")["region"]
    .agg(lambda x: x.value_counts().idxmax())
)
df["region"] = df.apply(
    lambda r: region_lookup.get(r["customer_id"], r["region"]) if pd.isna(r["region"]) else r["region"],
    axis=1,
)
still_missing = df["region"].isna().sum()
df = df.dropna(subset=["region"])  # can't really use these rows for regional analysis anyway

after = len(df)

print(f"Rows before cleaning: {before}")
print(f"Rows after cleaning:  {after}  ({before - after} removed)")
print(f"Returns flagged:      {df['is_return'].sum()}")
print(f"Regions backfilled from customer history; {still_missing} rows dropped as unrecoverable")

df["order_year"] = df["order_date"].dt.year
df["order_month"] = df["order_date"].dt.to_period("M").astype(str)

conn = sqlite3.connect(DB_PATH)
df.to_sql("sales", conn, if_exists="replace", index=False)

customers = (
    df.groupby("customer_id")
    .agg(region=("region", "first"), segment=("segment", "first"),
         first_order=("order_date", "min"))
    .reset_index()
)
customers.to_sql("customers", conn, if_exists="replace", index=False)

conn.commit()
conn.close()
print(f"\nLoaded into {DB_PATH} -> tables: sales ({len(df)} rows), customers ({len(customers)} rows)")
