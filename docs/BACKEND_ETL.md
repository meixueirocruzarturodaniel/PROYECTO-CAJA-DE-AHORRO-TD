# Backend y ETL · Dashboard SOCAP

Rama: `feat/etl-backend` · DBMS: SQLite 3 · Lenguaje: Python 3.10+

## Ejecución rápida

```bash
pip install -r requirements.txt        # solo pandas
python etl/run_etl.py                  # ETL completo + exporta data/processed/dashboard_data.json
python -m unittest discover -s tests -v   # 8 pruebas (reglas, KPIs, API)
python backend/api.py                  # API local en http://localhost:8000 (opcional)
```

`python etl/run_etl.py --regenerar` vuelve a crear los CSV simulados de `data/raw/` (semilla fija, siempre iguales).

## Estructura

| Ruta | Contenido |
|---|---|
| `data/raw/*.csv` | Datos crudos de las 6 entidades (con errores intencionales para probar la validación) |
| `data/raw/parametros.json` | Fecha de corte y valor de la UDI (Banxico/DOF, 25-nov-2026 = 8.932476) |
| `etl/config.py` | Rutas, catálogos cerrados y parámetros regulatorios |
| `etl/generar_datos_simulados.py` | Generador de datos de muestra |
| `etl/extraer.py` · `transformar.py` · `cargar.py` | Las 3 fases del ETL |
| `etl/run_etl.py` | Orquestador |
| `db/schema.sql` | Esquema físico con PK, FK, CHECK, índices y vistas |
| `db/socap.db` | Base generada (no se sube a git; se recrea con el ETL) |
| `backend/kpis.py` | Cálculo de KPI-01 a KPI-08, series, desgloses y registros |
| `backend/exportar_dashboard.py` | Escribe `dashboard_data.json` y `dashboard_data.js` |
| `backend/api.py` | API REST local sin dependencias |
| `data/processed/rechazos_etl.csv` | Bitácora de rechazos, correcciones y advertencias |
| `data/processed/reporte_calidad.json` | Resumen de calidad por entidad y por regla |

## Cómo lo consume el Frontend

Opción A, sin servidor: en `frontend/index.html`

```html
<script src="../data/processed/dashboard_data.js"></script>
<script>
  const d = window.DASHBOARD_DATA;          // funciona con doble clic (file://)
  console.log(d.kpis[0].valor);
</script>
```

Opción B, con la API: `python backend/api.py` y luego `fetch("http://localhost:8000/api/dashboard")`.
La API también sirve el dashboard en `http://localhost:8000/` (redirige a `/frontend/index.html`), así que la ruta relativa `../data/processed/dashboard_data.js` funciona igual.

### Llaves del JSON

| Llave | Zona del dashboard | Contenido |
|---|---|---|
| `metadata` | Encabezado | fecha de corte, valor UDI, tope en pesos (25,000 × UDI), 50 %, 180 días |
| `resumen` | Nivel 1 | socios activos, saldo captado, cartera vigente, capital protegido, ahorradores sobre tope, reclamaciones en trámite |
| `cajas` | Nivel 1 | banderas `autorizada_cnbv`, `inscrita_fondo_proteccion`, `nivel_operacion`, `alertas` |
| `kpis[]` | Todas | `id`, `nombre`, `valor`, `unidad`, `semaforo` (verde/amarillo/rojo), `formula`, `actor`, `detalle` |
| `series_mensuales.captacion` | Nivel 2 | 12 meses: cuentas abiertas, saldo de cuentas nuevas, saldo acumulado |
| `series_mensuales.vencimientos` | Nivel 2 | 12 meses hacia adelante: monto por vencer (plazo fijo / navideño-escolar), `es_pico_liquidez` |
| `series_mensuales.colocacion_por_destino` | Nivel 2/3 | monto otorgado por mes y destino |
| `desglose_destino_credito` | Nivel 3 | saldo, participación, plazo y tasa promedio, riesgo por estatus |
| `riesgo_por_estatus_socio` | Nivel 3 | saldo insoluto por Activo/Inactivo/Suspendido/Baja |
| `esquema_proteccion_pago[]` | Nivel 4 | un registro por trámite con tope, cubierto, pago preventivo, días, semáforo |

### Endpoints de la API

`/api/salud`, `/api/dashboard`, `/api/resumen`, `/api/cajas`, `/api/kpis`, `/api/kpis/KPI-0X`,
`/api/series`, `/api/destino-credito`, `/api/riesgo-estatus`,
`/api/proteccion?estatus=En%20Evaluacion%20de%20Comite&caja=CJ004`

## Notas

- El indicador IMOR (morosidad) de la maqueta inicial no forma parte de los 8 KPIs cerrados ni hay
  días de atraso en el modelo; el riesgo de cartera se mide con KPI-03 (saldo de socios Suspendidos/Inactivos).
- `saldo_captado_acumulado_mxn` usa el saldo vigente de las cuentas abiertas hasta cada mes, porque el
  modelo no guarda histórico de saldos.
- Los umbrales de semáforo están en `backend/kpis.py` (`UMBRALES`) y se pueden ajustar sin tocar las fórmulas.
