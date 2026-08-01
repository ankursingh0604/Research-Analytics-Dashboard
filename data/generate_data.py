import numpy as np
import pandas as pd
from datetime import datetime, timedelta
import random

np.random.seed(42)
random.seed(42)

N_ORDERS = 9000
START_DATE = datetime(2023, 1, 1)
END_DATE = datetime(2025, 12, 31)

regions = ["East", "West", "Central", "South"]
segments = ["Consumer", "Corporate", "Home Office"]
categories = {
    "Furniture": ["Chairs", "Tables", "Bookcases", "Furnishings"],
    "Office Supplies": ["Binders", "Paper", "Storage", "Art", "Labels"],
    "Technology": ["Phones", "Accessories", "Machines", "Copiers"],
}
ship_modes = ["Standard Class", "Second Class", "First Class", "Same Day"]

base_price = {
    "Chairs": 180, "Tables": 320, "Bookcases": 210, "Furnishings": 55,
    "Binders": 12, "Paper": 8, "Storage": 45, "Art": 15, "Labels": 6,
    "Phones": 260, "Accessories": 35, "Machines": 450, "Copiers": 900,
}

# cost as a % of unit price, different per sub-category so bulkier items
# (Tables, Machines) end up with thinner margins than small stuff (Labels, Art)
cost_ratio_map = {
    "Chairs": 0.62, "Tables": 0.74, "Bookcases": 0.60, "Furnishings": 0.55,
    "Binders": 0.45, "Paper": 0.50, "Storage": 0.58, "Art": 0.35, "Labels": 0.30,
    "Phones": 0.68, "Accessories": 0.40, "Machines": 0.72, "Copiers": 0.66,
}

n_customers = 1200
customer_ids = [f"CUST-{i:05d}" for i in range(1, n_customers + 1)]
customer_region = {c: random.choice(regions) for c in customer_ids}
customer_segment = {c: random.choice(segments) for c in customer_ids}
customer_signup = {
    c: START_DATE + timedelta(days=random.randint(0, 700)) for c in customer_ids
}

rows = []
order_id_counter = 1000

def random_date_between(start, end):
    delta = (end - start).days
    return start + timedelta(days=random.randint(0, max(delta, 1)))

for _ in range(N_ORDERS):
    order_id_counter += 1
    order_id = f"ORD-{order_id_counter}"
    customer = random.choice(customer_ids)
    signup = customer_signup[customer]
    order_date = random_date_between(max(signup, START_DATE), END_DATE)
    if random.random() < 0.18:
        # force some orders into Nov/Dec to fake a holiday spike in the data
        yr = random.choice([2023, 2024, 2025])
        order_date = datetime(yr, random.choice([11, 12]), random.randint(1, 28))

    region = customer_region[customer]
    segment = customer_segment[customer]
    ship_mode = random.choices(ship_modes, weights=[0.55, 0.2, 0.15, 0.1])[0]
    ship_days = {"Standard Class": 5, "Second Class": 3, "First Class": 2, "Same Day": 0}[ship_mode]
    ship_date = order_date + timedelta(days=ship_days)

    n_items = np.random.choice([1, 2, 3, 4], p=[0.55, 0.25, 0.13, 0.07])
    for _ in range(n_items):
        cat = random.choices(list(categories.keys()), weights=[0.2, 0.45, 0.35])[0]
        subcat = random.choice(categories[cat])
        qty = np.random.choice([1, 2, 3, 4, 5], p=[0.45, 0.25, 0.15, 0.1, 0.05])
        unit_price = base_price[subcat] * np.random.uniform(0.85, 1.25)
        discount = random.choices([0, 0.1, 0.15, 0.2, 0.3], weights=[0.5, 0.2, 0.15, 0.1, 0.05])[0]
        is_return = random.random() < 0.03  # small % of rows are returns (negative qty)
        if is_return:
            qty = -abs(qty)
        sales = round(unit_price * qty * (1 - discount), 2)
        # cost isn't affected by discount - the business still pays full cost
        # even when the sale price is discounted, so heavy discounts really do eat margin
        unit_cost = unit_price * cost_ratio_map[subcat] * np.random.uniform(0.95, 1.05)
        profit = round(sales - (unit_cost * qty) if qty > 0 else sales * 0.6, 2)

        # randomly mess up category text a bit to simulate a messy real export
        cat_dirty = cat
        if random.random() < 0.08:
            cat_dirty = cat.lower()
        if random.random() < 0.05:
            cat_dirty = f" {cat} "

        # randomly use a different date format, same reason as above
        if random.random() < 0.1:
            order_date_str = order_date.strftime("%d-%m-%Y")
        else:
            order_date_str = order_date.strftime("%Y-%m-%d")

        rows.append({
            "order_id": order_id,
            "order_date": order_date_str,
            "ship_date": ship_date.strftime("%Y-%m-%d"),
            "ship_mode": ship_mode,
            "customer_id": customer,
            "region": region if random.random() > 0.02 else None,
            "segment": segment,
            "category": cat_dirty,
            "sub_category": subcat,
            "quantity": int(qty),
            "unit_price": round(unit_price, 2),
            "discount": discount,
            "sales": sales,
            "profit": profit,
        })

df = pd.DataFrame(rows)

# add some duplicate rows on purpose, real exports usually have a few of these
dupes = df.sample(frac=0.01, random_state=1)
df = pd.concat([df, dupes], ignore_index=True)

# and a few nulls in sales, also on purpose
null_idx = df.sample(frac=0.005, random_state=2).index
df.loc[null_idx, "sales"] = np.nan

df = df.sample(frac=1, random_state=3).reset_index(drop=True)

df.to_csv("/home/claude/retail-analytics-dashboard/data/raw_sales_export.csv", index=False)
print(f"Generated {len(df)} rows -> data/raw_sales_export.csv")
print(df.head(3).to_string())
