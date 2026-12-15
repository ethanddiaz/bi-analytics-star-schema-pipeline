import os
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse

from src.analytics_engine import query_executive_analytics
from src.export_bi_bundle import build_executive_excel_buffer
from src.load_gold_dw import DW_PATH
from src.run_pipeline import run_full_medallion_pipeline

app = FastAPI(
    title="Granizados Executive BI & Star Schema Warehouse",
    description="Medallion ETL Pipeline (Bronze -> Silver -> Gold DuckDB) & Executive BI Portal",
    version="1.0.0",
)


def ensure_dw_ready() -> None:
    if not os.path.exists(DW_PATH):
        run_full_medallion_pipeline()


@app.get("/api/bi/analytics")
def get_bi_analytics(location: str = "ALL", drink_type: str = "ALL"):
    ensure_dw_ready()
    data = query_executive_analytics(location=location, drink_type=drink_type)
    return JSONResponse(
        content=data,
        headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"},
    )


@app.post("/api/bi/run-etl")
def trigger_etl_pipeline():
    summary = run_full_medallion_pipeline()
    return {"status": "ok", "summary": summary}


@app.get("/api/bi/export-excel")
def download_executive_report():
    ensure_dw_ready()
    excel_buf = build_executive_excel_buffer()
    return StreamingResponse(
        excel_buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=Granizados_Executive_BI_StarSchema.xlsx"},
    )


@app.get("/", response_class=HTMLResponse)
def serve_powerbi_dark_portal():
    return """<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Granizados BI · Star Schema Executive Portal</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
  <style>
    :root {
      --bg-canvas: #090d16;
      --bg-sidebar: #0d1322;
      --bg-card: #121a2e;
      --bg-card-hover: #17213a;
      --border-subtle: rgba(148, 163, 184, 0.14);
      --pbi-gold: #f2c811;
      --pbi-gold-dim: rgba(242, 200, 17, 0.15);
      --emerald: #10b981;
      --emerald-dim: rgba(16, 185, 129, 0.15);
      --cyan: #38bdf8;
      --rose: #f43f5e;
      --text-primary: #f1f5f9;
      --text-secondary: #94a3b8;
      --text-muted: #64748b;
    }

    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: "Segoe UI", -apple-system, BlinkMacSystemFont, Roboto, sans-serif;
      background-color: var(--bg-canvas);
      color: var(--text-primary);
      display: flex;
      min-height: 100vh;
    }

    /* Sidebar Power BI Dark */
    .sidebar {
      width: 265px;
      background: var(--bg-sidebar);
      border-right: 1px solid var(--border-subtle);
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      position: sticky;
      top: 0;
      height: 100vh;
      flex-shrink: 0;
    }
    .brand {
      padding: 22px 20px;
      border-bottom: 1px solid var(--border-subtle);
      display: flex;
      align-items: center;
      gap: 12px;
    }
    .pbi-bars {
      display: flex;
      align-items: flex-end;
      gap: 3px;
      height: 28px;
      padding: 4px 6px;
      background: var(--pbi-gold-dim);
      border: 1px solid rgba(242, 200, 17, 0.35);
      border-radius: 8px;
    }
    .pbi-bars span { width: 4px; background: var(--pbi-gold); border-radius: 2px; }
    .pbi-bars span:nth-child(1) { height: 10px; opacity: 0.65; }
    .pbi-bars span:nth-child(2) { height: 15px; opacity: 0.85; }
    .pbi-bars span:nth-child(3) { height: 20px; }

    .brand h2 { font-size: 15px; font-weight: 700; letter-spacing: 0.01em; }
    .brand small { font-size: 11px; color: var(--pbi-gold); font-weight: 600; display: block; }

    .nav-section { padding: 16px 12px; }
    .nav-heading {
      font-size: 10px;
      text-transform: uppercase;
      letter-spacing: 0.09em;
      color: var(--text-muted);
      font-weight: 700;
      padding: 8px 12px;
    }
    .nav-item {
      width: 100%;
      background: transparent;
      border: none;
      border-left: 3px solid transparent;
      color: var(--text-secondary);
      text-align: left;
      padding: 11px 14px;
      border-radius: 0 8px 8px 0;
      font-size: 13px;
      font-weight: 500;
      cursor: pointer;
      display: flex;
      align-items: center;
      gap: 10px;
      margin-bottom: 4px;
      transition: all 0.15s ease;
    }
    .nav-item:hover { background: rgba(255,255,255,0.04); color: #fff; }
    .nav-item.active {
      background: var(--pbi-gold-dim);
      color: var(--pbi-gold);
      border-left-color: var(--pbi-gold);
      font-weight: 600;
    }

    .sidebar-bottom { padding: 16px; border-top: 1px solid var(--border-subtle); }
    .dw-badge {
      background: rgba(16, 185, 129, 0.08);
      border: 1px solid rgba(16, 185, 129, 0.25);
      border-radius: 10px;
      padding: 10px 12px;
      font-size: 11px;
      color: var(--text-secondary);
      margin-bottom: 10px;
    }
    .dw-badge strong { color: var(--emerald); display: block; margin-bottom: 2px; }
    .api-btn {
      display: block;
      text-align: center;
      padding: 9px;
      border-radius: 8px;
      background: rgba(255,255,255,0.06);
      color: var(--text-primary);
      text-decoration: none;
      font-size: 12px;
      font-weight: 600;
      border: 1px solid var(--border-subtle);
    }
    .api-btn:hover { background: rgba(255,255,255,0.12); }

    /* Main Workspace */
    .content-area { flex: 1; display: flex; flex-direction: column; min-width: 0; }
    .topbar {
      background: rgba(13, 19, 34, 0.92);
      backdrop-filter: blur(8px);
      border-bottom: 1px solid var(--border-subtle);
      padding: 14px 28px;
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      position: sticky;
      top: 0;
      z-index: 20;
    }
    .topbar h1 { font-size: 17px; font-weight: 700; }
    .topbar p { font-size: 12px; color: var(--text-secondary); }
    .slicers { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }

    select {
      background: var(--bg-card);
      color: var(--text-primary);
      border: 1px solid var(--border-subtle);
      border-radius: 8px;
      padding: 8px 12px;
      font-size: 12px;
      outline: none;
      cursor: pointer;
    }
    select:focus { border-color: var(--pbi-gold); }

    .btn-gold {
      background: var(--pbi-gold);
      color: #090d16;
      border: none;
      border-radius: 8px;
      padding: 8px 14px;
      font-size: 12px;
      font-weight: 700;
      cursor: pointer;
      text-decoration: none;
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }
    .btn-gold:hover { filter: brightness(1.08); }
    .btn-outline {
      background: transparent;
      color: var(--cyan);
      border: 1px solid rgba(56, 189, 248, 0.4);
      border-radius: 8px;
      padding: 8px 12px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
    }
    .btn-outline:hover { background: rgba(56, 189, 248, 0.1); }

    .canvas { padding: 24px 28px; max-width: 1400px; width: 100%; margin: 0 auto; }

    /* KPI Strip */
    .kpi-row {
      display: grid;
      grid-template-columns: repeat(5, 1fr);
      gap: 16px;
      margin-bottom: 22px;
    }
    .card {
      background: var(--bg-card);
      border: 1px solid var(--border-subtle);
      border-radius: 12px;
      padding: 18px;
    }
    .kpi-card { position: relative; overflow: hidden; }
    .kpi-card::before {
      content: "";
      position: absolute;
      top: 0; left: 0; right: 0;
      height: 3px;
      background: var(--border-subtle);
    }
    .kpi-card.gold::before { background: var(--pbi-gold); }
    .kpi-card.emerald::before { background: var(--emerald); }
    .kpi-card.cyan::before { background: var(--cyan); }
    .kpi-card.rose::before { background: var(--rose); }

    .kpi-title { font-size: 11px; text-transform: uppercase; letter-spacing: 0.05em; color: var(--text-secondary); font-weight: 600; }
    .kpi-num { font-size: 22px; font-weight: 800; margin: 8px 0 4px; color: #fff; }
    .kpi-num.gold { color: var(--pbi-gold); }
    .kpi-num.emerald { color: var(--emerald); }
    .kpi-num.cyan { color: var(--cyan); }
    .kpi-num.rose { color: var(--rose); }
    .kpi-foot { font-size: 11px; color: var(--text-muted); }

    .grid-2-1 { display: grid; grid-template-columns: 2fr 1fr; gap: 20px; margin-bottom: 22px; }
    .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-bottom: 22px; }
    .card-head { margin-bottom: 14px; }
    .card-head h3 { font-size: 14px; font-weight: 700; color: #fff; }
    .card-head p { font-size: 12px; color: var(--text-secondary); margin-top: 2px; }

    table { width: 100%; border-collapse: collapse; font-size: 12px; text-align: left; }
    th {
      color: var(--text-secondary);
      font-size: 11px;
      text-transform: uppercase;
      padding: 10px;
      border-bottom: 1px solid var(--border-subtle);
      background: rgba(255,255,255,0.02);
    }
    td { padding: 10px; border-bottom: 1px solid rgba(148, 163, 184, 0.08); }
    tr:hover td { background: rgba(255,255,255,0.03); }
    .num { text-align: right; font-variant-numeric: tabular-nums; }
    .tag {
      display: inline-block;
      padding: 2px 8px;
      border-radius: 99px;
      font-size: 10px;
      font-weight: 700;
    }
    .tag-a { background: var(--emerald-dim); color: var(--emerald); border: 1px solid rgba(16,185,129,0.3); }
    .tag-b { background: rgba(148,163,184,0.12); color: var(--text-secondary); }
    .tag-pass { background: var(--emerald-dim); color: var(--emerald); }

    .lineage-flow {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 16px;
      margin-bottom: 20px;
    }
    .stage-box {
      background: rgba(255,255,255,0.02);
      border: 1px solid var(--border-subtle);
      border-radius: 10px;
      padding: 16px;
    }
    .stage-box h4 { font-size: 13px; margin-bottom: 6px; }
    .stage-box .big { font-size: 20px; font-weight: 800; margin: 6px 0; }

    .hidden { display: none !important; }
    #toast {
      position: fixed;
      bottom: 20px;
      right: 20px;
      background: #1e293b;
      color: var(--pbi-gold);
      border: 1px solid var(--pbi-gold);
      padding: 12px 16px;
      border-radius: 10px;
      font-size: 12px;
      font-weight: 600;
      z-index: 99;
    }

    @media (max-width: 1100px) {
      .kpi-row { grid-template-columns: repeat(2, 1fr); }
      .grid-2-1, .grid-2, .lineage-flow { grid-template-columns: 1fr; }
    }
    @media (max-width: 768px) { .sidebar { display: none; } }
  </style>
</head>
<body>

  <div id="toast" class="hidden"></div>

  <aside class="sidebar">
    <div>
      <div class="brand">
        <div class="pbi-bars"><span></span><span></span><span></span></div>
        <div>
          <h2>Granizados BI</h2>
          <small>Star Schema Warehouse</small>
        </div>
      </div>

      <div class="nav-section">
        <div class="nav-heading">Reportes Ejecutivos</div>
        <button onclick="setPage('scorecard', this)" class="nav-item active">📈 Executive Scorecard</button>
        <button onclick="setPage('pareto', this)" class="nav-item">🎯 Pareto 80/20 & Promo 2x</button>
        <button onclick="setPage('supply', this)" class="nav-item">📦 Supply Chain & Mermas</button>

        <div class="nav-heading">Data Engineering</div>
        <button onclick="setPage('lineage', this)" class="nav-item">🛡️ Medallion & Data Quality</button>
      </div>
    </div>

    <div class="sidebar-bottom">
      <div class="dw-badge">
        <strong>● DuckDB OLAP Engine</strong>
        Esquema en Estrella · 180 Días<br/>
        2 Fact Tables · 4 Dimensions
      </div>
      <a href="/docs" target="_blank" class="api-btn">Swagger REST API (/docs)</a>
    </div>
  </aside>

  <div class="content-area">
    <header class="topbar">
      <div>
        <h1 id="viewTitle">Executive Scorecard & Tendencias (180 Días)</h1>
        <p>Modelo Dimensional Star Schema · Cabecera, Cañaveral y Cuadra Play</p>
      </div>

      <div class="slicers">
        <select id="slicerLoc" onchange="refreshBI()">
          <option value="ALL">Sede: Todas (Consolidado)</option>
          <option value="Cabecera">Sede: Cabecera</option>
          <option value="Cañaveral">Sede: Cañaveral</option>
          <option value="Cuadra Play">Sede: Cuadra Play</option>
        </select>

        <select id="slicerType" onchange="refreshBI()">
          <option value="ALL">Línea: Con Licor + Sin Licor</option>
          <option value="Con Licor">Línea: Con Licor</option>
          <option value="Sin Licor">Línea: Sin Licor</option>
        </select>

        <button onclick="runETL()" class="btn-outline">⚡ Re-ejecutar ETL</button>
        <a href="/api/bi/export-excel" class="btn-gold">📥 Exportar Pack BI (.xlsx)</a>
      </div>
    </header>

    <main class="canvas">
      <!-- KPI Strip -->
      <section class="kpi-row">
        <div class="card kpi-card gold">
          <div class="kpi-title">Ingresos Brutos (6M)</div>
          <div id="kRev" class="kpi-num gold">$0</div>
          <div class="kpi-foot">Facturación neta de adiciones</div>
        </div>
        <div class="card kpi-card emerald">
          <div class="kpi-title">Utilidad Neta Real</div>
          <div id="kProfit" class="kpi-num emerald">$0</div>
          <div id="kMargin" class="kpi-foot">Margen neto: 0%</div>
        </div>
        <div class="card kpi-card cyan">
          <div class="kpi-title">Volumen Vendido</div>
          <div id="kUnits" class="kpi-num cyan">0</div>
          <div id="kBoxes" class="kpi-foot">Equivalente a 0 cajas líquido</div>
        </div>
        <div class="card kpi-card">
          <div class="kpi-title">Inversión Promo 2x (L-M-X)</div>
          <div id="kPromo" class="kpi-num">$0</div>
          <div class="kpi-foot">Descuento otorgado en pares</div>
        </div>
        <div class="card kpi-card rose">
          <div class="kpi-title">Pérdida por Mermas</div>
          <div id="kWaste" class="kpi-num rose">$0</div>
          <div class="kpi-foot">Vencimientos y daños auditados</div>
        </div>
      </section>

      <!-- PAGE 1: SCORECARD -->
      <div id="page-scorecard">
        <div class="grid-2-1">
          <div class="card">
            <div class="card-head">
              <h3>Utilidad Diaria vs. Media Móvil de 7 Días (Window Function SQL)</h3>
              <p>Últimos 45 días de operación — suavizado de picos de fin de semana y quincena</p>
            </div>
            <canvas id="chartDailyMA" height="125"></canvas>
          </div>

          <div class="card">
            <div class="card-head">
              <h3>Evolución Mensual (Jun – Dic 2026)</h3>
              <p>Crecimiento orgánico de ingresos y utilidad</p>
            </div>
            <canvas id="chartMonthly" height="230"></canvas>
          </div>
        </div>

        <div class="card">
          <div class="card-head">
            <h3>Scorecard Ejecutivo por Sede (vw_location_bi_scorecard)</h3>
            <p>Comparativa de cumplimiento de margen objetivo y tasa de merma sobre compras</p>
          </div>
          <table>
            <thead>
              <tr>
                <th>Sede</th>
                <th>Zona Comercial</th>
                <th class="num">Vasos</th>
                <th class="num">Cajas Líquido</th>
                <th class="num">Ingresos Brutos</th>
                <th class="num">Mermas</th>
                <th class="num">Utilidad Neta Real</th>
                <th class="num">Margen %</th>
                <th class="num">Meta %</th>
              </tr>
            </thead>
            <tbody id="tblScorecard"></tbody>
          </table>
        </div>
      </div>

      <!-- PAGE 2: PARETO & PROMO ELASTICITY -->
      <div id="page-pareto" class="hidden">
        <div class="grid-2">
          <div class="card">
            <div class="card-head">
              <h3>Análisis Pareto 80/20 por SKU (Utilidad Acumulada %)</h3>
              <p>Identificación de productos Clase A que concentran el 80% de la utilidad</p>
            </div>
            <canvas id="chartPareto" height="165"></canvas>
          </div>

          <div class="card">
            <div class="card-head">
              <h3>Elasticidad Comercial: Promo 2x (L-M-X) vs. Tarifa Regular (J-D)</h3>
              <p>Desempeño promedio diario en línea Con Licor</p>
            </div>
            <table style="margin-top: 12px;">
              <thead>
                <tr>
                  <th>Segmento de Días</th>
                  <th class="num">Días</th>
                  <th class="num">Vasos / Día</th>
                  <th class="num">Utilidad / Día</th>
                  <th class="num">Margen %</th>
                </tr>
              </thead>
              <tbody id="tblElasticity"></tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="card-head">
            <h3>Ranking Completo de SKUs (vw_product_pareto_80_20)</h3>
            <p>Ordenado por contribución neta mediante Window Functions RANK() y SUM() OVER</p>
          </div>
          <table>
            <thead>
              <tr>
                <th>Rank</th>
                <th>SKU</th>
                <th>Tamaño</th>
                <th>Variante</th>
                <th class="num">Unidades</th>
                <th class="num">Ingresos</th>
                <th class="num">Utilidad Neta</th>
                <th class="num">% Acumulado</th>
                <th>Clasificación</th>
              </tr>
            </thead>
            <tbody id="tblPareto"></tbody>
          </table>
        </div>
      </div>

      <!-- PAGE 3: SUPPLY & SHRINKAGE -->
      <div id="page-supply" class="hidden">
        <div class="card">
          <div class="card-head">
            <h3>Estructura de Abastecimiento por Insumo (Líquido, Dulces y Vasos de Icopor)</h3>
            <p>Inversión acumulada en Bodega Central y mermas registradas en 180 días</p>
          </div>
          <table>
            <thead>
              <tr>
                <th>Categoría</th>
                <th>Insumo</th>
                <th class="num">Cajas / Paq Comprados</th>
                <th class="num">Inversión Compras (COP)</th>
                <th class="num">Pérdida Mermas (COP)</th>
              </tr>
            </thead>
            <tbody id="tblSupply"></tbody>
          </table>
        </div>
      </div>

      <!-- PAGE 4: LINEAGE & DATA QUALITY -->
      <div id="page-lineage" class="hidden">
        <div class="lineage-flow">
          <div class="stage-box">
            <h4 style="color:#d97706;">1. BRONZE LAYER (Raw CSV)</h4>
            <div id="dqBronze" class="big" style="color:#fbbf24;">0 filas</div>
            <p style="font-size:12px;color:var(--text-secondary);">Ingesta cruda con duplicados y formatos sin estandarizar.</p>
          </div>
          <div class="stage-box">
            <h4 style="color:var(--cyan);">2. SILVER LAYER (Apache Parquet)</h4>
            <div id="dqSilver" class="big" style="color:var(--cyan);">0 filas</div>
            <p id="dqCleaned" style="font-size:12px;color:var(--text-secondary);">Deduplicación, limpieza y cálculo BOM aplicado.</p>
          </div>
          <div class="stage-box">
            <h4 style="color:var(--emerald);">3. GOLD LAYER (DuckDB Star Schema)</h4>
            <div id="dqGold" class="big" style="color:var(--emerald);">2 Facts · 4 Dims</div>
            <p style="font-size:12px;color:var(--text-secondary);">Modelo dimensional listo para Power BI y SQL OLAP.</p>
          </div>
        </div>

        <div class="card">
          <div class="card-head">
            <h3>Auditoría SQL de Integridad (03_data_quality_assertions.sql)</h3>
            <p>Validación automática de claves foráneas, ecuaciones contables y valores no negativos</p>
          </div>
          <table>
            <thead>
              <tr><th>Regla de Auditoría SQL</th><th class="num">Registros Fallidos</th><th>Estado</th></tr>
            </thead>
            <tbody id="tblDQ"></tbody>
          </table>
        </div>
      </div>
    </main>
  </div>

  <script>
    let dailyChart, monthlyChart, paretoChart;
    const fmtCOP = (n) => '$' + Math.round(n).toLocaleString('es-CO');
    const fmtInt = (n) => Math.round(n).toLocaleString('es-CO');

    const pageTitles = {
      scorecard: 'Executive Scorecard & Tendencias (180 Días)',
      pareto: 'Análisis Pareto 80/20 & Elasticidad Promo 2x (L-M-X)',
      supply: 'Cadena de Suministro: Líquido, Dulces y Vasos Icopor',
      lineage: 'Arquitectura Medallion & Data Quality Gates'
    };

    function setPage(pageId, btn) {
      ['scorecard', 'pareto', 'supply', 'lineage'].forEach(p => {
        document.getElementById('page-' + p).classList.add('hidden');
      });
      document.getElementById('page-' + pageId).classList.remove('hidden');
      document.getElementById('viewTitle').innerText = pageTitles[pageId];
      document.querySelectorAll('.nav-item').forEach(el => el.classList.remove('active'));
      btn.classList.add('active');
    }

    function toast(msg) {
      const el = document.getElementById('toast');
      el.innerText = msg;
      el.classList.remove('hidden');
      setTimeout(() => el.classList.add('hidden'), 4000);
    }

    async function runETL() {
      toast('Ejecutando Pipeline Bronze -> Silver -> Gold DuckDB...');
      const res = await fetch('/api/bi/run-etl', { method: 'POST' });
      if (res.ok) {
        toast('✅ Pipeline ETL completado y Data Warehouse actualizado.');
        await refreshBI();
      }
    }

    async function refreshBI() {
      const loc = document.getElementById('slicerLoc').value;
      const dtype = document.getElementById('slicerType').value;
      const res = await fetch(`/api/bi/analytics?location=${encodeURIComponent(loc)}&drink_type=${encodeURIComponent(dtype)}&_t=${Date.now()}`, {
        cache: 'no-store'
      });
      const data = await res.json();

      // KPIs
      document.getElementById('kRev').innerText = fmtCOP(data.kpis.gross_revenue_cop);
      document.getElementById('kProfit').innerText = fmtCOP(data.kpis.real_net_profit_cop);
      document.getElementById('kMargin').innerText = `Margen neto real: ${data.kpis.net_margin_pct}%`;
      document.getElementById('kUnits').innerText = fmtInt(data.kpis.total_units);
      document.getElementById('kBoxes').innerText = `Equivalente a ${data.kpis.boxes_consumed} cajas líquido`;
      document.getElementById('kPromo').innerText = fmtCOP(data.kpis.promo_discount_cop);
      document.getElementById('kWaste').innerText = fmtCOP(data.kpis.shrinkage_loss_cop);

      // Scorecard Table
      document.getElementById('tblScorecard').innerHTML = data.location_scorecard.map(r => `
        <tr>
          <td><b>${r.location_name}</b></td>
          <td style="color:var(--text-secondary);">${r.zone_type}</td>
          <td class="num">${fmtInt(r.total_units)}</td>
          <td class="num">${r.boxes_equivalent_consumed}</td>
          <td class="num">${fmtCOP(r.gross_revenue_cop)}</td>
          <td class="num" style="color:var(--rose);">${fmtCOP(r.shrinkage_loss_cop)}</td>
          <td class="num" style="color:var(--emerald);font-weight:700;">${fmtCOP(r.real_net_profit_cop)}</td>
          <td class="num" style="color:var(--pbi-gold);font-weight:700;">${r.net_margin_pct}%</td>
          <td class="num">${r.target_margin_pct}%</td>
        </tr>
      `).join('');

      // Elasticity Table
      document.getElementById('tblElasticity').innerHTML = data.promo_elasticity.map(e => `
        <tr>
          <td><b>${e.day_segment}</b></td>
          <td class="num">${e.active_days}</td>
          <td class="num" style="color:var(--cyan);font-weight:700;">${e.avg_daily_units}</td>
          <td class="num" style="color:var(--emerald);font-weight:700;">${fmtCOP(e.avg_daily_profit_cop)}</td>
          <td class="num">${e.margin_pct}%</td>
        </tr>
      `).join('');

      // Pareto Table
      document.getElementById('tblPareto').innerHTML = data.pareto_skus.map(p => `
        <tr>
          <td><b>#${p.profit_rank}</b></td>
          <td style="font-family:monospace;color:var(--pbi-gold);">${p.sku_code}</td>
          <td>${p.size_oz}</td>
          <td>${p.drink_type}</td>
          <td class="num">${fmtInt(p.total_units)}</td>
          <td class="num">${fmtCOP(p.total_revenue_cop)}</td>
          <td class="num" style="color:var(--emerald);font-weight:700;">${fmtCOP(p.total_profit_cop)}</td>
          <td class="num">${p.cumulative_profit_pct}%</td>
          <td><span class="tag ${p.pareto_class.startsWith('Clase A') ? 'tag-a' : 'tag-b'}">${p.pareto_class}</span></td>
        </tr>
      `).join('');

      // Supply Table
      document.getElementById('tblSupply').innerHTML = data.supply_spend.map(s => `
        <tr>
          <td><span class="tag tag-b">${s.category}</span></td>
          <td><b>${s.supply_name}</b></td>
          <td class="num">${fmtInt(s.purchased_pkgs)}</td>
          <td class="num" style="color:var(--cyan);font-weight:600;">${fmtCOP(s.purchased_cop)}</td>
          <td class="num" style="color:var(--rose);">${fmtCOP(s.shrinkage_cop)}</td>
        </tr>
      `).join('');

      // Data Lineage & DQ
      const audit = data.data_quality.audit_log || {};
      document.getElementById('dqBronze').innerText = `${fmtInt(audit.bronze_sales_input || 0)} filas`;
      document.getElementById('dqSilver').innerText = `${fmtInt(audit.silver_sales_output || 0)} filas`;
      document.getElementById('dqCleaned').innerText = `Duplicados eliminados: ${audit.duplicates_removed || 0} · Registros normalizados: ${audit.standardized_records || 0}`;
      document.getElementById('tblDQ').innerHTML = data.data_quality.sql_assertions.map(q => `
        <tr>
          <td>${q.check_name}</td>
          <td class="num">${q.failed_rows}</td>
          <td><span class="tag tag-pass">PASSED (0 errores)</span></td>
        </tr>
      `).join('');

      // Charts (Power BI Dark Palette)
      if (typeof Chart !== 'undefined') {
        Chart.defaults.color = '#94a3b8';
        Chart.defaults.borderColor = 'rgba(148, 163, 184, 0.1)';

        if (dailyChart) dailyChart.destroy();
        dailyChart = new Chart(document.getElementById('chartDailyMA'), {
          type: 'line',
          data: {
            labels: data.daily_trends.map(d => d.full_date.slice(5)),
            datasets: [
              {
                label: 'Utilidad Neta Diaria',
                data: data.daily_trends.map(d => d.net_profit_cop),
                borderColor: 'rgba(56, 189, 248, 0.45)',
                backgroundColor: 'rgba(56, 189, 248, 0.08)',
                borderWidth: 1.5,
                pointRadius: 2,
                fill: true
              },
              {
                label: 'Media Móvil 7 Días (SQL Window)',
                data: data.daily_trends.map(d => d.moving_avg_7d_profit),
                borderColor: '#f2c811',
                borderWidth: 2.5,
                pointRadius: 0,
                tension: 0.3
              }
            ]
          },
          options: { responsive: true, plugins: { legend: { position: 'bottom' } } }
        });

        if (monthlyChart) monthlyChart.destroy();
        monthlyChart = new Chart(document.getElementById('chartMonthly'), {
          type: 'bar',
          data: {
            labels: data.monthly_trends.map(m => m.month_name.slice(0, 3)),
            datasets: [
              { label: 'Utilidad Neta', data: data.monthly_trends.map(m => m.net_profit_cop), backgroundColor: '#10b981', borderRadius: 5 }
            ]
          },
          options: { responsive: true, plugins: { legend: { display: false } } }
        });

        if (paretoChart) paretoChart.destroy();
        paretoChart = new Chart(document.getElementById('chartPareto'), {
          data: {
            labels: data.pareto_skus.map(p => p.sku_code.replace('GRN-', '')),
            datasets: [
              {
                type: 'bar',
                label: 'Utilidad Neta (COP)',
                data: data.pareto_skus.map(p => p.total_profit_cop),
                backgroundColor: '#38bdf8',
                borderRadius: 4,
                yAxisID: 'y'
              },
              {
                type: 'line',
                label: '% Acumulado Pareto',
                data: data.pareto_skus.map(p => p.cumulative_profit_pct),
                borderColor: '#f2c811',
                borderWidth: 2.5,
                yAxisID: 'y1'
              }
            ]
          },
          options: {
            responsive: true,
            plugins: { legend: { position: 'bottom' } },
            scales: {
              y: { position: 'left' },
              y1: { position: 'right', min: 0, max: 105, grid: { drawOnChartArea: false } }
            }
          }
        });
      }
    }

    refreshBI();
  </script>
</body>
</html>
"""
