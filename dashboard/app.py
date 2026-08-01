import streamlit as st
import pandas as pd
import sqlite3
import plotly.express as px
import os

st.set_page_config(page_title="Retail Sales Analytics", layout="wide", page_icon="📊")

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "sales.db")


@st.cache_data
def load_query(q):
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql(q, conn)
    conn.close()
    return df


st.title("📊 Retail Sales Analytics")
st.caption("2023–2025 · Cleaned from a raw multi-format export · SQLite + Streamlit")

# ---------- Filters ----------
regions_df = load_query("SELECT DISTINCT region FROM sales ORDER BY region")
seg_df = load_query("SELECT DISTINCT segment FROM sales ORDER BY segment")

col_f1, col_f2 = st.columns(2)
with col_f1:
    region_filter = st.multiselect("Region", regions_df["region"].tolist(), default=regions_df["region"].tolist())
with col_f2:
    segment_filter = st.multiselect("Segment", seg_df["segment"].tolist(), default=seg_df["segment"].tolist())

region_sql = "'" + "','".join(region_filter) + "'" if region_filter else "''"
segment_sql = "'" + "','".join(segment_filter) + "'" if segment_filter else "''"
where_clause = f"WHERE is_return = 0 AND region IN ({region_sql}) AND segment IN ({segment_sql})"

# ---------- KPIs ----------
kpi = load_query(f"""
    SELECT ROUND(SUM(sales),2) revenue, ROUND(SUM(profit),2) profit,
           COUNT(DISTINCT order_id) orders, COUNT(DISTINCT customer_id) customers,
           ROUND(100.0*SUM(profit)/NULLIF(SUM(sales),0),1) margin
    FROM sales {where_clause}
""").iloc[0]

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Revenue", f"${kpi['revenue']:,.0f}")
k2.metric("Profit", f"${kpi['profit']:,.0f}")
k3.metric("Margin", f"{kpi['margin']}%")
k4.metric("Orders", f"{kpi['orders']:,}")
k5.metric("Customers", f"{kpi['customers']:,}")

st.divider()

# ---------- Monthly trend ----------
monthly = load_query(f"""
    SELECT order_month, SUM(sales) revenue, SUM(profit) profit
    FROM sales {where_clause} GROUP BY order_month ORDER BY order_month
""")
fig1 = px.line(monthly, x="order_month", y=["revenue", "profit"], markers=True,
                title="Monthly Revenue & Profit Trend")
fig1.update_layout(legend_title_text="", xaxis_title="", yaxis_title="$")
st.plotly_chart(fig1, use_container_width=True)

col_a, col_b = st.columns(2)

with col_a:
    margin_df = load_query(f"""
        SELECT sub_category, ROUND(100.0*SUM(profit)/NULLIF(SUM(sales),0),1) margin_pct,
               ROUND(SUM(sales),2) revenue
        FROM sales {where_clause} GROUP BY sub_category ORDER BY margin_pct DESC
    """)
    fig2 = px.bar(margin_df, x="sub_category", y="margin_pct",
                  title="Profit Margin by Sub-Category", color="margin_pct",
                  color_continuous_scale="Tealgrn")
    fig2.update_layout(xaxis_title="", yaxis_title="Margin %", coloraxis_showscale=False)
    st.plotly_chart(fig2, use_container_width=True)

with col_b:
    discount_df = load_query(f"""
        SELECT CASE WHEN discount=0 THEN '0%' WHEN discount<=0.1 THEN '1-10%'
                    WHEN discount<=0.2 THEN '11-20%' ELSE '21%+' END discount_bucket,
               ROUND(AVG(100.0*profit/NULLIF(sales,0)),1) avg_margin_pct
        FROM sales {where_clause} AND sales > 0
        GROUP BY discount_bucket ORDER BY MIN(discount)
    """)
    fig3 = px.bar(discount_df, x="discount_bucket", y="avg_margin_pct",
                  title="Discount Level vs. Average Margin", color="avg_margin_pct",
                  color_continuous_scale="Oranges_r")
    fig3.update_layout(xaxis_title="Discount", yaxis_title="Avg margin %", coloraxis_showscale=False)
    st.plotly_chart(fig3, use_container_width=True)

col_c, col_d = st.columns(2)

with col_c:
    regional_df = load_query(f"""
        SELECT region, SUM(sales) revenue, SUM(profit) profit
        FROM sales {where_clause} GROUP BY region ORDER BY revenue DESC
    """)
    fig4 = px.bar(regional_df, x="region", y=["revenue", "profit"], barmode="group",
                  title="Revenue & Profit by Region")
    fig4.update_layout(xaxis_title="", yaxis_title="$", legend_title_text="")
    st.plotly_chart(fig4, use_container_width=True)

with col_d:
    # region/segment filters don't apply to the return-rate table below on purpose,
    # since return rate should reflect the whole category not just the filtered slice
    top_cust = load_query(f"""
        SELECT s.customer_id, SUM(s.sales) ltv
        FROM sales s
        {where_clause}
        GROUP BY s.customer_id ORDER BY ltv DESC LIMIT 10
    """)
    fig5 = px.bar(top_cust.sort_values("ltv"), x="ltv", y="customer_id", orientation="h",
                  title="Top 10 Customers by Lifetime Value")
    fig5.update_layout(xaxis_title="$", yaxis_title="")
    st.plotly_chart(fig5, use_container_width=True)

st.divider()
st.subheader("Return rate by category")
return_df = load_query("""
    SELECT category, COUNT(*) line_items, SUM(is_return) returns,
           ROUND(100.0*SUM(is_return)/COUNT(*),1) return_rate_pct
    FROM sales GROUP BY category ORDER BY return_rate_pct DESC
""")
st.dataframe(return_df, use_container_width=True, hide_index=True)

st.caption("Data cleaned from a raw multi-format export — see data/clean_and_load.py for the pipeline "
           "(duplicate removal, mixed-date-format parsing, category normalization, region backfill).")
