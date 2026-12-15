-- ============================================================================
-- DATA QUALITY GATES (AUDITORÍA AUTOMÁTICA DEL DATA WAREHOUSE)
-- ============================================================================

SELECT
    'Orphan Foreign Keys in fact_sales' AS check_name,
    COUNT(*) AS failed_rows
FROM fact_sales f
LEFT JOIN dim_date d ON f.date_key = d.date_key
LEFT JOIN dim_location l ON f.location_key = l.location_key
LEFT JOIN dim_product p ON f.product_key = p.product_key
WHERE d.date_key IS NULL OR l.location_key IS NULL OR p.product_key IS NULL

UNION ALL

SELECT
    'Negative Revenue, COGS or Units in fact_sales' AS check_name,
    COUNT(*) AS failed_rows
FROM fact_sales
WHERE units_sold <= 0 OR gross_revenue_cop < 0 OR cogs_cop < 0

UNION ALL

SELECT
    'Accounting Equation Mismatch (Rev - COGS != Profit)' AS check_name,
    COUNT(*) AS failed_rows
FROM fact_sales
WHERE (gross_revenue_cop - cogs_cop) <> net_profit_cop

UNION ALL

SELECT
    'Orphan Foreign Keys in fact_inventory_movements' AS check_name,
    COUNT(*) AS failed_rows
FROM fact_inventory_movements m
LEFT JOIN dim_date d ON m.date_key = d.date_key
LEFT JOIN dim_location l ON m.location_key = l.location_key
LEFT JOIN dim_supply s ON m.supply_key = s.supply_key
WHERE d.date_key IS NULL OR l.location_key IS NULL OR s.supply_key IS NULL;
