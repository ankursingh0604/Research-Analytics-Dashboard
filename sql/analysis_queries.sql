-- Retail Sales Analytics — business questions
-- Run against data/sales.db (SQLite)

-- Q1: Monthly revenue trend with month-over-month growth %
-- used LAG() to compare each month to the one before it
WITH monthly AS (
    SELECT
        order_month,
        SUM(sales) AS revenue,
        SUM(profit) AS profit
    FROM sales
    WHERE is_return = 0
    GROUP BY order_month
)
SELECT
    order_month,
    ROUND(revenue, 2) AS revenue,
    ROUND(profit, 2) AS profit,
    ROUND(
        100.0 * (revenue - LAG(revenue) OVER (ORDER BY order_month))
        / LAG(revenue) OVER (ORDER BY order_month), 1
    ) AS mom_growth_pct
FROM monthly
ORDER BY order_month;


-- Q2: Top 5 sub-categories by profit margin
-- (looking at margin instead of just revenue, since a sub-category can sell
-- a lot and still have a bad margin)
SELECT
    sub_category,
    ROUND(SUM(sales), 2) AS total_revenue,
    ROUND(SUM(profit), 2) AS total_profit,
    ROUND(100.0 * SUM(profit) / NULLIF(SUM(sales), 0), 1) AS profit_margin_pct
FROM sales
WHERE is_return = 0
GROUP BY sub_category
ORDER BY profit_margin_pct DESC
LIMIT 5;


-- Q3: Regional performance, ranked by revenue
SELECT
    region,
    ROUND(SUM(sales), 2) AS revenue,
    ROUND(SUM(profit), 2) AS profit,
    RANK() OVER (ORDER BY SUM(sales) DESC) AS revenue_rank
FROM sales
WHERE is_return = 0
GROUP BY region
ORDER BY revenue_rank;


-- Q4: Simple cohort retention - of customers who first ordered in a given
-- month, how many placed another order later on?
WITH first_orders AS (
    SELECT customer_id, MIN(order_month) AS cohort_month
    FROM sales
    GROUP BY customer_id
),
customer_months AS (
    SELECT DISTINCT customer_id, order_month
    FROM sales
)
SELECT
    f.cohort_month,
    COUNT(DISTINCT f.customer_id) AS cohort_size,
    COUNT(DISTINCT CASE WHEN cm.order_month > f.cohort_month THEN cm.customer_id END) AS repeat_customers,
    ROUND(
        100.0 * COUNT(DISTINCT CASE WHEN cm.order_month > f.cohort_month THEN cm.customer_id END)
        / COUNT(DISTINCT f.customer_id), 1
    ) AS repeat_rate_pct
FROM first_orders f
JOIN customer_months cm ON cm.customer_id = f.customer_id
GROUP BY f.cohort_month
ORDER BY f.cohort_month;
-- note: "repeat" here just means "ordered again at any point later", not
-- within a fixed window, so the rate looks a bit generous


-- Q5: Does discounting actually hurt margin? bucket discount levels and compare
SELECT
    CASE
        WHEN discount = 0 THEN '0% (no discount)'
        WHEN discount <= 0.1 THEN '1-10%'
        WHEN discount <= 0.2 THEN '11-20%'
        ELSE '21%+'
    END AS discount_bucket,
    COUNT(*) AS line_items,
    ROUND(AVG(100.0 * profit / NULLIF(sales, 0)), 1) AS avg_margin_pct,
    ROUND(SUM(sales), 2) AS total_revenue
FROM sales
WHERE is_return = 0 AND sales > 0
GROUP BY discount_bucket
ORDER BY MIN(discount);


-- Q6: Return rate by category, as a % of that category's own volume
SELECT
    category,
    COUNT(*) AS total_line_items,
    SUM(CASE WHEN is_return = 1 THEN 1 ELSE 0 END) AS returns,
    ROUND(100.0 * SUM(CASE WHEN is_return = 1 THEN 1 ELSE 0 END) / COUNT(*), 1) AS return_rate_pct
FROM sales
GROUP BY category
ORDER BY return_rate_pct DESC;


-- Q7: Top 10 customers by lifetime value
SELECT
    customer_id,
    region,
    segment,
    order_count,
    ROUND(lifetime_value, 2) AS lifetime_value,
    ROUND(lifetime_value / order_count, 2) AS avg_order_value
FROM (
    SELECT
        s.customer_id,
        c.region,
        c.segment,
        COUNT(DISTINCT s.order_id) AS order_count,
        SUM(s.sales) AS lifetime_value
    FROM sales s
    JOIN customers c ON c.customer_id = s.customer_id
    WHERE s.is_return = 0
    GROUP BY s.customer_id, c.region, c.segment
)
ORDER BY lifetime_value DESC
LIMIT 10;
