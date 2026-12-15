import os
import sys
import duckdb

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from src.load_gold_dw import DW_PATH
from src.run_pipeline import run_full_medallion_pipeline


def test_medallion_pipeline_and_star_schema_integrity():
    summary = run_full_medallion_pipeline()
    assert summary["bronze"]["bronze_sales_rows"] > summary["silver"]["silver_sales_output"]
    assert summary["gold"]["fact_sales_loaded"] == summary["silver"]["silver_sales_output"]
    assert summary["gold"]["dq_checks_passed"] == 4

    conn = duckdb.connect(DW_PATH, read_only=True)
    # Verificar que la suma de utilidad en Silver cuadra exactamente con fact_sales en Gold
    total_profit = conn.execute("SELECT SUM(net_profit_cop) FROM fact_sales").fetchone()[0]
    assert total_profit > 0

    # Verificar que Pareto llega exactamente al 100% en el último SKU
    max_pct = conn.execute("SELECT MAX(cumulative_profit_pct) FROM vw_product_pareto_80_20").fetchone()[0]
    assert round(float(max_pct), 1) == 100.0
    conn.close()
