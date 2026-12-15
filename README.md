# 📊 BI & Analytics Pipeline: Medallion Data Warehouse (Star Schema)

Pipeline completo de **Analytics Engineering & Business Intelligence** bajo arquitectura **Medallion (`Bronze` $\rightarrow$ `Silver` $\rightarrow$ `Gold Star Schema`)** sobre **DuckDB**, con auditoría automática de calidad de datos, consultas SQL analíticas (Window Functions, Pareto 80/20, elasticidad de promociones) y un **Executive BI Portal en Power BI Dark Mode**.

---

## 🏗️ Arquitectura del Pipeline

```text
[Raw CSV Extracts (180 Días)] ──▶ BRONZE LAYER (Datos crudos + anomalías auditables)
                                        │
                                        ▼  (Deduplicación, normalización, BOM & Promo 2x L-M-X)
                                  SILVER LAYER (Apache Parquet limpio + Audit Log JSON)
                                        │
                                        ▼  (Surrogate Keys + Data Quality SQL Gates)
                                   GOLD LAYER  (DuckDB Star Schema + CSVs Power BI)
                                        │
                                        ▼
                            [Executive BI Portal (FastAPI + Chart.js Power BI Dark)]
```

---

## ⭐ Modelo Dimensional (Star Schema en DuckDB)

* **Tablas de Hechos (`Fact Tables`):**
  * `fact_sales`: métricas transaccionales granulares (unidades, onzas servidas, descuento promo 2x L-M-X, COGS exacto de líquido/dulces/vasos de icopor y utilidad neta).
  * `fact_inventory_movements`: compras en bodega, despachos FEFO y bajas por merma/vencimiento.
* **Tablas de Dimensiones (`Dimension Tables`):**
  * `dim_date`: calendario operativo de 180 días con banderas `is_promo_lmx_day`, `is_weekend` e `is_payday_window`.
  * `dim_location`: sedes (*Cabecera*, *Cañaveral*, *Cuadra Play*), zona comercial, cupo mensual y margen objetivo.
  * `dim_product`: catálogo de 12 SKUs (`8oz`–`32oz` × *Con Licor* / *Sin Licor*), precios y costo estándar BOM.
  * `dim_supply`: catálogo de 13 insumos (*Líquido*, *Dulces* y *Vasos Térmicos de Icopor*).

---

## 🚀 Ejecución Local

```bash
git clone [https://github.com/ethanddiaz/bi-analytics-star-schema-pipeline.git](https://github.com/ethanddiaz/bi-analytics-star-schema-pipeline.git)
cd bi-analytics-star-schema-pipeline
pip install -r requirements.txt

# 1. Ejecutar pipeline completo (Bronze -> Silver -> Gold DuckDB + Power BI CSVs)
python -m src.run_pipeline

# 2. Ejecutar suite de pruebas e integridad referencial
pytest -v

# 3. Iniciar Executive BI Portal
uvicorn app:app --reload
```
