-- ============================================================================
-- DATA WAREHOUSE DIMENSIONAL (GOLD LAYER - STAR SCHEMA) - DUCKDB
-- ============================================================================

DROP TABLE IF EXISTS fact_sales;
DROP TABLE IF EXISTS fact_inventory_movements;
DROP TABLE IF EXISTS dim_date;
DROP TABLE IF EXISTS dim_location;
DROP TABLE IF EXISTS dim_product;
DROP TABLE IF EXISTS dim_supply;

-- 1. DIMENSIÓN CALENDARIO / FECHA
CREATE TABLE dim_date (
    date_key INTEGER PRIMARY KEY,          -- Formato YYYYMMDD (ej. 20260619)
    full_date DATE NOT NULL UNIQUE,
    year INTEGER NOT NULL,
    quarter INTEGER NOT NULL,
    month INTEGER NOT NULL,
    month_name VARCHAR NOT NULL,
    week_of_year INTEGER NOT NULL,
    day_of_month INTEGER NOT NULL,
    day_of_week_num INTEGER NOT NULL,      -- 0=Lunes ... 6=Domingo
    day_name VARCHAR NOT NULL,
    is_weekend BOOLEAN NOT NULL,
    is_promo_lmx_day BOOLEAN NOT NULL,     -- Lunes, Martes o Miércoles (Promo 2x Con Licor)
    is_payday_window BOOLEAN NOT NULL      -- Días 14-16 o 29-31 (quincena)
);

-- 2. DIMENSIÓN SEDE / UBICACIÓN
CREATE TABLE dim_location (
    location_key INTEGER PRIMARY KEY,
    location_name VARCHAR NOT NULL UNIQUE,
    zone_type VARCHAR NOT NULL,
    monthly_box_quota INTEGER NOT NULL,
    target_margin_pct DOUBLE NOT NULL
);

-- 3. DIMENSIÓN PRODUCTO / RECETA BOM
CREATE TABLE dim_product (
    product_key INTEGER PRIMARY KEY,
    sku_code VARCHAR NOT NULL UNIQUE,
    size_oz VARCHAR NOT NULL,
    volume_oz DOUBLE NOT NULL,
    drink_type VARCHAR NOT NULL,           -- 'Con Licor' | 'Sin Licor'
    regular_unit_price_cop INTEGER NOT NULL,
    promo_2x_pair_price_cop INTEGER,
    standard_unit_cogs_cop INTEGER NOT NULL,
    foam_cup_sku VARCHAR NOT NULL
);

-- 4. DIMENSIÓN INSUMO / CADENA DE SUMINISTRO
CREATE TABLE dim_supply (
    supply_key INTEGER PRIMARY KEY,
    supply_name VARCHAR NOT NULL UNIQUE,
    category VARCHAR NOT NULL,             -- 'Base Liquido' | 'Topping' | 'Empaque'
    variant_group VARCHAR NOT NULL,        -- 'Con Licor' | 'Sin Licor' | 'Dulces' | 'Vasos'
    purchase_unit VARCHAR NOT NULL,
    consumption_unit VARCHAR NOT NULL,
    yield_per_purchase_unit DOUBLE NOT NULL,
    standard_unit_cost_cop INTEGER NOT NULL
);

-- 5. TABLA DE HECHOS: VENTAS GRANULARES (FACT_SALES)
CREATE TABLE fact_sales (
    sale_sk BIGINT PRIMARY KEY,
    transaction_id VARCHAR NOT NULL UNIQUE,
    date_key INTEGER NOT NULL REFERENCES dim_date(date_key),
    location_key INTEGER NOT NULL REFERENCES dim_location(location_key),
    product_key INTEGER NOT NULL REFERENCES dim_product(product_key),
    units_sold INTEGER NOT NULL,
    volume_served_oz DOUBLE NOT NULL,
    is_promo_applied BOOLEAN NOT NULL,
    promo_discount_cop INTEGER NOT NULL,
    addon_revenue_cop INTEGER NOT NULL,
    gross_revenue_cop INTEGER NOT NULL,
    cogs_cop INTEGER NOT NULL,
    net_profit_cop INTEGER NOT NULL
);

-- 6. TABLA DE HECHOS: MOVIMIENTOS DE INVENTARIO & MERMAS (FACT_INVENTORY_MOVEMENTS)
CREATE TABLE fact_inventory_movements (
    movement_sk BIGINT PRIMARY KEY,
    event_id VARCHAR NOT NULL UNIQUE,
    date_key INTEGER NOT NULL REFERENCES dim_date(date_key),
    location_key INTEGER NOT NULL REFERENCES dim_location(location_key),
    supply_key INTEGER NOT NULL REFERENCES dim_supply(supply_key),
    movement_type VARCHAR NOT NULL,        -- 'COMPRA_BODEGA' | 'DESPACHO_FEFO' | 'MERMA_BAJA'
    batch_invoice_ref VARCHAR,
    expiration_date DATE,
    package_qty DOUBLE NOT NULL,
    consumption_units_qty DOUBLE NOT NULL,
    financial_value_cop INTEGER NOT NULL,
    is_shrinkage_loss BOOLEAN NOT NULL
);
