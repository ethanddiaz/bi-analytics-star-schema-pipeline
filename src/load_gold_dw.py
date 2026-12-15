import os
import duckdb
import pandas as pd

from src.extract_bronze import (
    BASE_DIR,
    LOCATIONS_META,
    PRICING_CATALOG,
    SUPPLIES_META,
    compute_standard_unit_cogs,
)
from src.transform_silver import SILVER_DIR

GOLD_DIR = os.path.join(BASE_DIR, "data", "gold")
PBI_DIR = os.path.join(GOLD_DIR, "powerbi_star_schema")
DW_PATH = os.path.join(GOLD_DIR, "granizados_dw.duckdb")
SQL_DIR = os.path.join(BASE_DIR, "sql")

SPANISH_DAYS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
SPANISH_MONTHS = [
    "", "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
    "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
]


def _get_variant_group(supply_name: str) -> str:
    if supply_name == "Liquido para granizados":
        return "Con/Sin Licor"
    if supply_name.startswith("Vaso Icopor"):
        return "Vasos"
    return "Dulces"


def load_silver_to_gold_dw() -> dict:
    os.makedirs(GOLD_DIR, exist_ok=True)
    os.makedirs(PBI_DIR, exist_ok=True)

    if os.path.exists(DW_PATH):
        os.remove(DW_PATH)

    sales_df = pd.read_parquet(os.path.join(SILVER_DIR, "clean_sales.parquet"))
    inv_df = pd.read_parquet(os.path.join(SILVER_DIR, "clean_inventory_events.parquet"))

    conn = duckdb.connect(DW_PATH)

    # 1. Ejecutar DDL del Esquema en Estrella
    with open(os.path.join(SQL_DIR, "01_ddl_star_schema.sql"), "r", encoding="utf-8") as f:
        conn.execute(f.read())

    # 2. Poblar dim_date (todas las fechas únicas de ventas e inventario)
    all_dates = pd.to_datetime(
        pd.concat([sales_df["sale_date"], inv_df["event_date"]]).unique()
    ).sort_values()

    dim_date_rows = []
    for dt in all_dates:
        d_key = int(dt.strftime("%Y%m%d"))
        wd = int(dt.weekday())
        dim_date_rows.append({
            "date_key": d_key,
            "full_date": dt.strftime("%Y-%m-%d"),
            "year": int(dt.year),
            "quarter": int((dt.month - 1) // 3 + 1),
            "month": int(dt.month),
            "month_name": SPANISH_MONTHS[dt.month],
            "week_of_year": int(dt.isocalendar().week),
            "day_of_month": int(dt.day),
            "day_of_week_num": wd,
            "day_name": SPANISH_DAYS[wd],
            "is_weekend": wd >= 4,
            "is_promo_lmx_day": wd in (0, 1, 2),
            "is_payday_window": dt.day in (14, 15, 16, 29, 30, 31),
        })
    dim_date_df = pd.DataFrame(dim_date_rows)
    conn.register("tmp_dim_date", dim_date_df)
    conn.execute("INSERT INTO dim_date SELECT * FROM tmp_dim_date")

    # 3. Poblar dim_location
    dim_loc_rows = [
        {
            "location_key": idx + 1,
            "location_name": loc,
            "zone_type": zone,
            "monthly_box_quota": quota,
            "target_margin_pct": target_m,
        }
        for idx, (loc, zone, quota, target_m) in enumerate(LOCATIONS_META)
    ]
    dim_loc_df = pd.DataFrame(dim_loc_rows)
    conn.register("tmp_dim_loc", dim_loc_df)
    conn.execute("INSERT INTO dim_location SELECT * FROM tmp_dim_loc")

    # 4. Poblar dim_product
    dim_prod_rows = []
    for idx, (sz, vol, d_type, reg_p, promo_p) in enumerate(PRICING_CATALOG):
        prefix = "LIC" if d_type == "Con Licor" else "SIN"
        dim_prod_rows.append({
            "product_key": idx + 1,
            "sku_code": f"GRN-{sz.upper()}-{prefix}",
            "size_oz": sz,
            "volume_oz": float(vol),
            "drink_type": d_type,
            "regular_unit_price_cop": int(reg_p),
            "promo_2x_pair_price_cop": int(promo_p) if promo_p is not None else None,
            "standard_unit_cogs_cop": compute_standard_unit_cogs(sz, d_type),
            "foam_cup_sku": f"Vaso Icopor {sz}",
        })
    dim_prod_df = pd.DataFrame(dim_prod_rows)
    conn.register("tmp_dim_prod", dim_prod_df)
    conn.execute("INSERT INTO dim_product SELECT * FROM tmp_dim_prod")

    # 5. Poblar dim_supply
    dim_sup_rows = [
        {
            "supply_key": idx + 1,
            "supply_name": sup,
            "category": cat,
            "variant_group": _get_variant_group(sup),
            "purchase_unit": p_unit,
            "consumption_unit": c_unit,
            "yield_per_purchase_unit": float(yld),
            "standard_unit_cost_cop": int(cost),
        }
        for idx, (sup, cat, p_unit, c_unit, yld, cost) in enumerate(SUPPLIES_META)
    ]
    dim_sup_df = pd.DataFrame(dim_sup_rows)
    conn.register("tmp_dim_sup", dim_sup_df)
    conn.execute("INSERT INTO dim_supply SELECT * FROM tmp_dim_sup")

    # 6. Poblar fact_sales con surrogate keys
    loc_key_map = dict(zip(dim_loc_df["location_name"], dim_loc_df["location_key"]))
    prod_key_map = {
        (r["size_oz"], r["drink_type"]): r["product_key"]
        for _, r in dim_prod_df.iterrows()
    }

    fact_sales_df = pd.DataFrame({
        "sale_sk": range(1, len(sales_df) + 1),
        "transaction_id": sales_df["transaction_id"],
        "date_key": pd.to_datetime(sales_df["sale_date"]).dt.strftime("%Y%m%d").astype(int),
        "location_key": sales_df["location_name"].map(loc_key_map),
        "product_key": [
            prod_key_map[(sz, dt)] for sz, dt in zip(sales_df["size_oz"], sales_df["drink_type"])
        ],
        "units_sold": sales_df["units_sold"].astype(int),
        "volume_served_oz": sales_df["volume_served_oz"].astype(float),
        "is_promo_applied": sales_df["is_promo_applied"].astype(bool),
        "promo_discount_cop": sales_df["promo_discount_cop"].astype(int),
        "addon_revenue_cop": sales_df["addon_revenue_cop"].astype(int),
        "gross_revenue_cop": sales_df["gross_revenue_cop"].astype(int),
        "cogs_cop": sales_df["cogs_cop"].astype(int),
        "net_profit_cop": sales_df["net_profit_cop"].astype(int),
    })
    conn.register("tmp_fact_sales", fact_sales_df)
    conn.execute("INSERT INTO fact_sales SELECT * FROM tmp_fact_sales")

    # 7. Poblar fact_inventory_movements
    sup_key_map = dict(zip(dim_sup_df["supply_name"], dim_sup_df["supply_key"]))
    fact_inv_df = pd.DataFrame({
        "movement_sk": range(1, len(inv_df) + 1),
        "event_id": inv_df["event_id"],
        "date_key": pd.to_datetime(inv_df["event_date"]).dt.strftime("%Y%m%d").astype(int),
        "location_key": inv_df["location_name"].map(loc_key_map),
        "supply_key": inv_df["supply_name"].map(sup_key_map),
        "movement_type": inv_df["movement_type"],
        "batch_invoice_ref": inv_df["batch_ref"],
        "expiration_date": inv_df["expiration_date"],
        "package_qty": inv_df["package_qty"].astype(float),
        "consumption_units_qty": inv_df["consumption_units_qty"].astype(float),
        "financial_value_cop": inv_df["financial_value_cop"].astype(int),
        "is_shrinkage_loss": inv_df["is_shrinkage_loss"].astype(bool),
    })
    conn.register("tmp_fact_inv", fact_inv_df)
    conn.execute("INSERT INTO fact_inventory_movements SELECT * FROM tmp_fact_inv")

    # 8. Crear Vistas Analíticas OLAP
    with open(os.path.join(SQL_DIR, "02_analytical_kpis.sql"), "r", encoding="utf-8") as f:
        conn.execute(f.read())

    # 9. Ejecutar Data Quality Gates SQL
    with open(os.path.join(SQL_DIR, "03_data_quality_assertions.sql"), "r", encoding="utf-8") as f:
        dq_results = conn.execute(f.read()).fetchdf()

    failed_checks = dq_results[dq_results["failed_rows"] > 0]
    if not failed_checks.empty:
        conn.close()
        raise RuntimeError(f"Data Quality Gate Failed:\n{failed_checks}")

    # 10. Exportar paquete Star Schema CSV listo para Power BI
    for tbl in ["dim_date", "dim_location", "dim_product", "dim_supply", "fact_sales", "fact_inventory_movements"]:
        conn.execute(f"SELECT * FROM {tbl}").fetchdf().to_csv(
            os.path.join(PBI_DIR, f"{tbl}.csv"), index=False
        )

    conn.close()
    summary = {
        "fact_sales_loaded": len(fact_sales_df),
        "fact_inventory_loaded": len(fact_inv_df),
        "dim_date_days": len(dim_date_df),
        "dq_checks_passed": len(dq_results),
    }
    print(f"[GOLD DW OK] Loaded Star Schema into DuckDB: {summary}")
    return summary


if __name__ == "__main__":
    load_silver_to_gold_dw()
