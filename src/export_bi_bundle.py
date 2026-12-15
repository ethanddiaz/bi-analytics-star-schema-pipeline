import io
import duckdb
import pandas as pd

from src.load_gold_dw import DW_PATH


def build_executive_excel_buffer() -> io.BytesIO:
    conn = duckdb.connect(DW_PATH, read_only=True)
    scorecard = conn.execute("SELECT * FROM vw_location_bi_scorecard").fetchdf()
    pareto = conn.execute("SELECT * FROM vw_product_pareto_80_20").fetchdf()
    daily = conn.execute("SELECT * FROM vw_daily_executive_trends").fetchdf()
    dim_prod = conn.execute("SELECT * FROM dim_product").fetchdf()
    dim_sup = conn.execute("SELECT * FROM dim_supply").fetchdf()
    conn.close()

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        scorecard.to_excel(writer, sheet_name="1_Executive_Scorecard", index=False)
        pareto.to_excel(writer, sheet_name="2_Pareto_80_20_SKUs", index=False)
        daily.to_excel(writer, sheet_name="3_Daily_Trends_MA7", index=False)
        dim_prod.to_excel(writer, sheet_name="4_Dim_Product_BOM", index=False)
        dim_sup.to_excel(writer, sheet_name="5_Dim_Supply_Catalog", index=False)
    buf.seek(0)
    return buf
