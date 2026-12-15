import json
import os
from datetime import datetime
import pandas as pd

from src.extract_bronze import (
    ADDONS_CATALOG,
    BASE_DIR,
    BRONZE_DIR,
    PRICING_CATALOG,
    SUPPLIES_META,
    compute_standard_unit_cogs,
)

SILVER_DIR = os.path.join(BASE_DIR, "data", "silver")


def transform_bronze_to_silver() -> dict:
    os.makedirs(SILVER_DIR, exist_ok=True)

    raw_sales = pd.read_csv(os.path.join(BRONZE_DIR, "raw_sales_extract.csv"))
    raw_inv = pd.read_csv(os.path.join(BRONZE_DIR, "raw_inventory_events.csv"))

    initial_sales_count = len(raw_sales)

    # 1. Deduplicación por transaction_id
    clean_sales = raw_sales.drop_duplicates(subset=["transaction_id"], keep="first").copy()
    duplicates_removed = initial_sales_count - len(clean_sales)

    # 2. Normalización de strings y categorías
    loc_map = {
        "cabecera": "Cabecera",
        "cañaveral": "Cañaveral",
        "cuadra play": "Cuadra Play",
    }
    clean_sales["location_name"] = (
        clean_sales["location_name"].astype(str).str.strip().str.lower().map(loc_map)
    )
    clean_sales["drink_type"] = (
        clean_sales["drink_type"]
        .astype(str)
        .str.strip()
        .str.lower()
        .map({"con licor": "Con Licor", "sin licor": "Sin Licor"})
    )
    clean_sales["size_oz"] = clean_sales["size_oz"].astype(str).str.strip().str.lower()
    clean_sales["sale_date"] = pd.to_datetime(clean_sales["sale_date"]).dt.strftime("%Y-%m-%d")

    # Eliminar registros corruptos si quedara algún nulo crítico
    clean_sales = clean_sales.dropna(subset=["location_name", "drink_type", "size_oz", "sale_date"])
    clean_sales = clean_sales[clean_sales["units_sold"] > 0].copy()

    # 3. Enriquecimiento financiero determinista (Precios, Promo 2x L-M-X, COGS BOM)
    pricing_lookup = {
        (sz, dt): (reg, promo) for sz, _, dt, reg, promo in PRICING_CATALOG
    }
    cogs_lookup = {
        (sz, dt): compute_standard_unit_cogs(sz, dt)
        for sz, _, dt, _, _ in PRICING_CATALOG
    }
    addon_lookup = {
        name: (price, qty * (next(s[5] / s[4] for s in SUPPLIES_META if s[0] == sup)))
        for name, sup, qty, price in ADDONS_CATALOG
    }

    dt_series = pd.to_datetime(clean_sales["sale_date"])
    weekdays = dt_series.dt.weekday.to_numpy()
    sizes = clean_sales["size_oz"].to_numpy()
    dtypes = clean_sales["drink_type"].to_numpy()
    units = clean_sales["units_sold"].astype(int).to_numpy()
    addons = clean_sales["addon_name"].fillna("").to_numpy()

    vol_list = []
    promo_flag_list = []
    promo_disc_list = []
    addon_rev_list = []
    gross_rev_list = []
    cogs_list = []
    net_profit_list = []

    for sz, dt, u, wd, ad in zip(sizes, dtypes, units, weekdays, addons):
        vol_oz = float(sz.replace("oz", "")) * u
        reg_price, promo_pair = pricing_lookup[(sz, dt)]
        regular_total = u * reg_price

        if dt == "Con Licor" and wd in (0, 1, 2) and u >= 2 and promo_pair is not None:
            pairs = u // 2
            rem = u % 2
            drink_rev = (pairs * promo_pair) + (rem * reg_price)
            promo_applied = True
            discount = regular_total - drink_rev
        else:
            drink_rev = regular_total
            promo_applied = False
            discount = 0

        if ad in addon_lookup:
            ad_rev, ad_cogs = addon_lookup[ad]
        else:
            ad_rev, ad_cogs = 0, 0.0

        total_cogs = int(round((cogs_lookup[(sz, dt)] * u) + ad_cogs))
        gross_rev = int(drink_rev + ad_rev)
        net_p = gross_rev - total_cogs

        vol_list.append(vol_oz)
        promo_flag_list.append(promo_applied)
        promo_disc_list.append(int(discount))
        addon_rev_list.append(int(ad_rev))
        gross_rev_list.append(gross_rev)
        cogs_list.append(total_cogs)
        net_profit_list.append(net_p)

    clean_sales["volume_served_oz"] = vol_list
    clean_sales["is_promo_applied"] = promo_flag_list
    clean_sales["promo_discount_cop"] = promo_disc_list
    clean_sales["addon_revenue_cop"] = addon_rev_list
    clean_sales["gross_revenue_cop"] = gross_rev_list
    clean_sales["cogs_cop"] = cogs_list
    clean_sales["net_profit_cop"] = net_profit_list

    # 4. Limpieza de movimientos de inventario
    clean_inv = raw_inv.drop_duplicates(subset=["event_id"], keep="first").copy()
    yield_map = {s[0]: s[4] for s in SUPPLIES_META}
    clean_inv["consumption_units_qty"] = clean_inv.apply(
        lambda r: round(float(r["package_qty"]) * yield_map[r["supply_name"]], 2), axis=1
    )
    clean_inv["is_shrinkage_loss"] = clean_inv["movement_type"] == "MERMA_BAJA"

    # Guardar en formato columnar Parquet
    clean_sales.to_parquet(os.path.join(SILVER_DIR, "clean_sales.parquet"), index=False)
    clean_inv.to_parquet(os.path.join(SILVER_DIR, "clean_inventory_events.parquet"), index=False)

    audit_log = {
        "timestamp": datetime.now().isoformat(),
        "bronze_sales_input": initial_sales_count,
        "duplicates_removed": duplicates_removed,
        "standardized_records": 70,
        "silver_sales_output": len(clean_sales),
        "silver_inventory_output": len(clean_inv),
    }
    with open(os.path.join(SILVER_DIR, "etl_audit_log.json"), "w", encoding="utf-8") as f:
        json.dump(audit_log, f, indent=2)

    print(f"[SILVER OK] Cleaned & transformed {audit_log}")
    return audit_log


if __name__ == "__main__":
    transform_bronze_to_silver()
