import os
import random
from datetime import datetime, timedelta
import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRONZE_DIR = os.path.join(BASE_DIR, "data", "bronze")

SERVED_OZ_PER_BAG = 6.0 * 33.814 * 1.10  # 223.1724 oz servidas por bolsa
SERVED_OZ_PER_BOX = SERVED_OZ_PER_BAG * 4.0  # 892.6896 oz servidas por caja

LOCATIONS_META = [
    ("Cabecera", "Zona Comercial / Universitaria", 110, 66.0),
    ("Cañaveral", "Centro Comercial / Residencial", 109, 65.5),
    ("Cuadra Play", "Zona Nocturna / Entretenimiento", 111, 69.0),
]

PRICING_CATALOG = [
    ("8oz", 8.0, "Con Licor", 8000, 12000),
    ("12oz", 12.0, "Con Licor", 12000, 18000),
    ("16oz", 16.0, "Con Licor", 16000, 24000),
    ("20oz", 20.0, "Con Licor", 20000, 30000),
    ("24oz", 24.0, "Con Licor", 24000, 36000),
    ("32oz", 32.0, "Con Licor", 32000, 48000),
    ("8oz", 8.0, "Sin Licor", 6000, None),
    ("12oz", 12.0, "Sin Licor", 9000, None),
    ("16oz", 16.0, "Sin Licor", 12000, None),
    ("20oz", 20.0, "Sin Licor", 15000, None),
    ("24oz", 24.0, "Sin Licor", 18000, None),
    ("32oz", 32.0, "Sin Licor", 24000, None),
]

SUPPLIES_META = [
    ("Liquido para granizados", "Base Liquido", "Caja (4 bolsas x 6L)", "oz servidas", round(SERVED_OZ_PER_BOX, 2), 200000),
    ("Gomas", "Topping", "Bolsa Trolli 1kg (165 und)", "gomas", 165.0, 16500),
    ("Xballs", "Topping", "Tarro 1kg (40 cdas)", "cucharadas", 40.0, 22000),
    ("Candys", "Topping", "Paquete x30 und", "candys", 30.0, 7500),
    ("Banderas", "Topping", "Paquete x260 und", "banderas", 260.0, 39000),
    ("Sandias", "Topping", "Bolsa x100 und", "sandias", 100.0, 25000),
    ("Bombones", "Topping", "Bolsa x50 und", "bombones", 50.0, 5000),
    ("Vaso Icopor 8oz", "Empaque", "Caja x2.000 und", "vasos", 2000.0, 380000),
    ("Vaso Icopor 12oz", "Empaque", "Caja x1.000 und", "vasos", 1000.0, 220000),
    ("Vaso Icopor 16oz", "Empaque", "Caja x1.000 und", "vasos", 1000.0, 260000),
    ("Vaso Icopor 20oz", "Empaque", "Caja x500 und", "vasos", 500.0, 230000),
    ("Vaso Icopor 24oz", "Empaque", "Caja x500 und", "vasos", 500.0, 270000),
    ("Vaso Icopor 32oz", "Empaque", "Caja x500 und", "vasos", 500.0, 330000),
]

DRINK_RECIPES = [
    ("8oz", "Vaso Icopor 8oz", 1.0), ("8oz", "Xballs", 1.0), ("8oz", "Gomas", 2.0), ("8oz", "Bombones", 1.0),
    ("12oz", "Vaso Icopor 12oz", 1.0), ("12oz", "Xballs", 1.0), ("12oz", "Gomas", 3.0), ("12oz", "Bombones", 1.0),
    ("16oz", "Vaso Icopor 16oz", 1.0), ("16oz", "Xballs", 1.0), ("16oz", "Gomas", 4.0), ("16oz", "Candys", 1.0),
    ("20oz", "Vaso Icopor 20oz", 1.0), ("20oz", "Xballs", 1.5), ("20oz", "Gomas", 4.0), ("20oz", "Candys", 1.0), ("20oz", "Banderas", 1.0),
    ("24oz", "Vaso Icopor 24oz", 1.0), ("24oz", "Xballs", 2.0), ("24oz", "Gomas", 5.0), ("24oz", "Candys", 1.0), ("24oz", "Banderas", 1.0), ("24oz", "Sandias", 1.0),
    ("32oz", "Vaso Icopor 32oz", 1.0), ("32oz", "Xballs", 2.0), ("32oz", "Gomas", 5.0), ("32oz", "Candys", 1.0), ("32oz", "Banderas", 1.0), ("32oz", "Sandias", 1.0),
]

ADDONS_CATALOG = [
    ("3 Gomas Extra", "Gomas", 3.0, 500),
    ("1 Candy Extra", "Candys", 1.0, 500),
    ("1 Bandera Extra", "Banderas", 1.0, 500),
    ("1 Sandia Extra", "Sandias", 1.0, 500),
    ("1 Bombon Extra", "Bombones", 1.0, 200),
    ("1 Cucharada Perlas Extra", "Xballs", 1.0, 1000),
]


def compute_standard_unit_cogs(size_oz: str, drink_type: str, bag_cost_licor: float = 50000.0) -> int:
    vol_oz = float(size_oz.replace("oz", ""))
    bag_cost = bag_cost_licor if drink_type == "Con Licor" else bag_cost_licor * 0.70
    liquid_cost = vol_oz * (bag_cost / SERVED_OZ_PER_BAG)

    unit_costs = {s[0]: s[5] / s[4] for s in SUPPLIES_META if s[0] != "Liquido para granizados"}
    bom_cost = sum(qty * unit_costs[sup] for sz, sup, qty in DRINK_RECIPES if sz == size_oz)
    return int(round(liquid_cost + bom_cost))


def extract_180_days_to_bronze(days: int = 180) -> dict:
    os.makedirs(BRONZE_DIR, exist_ok=True)
    rng = np.random.default_rng(2026)
    py_rng = random.Random(2026)

    end_date = datetime(2026, 12, 15)
    start_date = end_date - timedelta(days=days - 1)

    sales_records = []
    inv_records = []
    tx_counter = 100001
    ev_counter = 50001

    sizes = ["8oz", "12oz", "16oz", "20oz", "24oz", "32oz"]
    size_weights = [0.11, 0.24, 0.31, 0.16, 0.11, 0.07]
    addon_names = [a[0] for a in ADDONS_CATALOG]

    for day_idx in range(days):
        curr_dt = start_date + timedelta(days=day_idx)
        date_str = curr_dt.strftime("%Y-%m-%d")
        weekday = curr_dt.weekday()
        is_payday = curr_dt.day in (14, 15, 16, 29, 30, 31)
        payday_boost = 1.18 if is_payday else 1.0
        # Crecimiento orgánico mensual del negocio (+2.5% cada 30 días)
        growth_factor = 1.0 + (day_idx / 180.0) * 0.15

        # Abastecimiento y despachos cada 10 días
        if day_idx % 10 == 0:
            for loc_name, _, monthly_quota, _ in LOCATIONS_META:
                boxes_cycle = int(round(monthly_quota / 3.0)) + 2
                lic_boxes = int(round(boxes_cycle * (0.76 if loc_name == "Cuadra Play" else 0.62)))
                sin_boxes = boxes_cycle - lic_boxes

                bag_lic = int(rng.integers(43, 58)) * 1000
                box_lic = bag_lic * 4
                box_sin = int(round(box_lic * 0.70))
                exp_str = (curr_dt + timedelta(days=45)).strftime("%Y-%m-%d")

                for var_lbl, qty_b, unit_c in [("Con Licor", lic_boxes, box_lic), ("Sin Licor", sin_boxes, box_sin)]:
                    inv_records.append({
                        "event_id": f"EV-{ev_counter}",
                        "event_date": date_str,
                        "location_name": loc_name,
                        "supply_name": "Liquido para granizados",
                        "movement_type": "COMPRA_BODEGA",
                        "batch_ref": f"FAC-{ev_counter}",
                        "expiration_date": exp_str,
                        "package_qty": float(qty_b),
                        "financial_value_cop": int(qty_b * unit_c),
                    })
                    ev_counter += 1

                    disp_q = max(1, qty_b - 1)
                    inv_records.append({
                        "event_id": f"EV-{ev_counter}",
                        "event_date": date_str,
                        "location_name": loc_name,
                        "supply_name": "Liquido para granizados",
                        "movement_type": "DESPACHO_FEFO",
                        "batch_ref": f"FAC-{ev_counter - 1}",
                        "expiration_date": exp_str,
                        "package_qty": float(disp_q),
                        "financial_value_cop": int(disp_q * unit_c),
                    })
                    ev_counter += 1

                # Compras y despachos de Dulces y Vasos Icopor
                for sup_name, cat, _, _, _, base_cost in SUPPLIES_META[1:]:
                    pkg_q = 3 if cat == "Empaque" else int(rng.integers(18, 45))
                    exp_s = (curr_dt + timedelta(days=365 if cat == "Empaque" else 65)).strftime("%Y-%m-%d")
                    inv_records.append({
                        "event_id": f"EV-{ev_counter}",
                        "event_date": date_str,
                        "location_name": loc_name,
                        "supply_name": sup_name,
                        "movement_type": "COMPRA_BODEGA",
                        "batch_ref": f"FAC-{ev_counter}",
                        "expiration_date": exp_s,
                        "package_qty": float(pkg_q),
                        "financial_value_cop": int(pkg_q * base_cost),
                    })
                    ev_counter += 1

        # Mermas ocasionales cada 12 días
        if day_idx > 0 and day_idx % 12 == 0:
            w_loc = LOCATIONS_META[day_idx % 3][0]
            w_sup, _, _, _, _, w_cost = SUPPLIES_META[(day_idx // 12) % 7]
            inv_records.append({
                "event_id": f"EV-{ev_counter}",
                "event_date": date_str,
                "location_name": w_loc,
                "supply_name": w_sup,
                "movement_type": "MERMA_BAJA",
                "batch_ref": "BAJA-AUD",
                "expiration_date": date_str,
                "package_qty": 1.0,
                "financial_value_cop": int(w_cost),
            })
            ev_counter += 1

        # Ventas diarias por sede
        for loc_name, _, _, _ in LOCATIONS_META:
            if loc_name == "Cuadra Play":
                base_tx = rng.integers(125, 170) if weekday >= 4 else rng.integers(60, 95)
                licor_prob = 0.79
            elif loc_name == "Cabecera":
                base_tx = rng.integers(95, 135)
                licor_prob = 0.62
            else:
                base_tx = rng.integers(90, 130)
                licor_prob = 0.58

            tx_count = int(round(base_tx * payday_boost * growth_factor))
            for _ in range(tx_count):
                d_type = "Con Licor" if rng.random() < licor_prob else "Sin Licor"
                sz = py_rng.choices(sizes, weights=size_weights)[0]

                if d_type == "Con Licor" and weekday in (0, 1, 2):
                    units = int(py_rng.choices([2, 4, 1], weights=[0.68, 0.18, 0.14])[0])
                else:
                    units = int(py_rng.choices([1, 2, 3], weights=[0.66, 0.24, 0.10])[0])

                addon = py_rng.choice(addon_names) if rng.random() < 0.21 else None
                sales_records.append({
                    "transaction_id": f"TX-{tx_counter}",
                    "sale_date": date_str,
                    "location_name": loc_name,
                    "size_oz": sz,
                    "drink_type": d_type,
                    "units_sold": units,
                    "addon_name": addon,
                })
                tx_counter += 1

    raw_sales_df = pd.DataFrame(sales_records)
    raw_inv_df = pd.DataFrame(inv_records)

    # Inyectar anomalías realistas en Bronze para demostrar limpieza en Silver:
    # 1. 25 filas duplicadas
    dups = raw_sales_df.sample(n=25, random_state=42)
    # 2. Espacios en blanco y capitalización inconsistente en location_name
    dirty_sales = pd.concat([raw_sales_df, dups], ignore_index=True)
    dirty_sales.loc[dirty_sales.sample(n=40, random_state=7).index, "location_name"] = "  cabecera "
    dirty_sales.loc[dirty_sales.sample(n=30, random_state=9).index, "drink_type"] = "con licor"

    sales_path = os.path.join(BRONZE_DIR, "raw_sales_extract.csv")
    inv_path = os.path.join(BRONZE_DIR, "raw_inventory_events.csv")
    dirty_sales.to_csv(sales_path, index=False)
    raw_inv_df.to_csv(inv_path, index=False)

    summary = {
        "bronze_sales_rows": len(dirty_sales),
        "bronze_inventory_rows": len(raw_inv_df),
        "date_range": f"{start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}",
    }
    print(f"[BRONZE OK] Extracted {summary}")
    return summary


if __name__ == "__main__":
    extract_180_days_to_bronze(180)
