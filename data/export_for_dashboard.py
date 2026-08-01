import sqlite3
import pandas as pd
import json

conn = sqlite3.connect("/home/claude/retail-analytics-dashboard/data/sales.db")

# same queries as in sql/analysis_queries.sql, just running them here so the
# results can be saved as JSON for the dashboard
queries = {
    "monthly_trend": """
        WITH monthly AS (
            SELECT order_month, SUM(sales) AS revenue, SUM(profit) AS profit
            FROM sales WHERE is_return = 0 GROUP BY order_month
        )
        SELECT order_month, ROUND(revenue,2) revenue, ROUND(profit,2) profit
        FROM monthly ORDER BY order_month
    """,
    "margin_by_subcat": """
        SELECT sub_category, ROUND(SUM(sales),2) total_revenue, ROUND(SUM(profit),2) total_profit,
               ROUND(100.0*SUM(profit)/NULLIF(SUM(sales),0),1) profit_margin_pct
        FROM sales WHERE is_return = 0 GROUP BY sub_category ORDER BY profit_margin_pct DESC
    """,
    "regional": """
        SELECT region, ROUND(SUM(sales),2) revenue, ROUND(SUM(profit),2) profit,
               RANK() OVER (ORDER BY SUM(sales) DESC) revenue_rank
        FROM sales WHERE is_return = 0 GROUP BY region ORDER BY revenue_rank
    """,
    "discount_vs_margin": """
        SELECT CASE WHEN discount=0 THEN '0%' WHEN discount<=0.1 THEN '1-10%'
                    WHEN discount<=0.2 THEN '11-20%' ELSE '21%+' END discount_bucket,
               COUNT(*) line_items,
               ROUND(AVG(100.0*profit/NULLIF(sales,0)),1) avg_margin_pct,
               ROUND(SUM(sales),2) total_revenue
        FROM sales WHERE is_return=0 AND sales>0 GROUP BY discount_bucket ORDER BY MIN(discount)
    """,
    "return_rate": """
        SELECT category, COUNT(*) total_line_items,
               SUM(CASE WHEN is_return=1 THEN 1 ELSE 0 END) returns,
               ROUND(100.0*SUM(CASE WHEN is_return=1 THEN 1 ELSE 0 END)/COUNT(*),1) return_rate_pct
        FROM sales GROUP BY category ORDER BY return_rate_pct DESC
    """,
    "top_customers": """
        SELECT customer_id, region, segment, order_count, ROUND(lifetime_value,2) lifetime_value,
               ROUND(lifetime_value/order_count,2) avg_order_value
        FROM (
            SELECT s.customer_id, c.region, c.segment, COUNT(DISTINCT s.order_id) order_count,
                   SUM(s.sales) lifetime_value
            FROM sales s JOIN customers c ON c.customer_id = s.customer_id
            WHERE s.is_return = 0 GROUP BY s.customer_id, c.region, c.segment
        ) ORDER BY lifetime_value DESC LIMIT 10
    """,
    "segment_summary": """
        SELECT segment, ROUND(SUM(sales),2) revenue, ROUND(SUM(profit),2) profit,
               COUNT(DISTINCT customer_id) customers
        FROM sales WHERE is_return=0 GROUP BY segment ORDER BY revenue DESC
    """,
}

output = {}
for name, q in queries.items():
    df = pd.read_sql(q, conn)
    output[name] = df.to_dict(orient="records")

kpi_df = pd.read_sql("""
    SELECT ROUND(SUM(sales),2) total_revenue, ROUND(SUM(profit),2) total_profit,
           COUNT(DISTINCT order_id) total_orders, COUNT(DISTINCT customer_id) total_customers,
           ROUND(100.0*SUM(profit)/SUM(sales),1) overall_margin_pct
    FROM sales WHERE is_return = 0
""", conn)
output["kpis"] = kpi_df.to_dict(orient="records")[0]

with open("/home/claude/retail-analytics-dashboard/dashboard/data.json", "w") as f:
    json.dump(output, f, indent=2)

print("Exported dashboard data.json")
print(json.dumps(output["kpis"], indent=2))
