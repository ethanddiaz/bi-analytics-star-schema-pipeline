import json
import os
import duckdb
import pandas as pd

from src.load_gold_dw import DW_PATH
from src.transform_silver import SILVER_DIR


def query_executive_analytics(location: str = "ALL", drink_type: str = "ALL") -> dict:
    conn = duckdb.connect(DW_PATH, read_only=True)

    where_clauses = ["1=1"]
    params = []
    if location != "ALL":
        where_clauses.append("l.location_name = ?")
        params.append(location)
    if drink_type != "ALL":
        where_clauses.append("p.drink_type = ?")
        params.append(drink_type)
    where_sql = " AND ".join(where_clauses)

    # 1. KPIs filtrados
    kpi_sql = f"""
        SELECT
            COALESCE(SUM(f.units_sold), 0) AS total_units,
            COALESCE(SUM(f.gross_revenue_cop), 0) AS gross_revenue_cop,
            COALESCE(SUM(f.cogs_cop), 0) AS cogs_cop,
            COALESCE(SUM(f.promo_discount_cop), 0) AS promo_discount_cop,
            COALESCE(SUM(f.net_profit_cop), 0) AS operating_profit_cop,
            COALESCE(ROUND(SUM(f.volume_served_oz) / 892.69, 1), 0) AS boxes_consumed
        FROM fact_sales f
        JOIN dim_location l ON f.location_key = l.location_key
        JOIN dim_product p ON f.product_key = p.product_key
        WHERE {where_sql}
    """
    kpis = conn.execute(kpi_sql, params).fetchdf().iloc[0].to_dict()

    # Mermas filtradas por sede
    waste_where = "m.is_shrinkage_loss"
    waste_params = []
    if location != "ALL":
        waste_where += " AND l.location_name = ?"
        waste_params.append(location)
    waste_loss = conn.execute(
        f"""SELECT COALESCE(SUM(m.financial_value_cop), 0) AS loss
            FROM fact_inventory_movements m
            JOIN dim_location l ON m.location_key = l.location_key
            WHERE {waste_where}""",
        waste_params,
    ).fetchone()[0]

    kpis["shrinkage_loss_cop"] = int(waste_loss)
    kpis["real_net_profit_cop"] = int(kpis["operating_profit_cop"]) - int(waste_loss)
    kpis["net_margin_pct"] = (
        round((kpis["real_net_profit_cop"] / kpis["gross_revenue_cop"]) * 100.0, 2)
        if kpis["gross_revenue_cop"] > 0
        else 0.0
    )

    # 2. Tendencia Mensual (6 meses: Junio a Diciembre)
    monthly_sql = f"""
        SELECT
            d.year || '-' || LPAD(CAST(d.month AS VARCHAR), 2, '0') AS year_month,
            d.month_name,
            SUM(f.units_sold) AS units_sold,
            SUM(f.gross_revenue_cop) AS gross_revenue_cop,
            SUM(f.net_profit_cop) AS net_profit_cop
        FROM fact_sales f
        JOIN dim_date d ON f.date_key = d.date_key
        JOIN dim_location l ON f.location_key = l.location_key
        JOIN dim_product p ON f.product_key = p.product_key
        WHERE {where_sql}
        GROUP BY d.year, d.month, d.month_name
        ORDER BY d.year, d.month
    """
    monthly_df = conn.execute(monthly_sql, params).fetchdf()

    # 3. Análisis de Elasticidad Promo 2x (Lunes-Miércoles vs Jueves-Domingo en Con Licor)
    elasticity_sql = f"""
        SELECT
            CASE WHEN d.is_promo_lmx_day THEN 'Lunes a Miércoles (Promo 2x)' ELSE 'Jueves a Domingo (Regular)' END AS day_segment,
            COUNT(DISTINCT d.full_date) AS active_days,
            SUM(f.units_sold) AS total_units,
            ROUND(SUM(f.units_sold) * 1.0 / NULLIF(COUNT(DISTINCT d.full_date), 0), 1) AS avg_daily_units,
            SUM(f.gross_revenue_cop) AS gross_revenue_cop,
            SUM(f.net_profit_cop) AS net_profit_cop,
            ROUND(SUM(f.net_profit_cop) * 1.0 / NULLIF(COUNT(DISTINCT d.full_date), 0), 0) AS avg_daily_profit_cop,
            ROUND(SUM(f.net_profit_cop) * 100.0 / NULLIF(SUM(f.gross_revenue_cop), 0), 2) AS margin_pct
        FROM fact_sales f
        JOIN dim_date d ON f.date_key = d.date_key
        JOIN dim_location l ON f.location_key = l.location_key
        JOIN dim_product p ON f.product_key = p.product_key
        WHERE p.drink_type = 'Con Licor' {"AND l.location_name = ?" if location != "ALL" else ""}
        GROUP BY 1
        ORDER BY 1
    """
    el_params = [location] if location != "ALL" else []
    elasticity_df = conn.execute(elasticity_sql, el_params).fetchdf()

    # 4. Vistas globales de Pareto, Scorecard por Sede y Tendencia Diaria (últimos 45 días)
    pareto_df = conn.execute("SELECT * FROM vw_product_pareto_80_20").fetchdf()
    scorecard_df = conn.execute("SELECT * FROM vw_location_bi_scorecard").fetchdf()
    daily_df = conn.execute("SELECT * FROM vw_daily_executive_trends ORDER BY full_date DESC LIMIT 45").fetchdf()
    daily_df = daily_df.sort_values("full_date")
    daily_df["full_date"] = daily_df["full_date"].astype(str)

    # 5. Desglose de costos de inventario por categoría (Líquido, Dulces, Vasos Icopor)
    supply_spend_df = conn.execute(
        """
        SELECT
            s.variant_group AS category,
            s.supply_name,
            SUM(CASE WHEN m.movement_type = 'COMPRA_BODEGA' THEN m.package_qty ELSE 0 END) AS purchased_pkgs,
            SUM(CASE WHEN m.movement_type = 'COMPRA_BODEGA' THEN m.financial_value_cop ELSE 0 END) AS purchased_cop,
            SUM(CASE WHEN m.is_shrinkage_loss THEN m.financial_value_cop ELSE 0 END) AS shrinkage_cop
        FROM fact_inventory_movements m
        JOIN dim_supply s ON m.supply_key = s.supply_key
        GROUP BY 1, 2
        ORDER BY purchased_cop DESC
        """
    ).fetchdf()

    dq_df = conn.execute(
        open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sql", "03_data_quality_assertions.sql"), encoding="utf-8").read()
    ).fetchdf()

    conn.close()

    audit_path = os.path.join(SILVER_DIR, "etl_audit_log.json")
    audit_log = json.load(open(audit_path, encoding="utf-8")) if os.path.exists(audit_path) else {}

    return {
        "kpis": {k: (int(v) if isinstance(v, (int,)) else float(v)) for k, v in kpis.items()},
        "monthly_trends": monthly_df.to_dict(orient="records"),
        "daily_trends": daily_df.to_dict(orient="records"),
        "pareto_skus": pareto_df.to_dict(orient="records"),
        "location_scorecard": scorecard_df.to_dict(orient="records"),
        "promo_elasticity": elasticity_df.to_dict(orient="records"),
        "supply_spend": supply_spend_df.to_dict(orient="records"),
        "data_quality": {
            "audit_log": audit_log,
            "sql_assertions": dq_df.to_dict(orient="records"),
        },
    }
