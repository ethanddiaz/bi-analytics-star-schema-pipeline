-- ============================================================================
-- VISTAS ANALÍTICAS OLAP (WINDOW FUNCTIONS, PARETO 80/20, ELASTICIDAD PROMO)
-- ============================================================================

-- 1. SERIE DIARIA CON MEDIA MÓVIL 7 DÍAS Y CRECIMIENTO SEMANAL (WoW)
CREATE OR REPLACE VIEW vw_daily_executive_trends AS
WITH daily_agg AS (
    SELECT
        d.full_date,
        d.day_name,
        d.is_promo_lmx_day,
        d.is_weekend,
        SUM(f.units_sold) AS units_sold,
        SUM(f.gross_revenue_cop) AS gross_revenue_cop,
        SUM(f.cogs_cop) AS cogs_cop,
        SUM(f.promo_discount_cop) AS promo_discount_cop,
        SUM(f.net_profit_cop) AS net_profit_cop
    FROM fact_sales f
    JOIN dim_date d ON f.date_key = d.date_key
    GROUP BY 1, 2, 3, 4
)
SELECT
    full_date,
    day_name,
    is_promo_lmx_day,
    is_weekend,
    units_sold,
    gross_revenue_cop,
    cogs_cop,
    promo_discount_cop,
    net_profit_cop,
    ROUND(AVG(net_profit_cop) OVER (
        ORDER BY full_date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
    ), 0) AS moving_avg_7d_profit,
    LAG(net_profit_cop, 7) OVER (ORDER BY full_date) AS prev_week_same_day_profit,
    ROUND(
        CASE
            WHEN LAG(net_profit_cop, 7) OVER (ORDER BY full_date) > 0
            THEN ((net_profit_cop - LAG(net_profit_cop, 7) OVER (ORDER BY full_date)) * 100.0)
                 / LAG(net_profit_cop, 7) OVER (ORDER BY full_date)
            ELSE 0.0
        END, 2
    ) AS wow_profit_growth_pct
FROM daily_agg
ORDER BY full_date;

-- 2. ANÁLISIS PARETO 80/20 POR SKU (TAMAÑO + VARIANTE)
CREATE OR REPLACE VIEW vw_product_pareto_80_20 AS
WITH sku_metrics AS (
    SELECT
        p.sku_code,
        p.size_oz,
        p.drink_type,
        SUM(f.units_sold) AS total_units,
        SUM(f.gross_revenue_cop) AS total_revenue_cop,
        SUM(f.cogs_cop) AS total_cogs_cop,
        SUM(f.net_profit_cop) AS total_profit_cop,
        ROUND(SUM(f.net_profit_cop) * 100.0 / NULLIF(SUM(f.gross_revenue_cop), 0), 2) AS margin_pct
    FROM fact_sales f
    JOIN dim_product p ON f.product_key = p.product_key
    GROUP BY 1, 2, 3
),
ranked AS (
    SELECT
        *,
        SUM(total_profit_cop) OVER () AS grand_total_profit,
        SUM(total_profit_cop) OVER (
            ORDER BY total_profit_cop DESC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS cumulative_profit_cop,
        RANK() OVER (ORDER BY total_profit_cop DESC) AS profit_rank
    FROM sku_metrics
)
SELECT
    profit_rank,
    sku_code,
    size_oz,
    drink_type,
    total_units,
    total_revenue_cop,
    total_cogs_cop,
    total_profit_cop,
    margin_pct,
    ROUND(cumulative_profit_cop * 100.0 / NULLIF(grand_total_profit, 0), 2) AS cumulative_profit_pct,
    CASE
        WHEN (cumulative_profit_cop - total_profit_cop) * 100.0 / NULLIF(grand_total_profit, 0) < 80.0
        THEN 'Clase A (Top 80% Utilidad)'
        ELSE 'Clase B/C (Cola 20%)'
    END AS pareto_class
FROM ranked
ORDER BY profit_rank;

-- 3. SCORECARD POR SEDE + EFICIENCIA DE MERMAS (SHRINKAGE RATE)
CREATE OR REPLACE VIEW vw_location_bi_scorecard AS
WITH sales_loc AS (
    SELECT
        l.location_key,
        l.location_name,
        l.zone_type,
        l.monthly_box_quota,
        l.target_margin_pct,
        SUM(f.units_sold) AS total_units,
        ROUND(SUM(f.volume_served_oz) / 892.69, 1) AS boxes_equivalent_consumed,
        SUM(f.gross_revenue_cop) AS gross_revenue_cop,
        SUM(f.cogs_cop) AS cogs_cop,
        SUM(f.promo_discount_cop) AS promo_discount_cop,
        SUM(f.net_profit_cop) AS operating_profit_cop
    FROM fact_sales f
    JOIN dim_location l ON f.location_key = l.location_key
    GROUP BY 1, 2, 3, 4, 5
),
inv_loc AS (
    SELECT
        location_key,
        SUM(CASE WHEN movement_type = 'COMPRA_BODEGA' THEN financial_value_cop ELSE 0 END) AS total_purchases_cop,
        SUM(CASE WHEN is_shrinkage_loss THEN financial_value_cop ELSE 0 END) AS shrinkage_loss_cop
    FROM fact_inventory_movements
    GROUP BY 1
)
SELECT
    s.location_name,
    s.zone_type,
    s.monthly_box_quota,
    s.total_units,
    s.boxes_equivalent_consumed,
    s.gross_revenue_cop,
    s.cogs_cop,
    s.promo_discount_cop,
    COALESCE(i.shrinkage_loss_cop, 0) AS shrinkage_loss_cop,
    (s.operating_profit_cop - COALESCE(i.shrinkage_loss_cop, 0)) AS real_net_profit_cop,
    ROUND((s.operating_profit_cop - COALESCE(i.shrinkage_loss_cop, 0)) * 100.0 / NULLIF(s.gross_revenue_cop, 0), 2) AS net_margin_pct,
    s.target_margin_pct,
    ROUND(COALESCE(i.shrinkage_loss_cop, 0) * 100.0 / NULLIF(i.total_purchases_cop, 0), 2) AS shrinkage_rate_pct
FROM sales_loc s
LEFT JOIN inv_loc i ON s.location_key = i.location_key
ORDER BY real_net_profit_cop DESC;
