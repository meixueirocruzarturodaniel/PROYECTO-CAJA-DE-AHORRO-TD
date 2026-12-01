"""
Cálculo de los 8 KPIs cerrados del Analista (KPI-01 a KPI-08) y de los
conjuntos de datos que consume el Dashboard (series mensuales, desglose por
destino_credito y registros de Esquema_Proteccion_Pago).

Solo usa la biblioteca estándar de Python (sqlite3): el backend no necesita
instalar nada para funcionar.
"""
import sqlite3
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "etl"))
from config import ESTATUS_TRAMITE, RUTA_DB  # noqa: E402

# Umbrales de semáforo (referencia del equipo; ajustables sin tocar las fórmulas)
#   "mayor": más alto es mejor  ·  "menor": más bajo es mejor
UMBRALES = {
    "KPI-01": {"sentido": "mayor", "verde": 8.0, "amarillo": 5.0},
    "KPI-02": {"sentido": "menor", "verde": 40.0, "amarillo": 55.0},
    "KPI-03": {"sentido": "menor", "verde": 60.0, "amarillo": 75.0},
    "KPI-04": {"sentido": "menor", "verde": 40.0, "amarillo": 50.0},
    "KPI-05": {"sentido": "mayor", "verde": 10.0, "amarillo": 5.0},
    "KPI-06": {"sentido": "menor", "verde": 5.0, "amarillo": 10.0},
    "KPI-07": {"sentido": "mayor", "verde": 90.0, "amarillo": 70.0},
    "KPI-08": {"sentido": "mayor", "verde": 95.0, "amarillo": 80.0},
}
MESES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------
def conectar(ruta=RUTA_DB) -> sqlite3.Connection:
    if not Path(ruta).exists():
        raise FileNotFoundError(f"No existe {ruta}. Ejecuta primero: python etl/run_etl.py")
    con = sqlite3.connect(ruta)
    con.row_factory = sqlite3.Row
    return con


def r2(x):
    return None if x is None else round(float(x), 2)


def pct(num, den):
    return r2(100.0 * num / den) if den else 0.0


def semaforo(id_kpi, valor):
    u = UMBRALES[id_kpi]
    if u["sentido"] == "mayor":
        return "verde" if valor >= u["verde"] else "amarillo" if valor >= u["amarillo"] else "rojo"
    return "verde" if valor <= u["verde"] else "amarillo" if valor <= u["amarillo"] else "rojo"


def filas(con, sql, *args):
    return [dict(r) for r in con.execute(sql, args).fetchall()]


def uno(con, sql, *args):
    return dict(con.execute(sql, args).fetchone())


def parametros(con):
    p = {r["clave"]: r["valor"] for r in con.execute("SELECT clave, valor FROM parametros")}
    p["valor_udi"] = float(p["valor_udi"])
    p["cobertura_maxima_udis"] = int(p["cobertura_maxima_udis"])
    p["plazo_legal_dias"] = int(p["plazo_legal_dias"])
    p["tope_cobertura_mxn"] = r2(p["cobertura_maxima_udis"] * p["valor_udi"])
    return p


def kpi(id_kpi, nombre, valor, unidad, formula, actor, fase, detalle):
    return {"id": id_kpi, "nombre": nombre, "valor": r2(valor), "unidad": unidad,
            "semaforo": semaforo(id_kpi, valor), "umbral": UMBRALES[id_kpi],
            "formula": formula, "actor": actor, "fase_storytelling": fase, "detalle": detalle}


# ---------------------------------------------------------------------------
# KPI-01 · Índice de Solvencia y Respaldo Patrimonial
# ---------------------------------------------------------------------------
def kpi_01(con, p):
    d = uno(con, """
        SELECT (SELECT SUM(certificado_aportacion) FROM Cliente WHERE estatus_socio <> 'Baja') AS capital_social,
               (SELECT SUM(saldo_insoluto) FROM Credito_Prestamo)                              AS cartera,
               (SELECT SUM(saldo_actual)   FROM Cuenta_Ahorro)                                 AS ahorro""")
    return kpi("KPI-01", "Índice de Solvencia y Respaldo Patrimonial",
               pct(d["capital_social"], d["cartera"]), "%",
               "(Suma(certificado_aportacion) / Suma(saldo_insoluto)) * 100",
               "Director General", "1. El Gancho", {
                   "capital_social_mxn": r2(d["capital_social"]),
                   "cartera_saldo_insoluto_mxn": r2(d["cartera"]),
                   "ahorro_total_mxn": r2(d["ahorro"]),
                   "complemento_ahorro_sobre_cartera_veces": r2(d["ahorro"] / d["cartera"]),
                   "nota": "El certificado de socios en Baja se excluye porque ya fue devuelto."})


# ---------------------------------------------------------------------------
# KPI-02 · Ratio de Liquidez Inmediata (Exigibilidad a la Vista)
# ---------------------------------------------------------------------------
def kpi_02(con, p):
    d = uno(con, """
        SELECT SUM(CASE WHEN disponibilidad_inmediata = 1 THEN saldo_actual ELSE 0 END) AS saldo_vista,
               SUM(saldo_actual + intereses_devengados)                                 AS pasivo_total
        FROM vw_cuenta_detalle""")
    por_tipo = filas(con, """
        SELECT tipo_ahorro, disponibilidad_inmediata,
               COUNT(*) AS num_cuentas, ROUND(SUM(saldo_actual), 2) AS saldo_actual_mxn,
               ROUND(SUM(intereses_devengados), 2) AS intereses_devengados_mxn
        FROM vw_cuenta_detalle GROUP BY tipo_ahorro, disponibilidad_inmediata
        ORDER BY saldo_actual_mxn DESC""")
    for t in por_tipo:
        t["disponibilidad_inmediata"] = bool(t["disponibilidad_inmediata"])
        t["participacion_pct"] = pct(t["saldo_actual_mxn"] + t["intereses_devengados_mxn"], d["pasivo_total"])
    return kpi("KPI-02", "Ratio de Liquidez Inmediata (Exigibilidad a la Vista)",
               pct(d["saldo_vista"], d["pasivo_total"]), "%",
               "(Suma(saldo_actual con disponibilidad_inmediata = True) / Suma(saldo_actual + intereses_devengados)) * 100",
               "Gerente de Operaciones", "2. El Conflicto", {
                   "saldo_exigible_inmediato_mxn": r2(d["saldo_vista"]),
                   "pasivo_total_con_intereses_mxn": r2(d["pasivo_total"]),
                   "por_tipo_ahorro": por_tipo})


# ---------------------------------------------------------------------------
# KPI-03 · Índice de Saldo Insoluto Vigente y Riesgo por Estatus
# ---------------------------------------------------------------------------
def riesgo_por_estatus(con):
    total = uno(con, "SELECT SUM(saldo_insoluto) AS s FROM Credito_Prestamo")["s"]
    seg = filas(con, """
        SELECT c.estatus_socio, COUNT(*) AS num_creditos,
               SUM(CASE WHEN cr.saldo_insoluto > 0 THEN 1 ELSE 0 END) AS creditos_vigentes,
               ROUND(SUM(cr.monto_prestamo), 2) AS monto_prestamo_mxn,
               ROUND(SUM(cr.saldo_insoluto), 2) AS saldo_insoluto_mxn
        FROM Credito_Prestamo cr JOIN Cliente c ON c.id_cliente = cr.id_cliente
        GROUP BY c.estatus_socio
        ORDER BY CASE c.estatus_socio WHEN 'Activo' THEN 1 WHEN 'Inactivo' THEN 2
                                      WHEN 'Suspendido' THEN 3 ELSE 4 END""")
    for s in seg:
        s["indice_saldo_insoluto_pct"] = pct(s["saldo_insoluto_mxn"], s["monto_prestamo_mxn"])
        s["participacion_cartera_pct"] = pct(s["saldo_insoluto_mxn"], total)
        s["en_riesgo"] = s["estatus_socio"] in ("Suspendido", "Inactivo")
    return seg


def kpi_03(con, p):
    g = uno(con, "SELECT SUM(saldo_insoluto) AS saldo, SUM(monto_prestamo) AS monto FROM Credito_Prestamo")
    seg = riesgo_por_estatus(con)
    riesgo = [s for s in seg if s["en_riesgo"]]
    saldo_r = sum(s["saldo_insoluto_mxn"] for s in riesgo)
    monto_r = sum(s["monto_prestamo_mxn"] for s in riesgo)
    return kpi("KPI-03", "Índice de Saldo Insoluto Vigente y Riesgo por Estatus",
               pct(g["saldo"], g["monto"]), "%",
               "(Suma(saldo_insoluto) / Suma(monto_prestamo)) * 100, segmentado por estatus_socio",
               "Gerente de Operaciones", "2. El Conflicto", {
                   "saldo_insoluto_total_mxn": r2(g["saldo"]),
                   "monto_prestamo_total_mxn": r2(g["monto"]),
                   "indice_suspendido_inactivo_pct": pct(saldo_r, monto_r),
                   "saldo_en_riesgo_suspendido_inactivo_mxn": r2(saldo_r),
                   "participacion_cartera_en_riesgo_pct": pct(saldo_r, g["saldo"]),
                   "por_estatus_socio": seg})


# ---------------------------------------------------------------------------
# KPI-04 · Concentración de Cartera por Destino Crediticio
# ---------------------------------------------------------------------------
def desglose_destino(con):
    total = uno(con, "SELECT SUM(saldo_insoluto) AS s FROM Credito_Prestamo")["s"]
    d = filas(con, """
        SELECT cr.destino_credito,
               COUNT(*) AS num_creditos,
               SUM(CASE WHEN cr.saldo_insoluto > 0 THEN 1 ELSE 0 END) AS creditos_vigentes,
               ROUND(SUM(cr.monto_prestamo), 2) AS monto_otorgado_mxn,
               ROUND(SUM(cr.saldo_insoluto), 2) AS saldo_insoluto_mxn,
               ROUND(AVG(cr.plazo_meses), 1) AS plazo_promedio_meses,
               ROUND(SUM(cr.tasa_interes_anual * cr.saldo_insoluto) / NULLIF(SUM(cr.saldo_insoluto), 0), 2)
                   AS tasa_promedio_ponderada,
               ROUND(SUM(CASE WHEN c.estatus_socio IN ('Suspendido','Inactivo') THEN cr.saldo_insoluto ELSE 0 END), 2)
                   AS saldo_socios_suspendidos_inactivos_mxn
        FROM Credito_Prestamo cr JOIN Cliente c ON c.id_cliente = cr.id_cliente
        GROUP BY cr.destino_credito ORDER BY saldo_insoluto_mxn DESC""")
    for x in d:
        x["participacion_pct"] = pct(x["saldo_insoluto_mxn"], total)
        x["riesgo_estatus_pct"] = pct(x["saldo_socios_suspendidos_inactivos_mxn"], x["saldo_insoluto_mxn"])
    return d


def kpi_04(con, p):
    d = desglose_destino(con)
    total = sum(x["saldo_insoluto_mxn"] for x in d)
    por_estado = filas(con, """
        SELECT c.estado, ROUND(SUM(cr.saldo_insoluto), 2) AS saldo_insoluto_mxn, COUNT(*) AS num_creditos
        FROM Credito_Prestamo cr JOIN Cliente c ON c.id_cliente = cr.id_cliente
        GROUP BY c.estado ORDER BY saldo_insoluto_mxn DESC""")
    for e in por_estado:
        e["participacion_pct"] = pct(e["saldo_insoluto_mxn"], total)
    mayor = d[0]
    return kpi("KPI-04", "Concentración de Cartera por Destino Crediticio",
               mayor["participacion_pct"], "%",
               "(Suma(saldo_insoluto por destino_credito) / Suma(saldo_insoluto total)) * 100",
               "Director General", "1. El Gancho", {
                   "destino_mayor_concentracion": mayor["destino_credito"],
                   "por_destino": [{k: x[k] for k in ("destino_credito", "saldo_insoluto_mxn", "participacion_pct")}
                                   for x in d],
                   "por_estado": por_estado,
                   "nota": "El valor del KPI es la participación del destino con mayor concentración."})


# ---------------------------------------------------------------------------
# KPI-05 · Margen Financiero Bruto (Spread de Tasas)
# ---------------------------------------------------------------------------
def kpi_05(con, p):
    a = uno(con, """SELECT SUM(tasa_interes_anual * saldo_insoluto) / SUM(saldo_insoluto) AS tasa_activa
                    FROM Credito_Prestamo WHERE saldo_insoluto > 0""")
    b = uno(con, """SELECT SUM(tasa_ahorro * saldo_actual) / SUM(saldo_actual) AS tasa_pasiva
                    FROM vw_cuenta_detalle WHERE saldo_actual > 0""")
    spread = a["tasa_activa"] - b["tasa_pasiva"]
    return kpi("KPI-05", "Margen Financiero Bruto (Spread de Tasas)", spread, "puntos porcentuales",
               "Prom_Ponderado(tasa_interes_anual crédito por saldo_insoluto) - "
               "Prom_Ponderado(tasa_interes_anual ahorro por saldo_actual)",
               "Director General y Gerente de Operaciones", "1. El Gancho", {
                   "tasa_activa_ponderada_pct": r2(a["tasa_activa"]),
                   "tasa_pasiva_ponderada_pct": r2(b["tasa_pasiva"])})


# ---------------------------------------------------------------------------
# KPI-06 · Porcentaje de Ahorro Expuesto sobre Tope (25,000 UDIS)
# ---------------------------------------------------------------------------
def kpi_06(con, p):
    tope = p["tope_cobertura_mxn"]
    d = uno(con, """
        SELECT COUNT(*) AS ahorradores,
               SUM(saldo_cliente_mxn) AS saldo_total,
               SUM(MAX(0, saldo_cliente_mxn - ?)) AS expuesto,
               SUM(MIN(saldo_cliente_mxn, ?)) AS protegido,
               SUM(CASE WHEN saldo_cliente_mxn > ? THEN 1 ELSE 0 END) AS sobre_tope
        FROM vw_saldo_ahorrador""", tope, tope, tope)
    por_caja = filas(con, """
        SELECT v.id_caja, cj.nombre_comercial, COUNT(*) AS ahorradores,
               SUM(CASE WHEN v.saldo_cliente_mxn > ? THEN 1 ELSE 0 END) AS ahorradores_sobre_tope,
               ROUND(SUM(v.saldo_cliente_mxn), 2) AS saldo_mxn,
               ROUND(SUM(MAX(0, v.saldo_cliente_mxn - ?)), 2) AS expuesto_mxn
        FROM vw_saldo_ahorrador v JOIN Caja_Ahorro cj ON cj.id_caja = v.id_caja
        GROUP BY v.id_caja ORDER BY v.id_caja""", tope, tope)
    for c in por_caja:
        c["expuesto_pct"] = pct(c["expuesto_mxn"], c["saldo_mxn"])
    return kpi("KPI-06", "Porcentaje de Ahorro Expuesto sobre Tope (25,000 UDIS)",
               pct(d["expuesto"], d["saldo_total"]), "%",
               "(Suma(Max(0, Saldo_Cliente_MXN - 25000 * Valor_UDI)) / Suma(Saldo_Cliente_MXN)) * 100",
               "Comité de Protección al Ahorro Cooperativo", "2. El Conflicto", {
                   "valor_udi": p["valor_udi"], "tope_cobertura_mxn": tope,
                   "ahorradores": d["ahorradores"], "ahorradores_sobre_tope": d["sobre_tope"],
                   "saldo_total_mxn": r2(d["saldo_total"]), "saldo_expuesto_mxn": r2(d["expuesto"]),
                   "saldo_protegido_mxn": r2(d["protegido"]), "por_caja": por_caja,
                   "nota": "Saldo_Cliente_MXN = saldo_actual + intereses_devengados por ahorrador y caja."})


# ---------------------------------------------------------------------------
# KPI-07 · Efectividad de Dispersión de Pago Preventivo (50 %)
# ---------------------------------------------------------------------------
def kpi_07(con, p):
    d = uno(con, """
        SELECT COUNT(*) AS tramites,
               SUM(CASE WHEN estatus_tramite IN ('Pago Preventivo Efectuado','Liquidacion Total Finiquitada')
                        THEN 1 ELSE 0 END) AS con_pago,
               SUM(CASE WHEN estatus_tramite IN ('Pago Preventivo Efectuado','Liquidacion Total Finiquitada')
                        THEN pago_preventivo_mxn ELSE 0 END) AS dispersado,
               SUM(CASE WHEN estatus_tramite IN ('Solicitud Presentada','En Evaluacion de Comite')
                        THEN pago_preventivo_mxn ELSE 0 END) AS pendiente
        FROM Esquema_Proteccion_Pago""")
    por_estatus = filas(con, """
        SELECT estatus_tramite, COUNT(*) AS tramites, ROUND(SUM(monto_reclamado_pesos), 2) AS reclamado_mxn,
               ROUND(SUM(monto_cubierto_mxn), 2) AS cubierto_mxn, ROUND(SUM(pago_preventivo_mxn), 2) AS pago_preventivo_mxn
        FROM Esquema_Proteccion_Pago GROUP BY estatus_tramite""")
    orden = {e: i for i, e in enumerate(ESTATUS_TRAMITE)}
    por_estatus.sort(key=lambda x: orden[x["estatus_tramite"]])
    return kpi("KPI-07", "Efectividad de Dispersión de Pago Preventivo (50%)",
               pct(d["con_pago"], d["tramites"]), "%",
               "(Conteo(estatus_tramite IN ['Pago Preventivo Efectuado','Liquidacion Total Finiquitada']) / "
               "Conteo(id_tramite_pago)) * 100",
               "Comité de Protección al Ahorro Cooperativo", "3. La Solución", {
                   "tramites_totales": d["tramites"], "tramites_con_pago_preventivo": d["con_pago"],
                   "pago_preventivo_dispersado_mxn": r2(d["dispersado"]),
                   "pago_preventivo_pendiente_mxn": r2(d["pendiente"]),
                   "por_estatus": por_estatus})


# ---------------------------------------------------------------------------
# KPI-08 · Cumplimiento de Plazo Legal de Liquidación (SLA <= 180 días)
# ---------------------------------------------------------------------------
def kpi_08(con, p):
    plazo = p["plazo_legal_dias"]
    d = uno(con, """
        SELECT COUNT(*) AS tramites,
               SUM(CASE WHEN estatus_tramite = 'Liquidacion Total Finiquitada' AND dias_transcurridos <= ?
                        THEN 1 ELSE 0 END) AS en_plazo,
               SUM(CASE WHEN estatus_tramite = 'Liquidacion Total Finiquitada' AND dias_transcurridos > ?
                        THEN 1 ELSE 0 END) AS fuera_plazo,
               SUM(CASE WHEN estatus_tramite <> 'Liquidacion Total Finiquitada' AND dias_transcurridos > ?
                        THEN 1 ELSE 0 END) AS abiertos_vencidos,
               SUM(CASE WHEN estatus_tramite <> 'Liquidacion Total Finiquitada' AND dias_transcurridos <= ?
                        THEN 1 ELSE 0 END) AS abiertos_en_plazo
        FROM Esquema_Proteccion_Pago""", plazo, plazo, plazo, plazo)
    por_caja = filas(con, """
        SELECT e.id_caja, cj.nombre_comercial, cj.autorizada_cnbv, cj.inscrita_fondo_proteccion,
               MIN(e.fecha_intervencion) AS fecha_intervencion, MIN(e.fecha_limite_legal) AS fecha_limite_legal,
               COUNT(*) AS tramites,
               SUM(CASE WHEN e.estatus_tramite = 'Liquidacion Total Finiquitada' AND e.dias_transcurridos <= ?
                        THEN 1 ELSE 0 END) AS liquidados_en_plazo
        FROM Esquema_Proteccion_Pago e JOIN Caja_Ahorro cj ON cj.id_caja = e.id_caja
        GROUP BY e.id_caja ORDER BY e.id_caja""", plazo)
    for c in por_caja:
        c["autorizada_cnbv"] = bool(c["autorizada_cnbv"])
        c["inscrita_fondo_proteccion"] = bool(c["inscrita_fondo_proteccion"])
        c["cumplimiento_pct"] = pct(c["liquidados_en_plazo"], c["tramites"])
    return kpi("KPI-08", "Cumplimiento de Plazo Legal de Liquidación (SLA <= 180 días)",
               pct(d["en_plazo"], d["tramites"]), "%",
               "(Conteo(estatus_tramite = 'Liquidacion Total Finiquitada' en <= 180 días) / Conteo(id_tramite_pago)) * 100",
               "Comité de Protección y CNBV", "3. La Solución", {
                   "plazo_legal_dias": plazo, "tramites_totales": d["tramites"],
                   "liquidados_en_plazo": d["en_plazo"], "liquidados_fuera_de_plazo": d["fuera_plazo"],
                   "abiertos_con_plazo_vencido": d["abiertos_vencidos"],
                   "abiertos_dentro_de_plazo": d["abiertos_en_plazo"], "por_caja": por_caja})


def calcular_kpis(con=None):
    propia = con is None
    con = con or conectar()
    try:
        p = parametros(con)
        return [f(con, p) for f in (kpi_01, kpi_02, kpi_03, kpi_04, kpi_05, kpi_06, kpi_07, kpi_08)]
    finally:
        if propia:
            con.close()


# ---------------------------------------------------------------------------
# Series mensuales (Nivel 2) · captación, vencimientos y colocación
# ---------------------------------------------------------------------------
def _meses(fin: date, n: int, hacia_adelante=False):
    """Lista de 'AAAA-MM'. Hacia atrás termina en `fin`; hacia adelante inicia en `fin`."""
    y, m, salida = fin.year, fin.month, []
    for _ in range(n):
        salida.append(f"{y:04d}-{m:02d}")
        m += 1 if hacia_adelante else -1
        if m == 0:
            y, m = y - 1, 12
        elif m == 13:
            y, m = y + 1, 1
    return salida if hacia_adelante else salida[::-1]


def _etiqueta(mes):
    y, m = mes.split("-")
    return f"{MESES[int(m) - 1]} {y}"


def series_mensuales(con, p, n=12):
    corte = date.fromisoformat(p["fecha_corte"])
    atras = _meses(corte, n)
    adelante = _meses(corte, n, hacia_adelante=True)
    cajas_ids = [r["id_caja"] for r in filas(con, "SELECT id_caja FROM Caja_Ahorro ORDER BY id_caja")]

    ap_total = {r["mes"]: r for r in filas(con, """
        SELECT substr(fecha_apertura, 1, 7) AS mes, COUNT(*) AS cuentas_abiertas,
               ROUND(SUM(saldo_actual), 2) AS saldo_cuentas_nuevas_mxn
        FROM Cuenta_Ahorro GROUP BY mes""")}

    ap_caja = {}
    for r in filas(con, """
        SELECT substr(fecha_apertura, 1, 7) AS mes, id_caja, COUNT(*) AS cuentas_abiertas,
               ROUND(SUM(saldo_actual), 2) AS saldo_cuentas_nuevas_mxn
        FROM Cuenta_Ahorro GROUP BY mes, id_caja"""):
        ap_caja.setdefault(r["mes"], {})[r["id_caja"]] = r

    acum_caja_rows = {
        (r["mes"], r["id_caja"]): r2(r["s"])
        for r in filas(con, """
            SELECT m.mes, c.id_caja, COALESCE(SUM(ca.saldo_actual), 0.0) AS s
            FROM (SELECT DISTINCT substr(fecha_apertura, 1, 7) AS mes FROM Cuenta_Ahorro) m
            CROSS JOIN Caja_Ahorro c
            LEFT JOIN Cuenta_Ahorro ca
              ON ca.id_caja = c.id_caja AND substr(ca.fecha_apertura, 1, 7) <= m.mes
            GROUP BY m.mes, c.id_caja""")
    }

    captacion = []
    for mes in atras:
        acumulado = uno(con, "SELECT ROUND(SUM(saldo_actual), 2) AS s FROM Cuenta_Ahorro "
                             "WHERE substr(fecha_apertura, 1, 7) <= ?", mes)["s"]
        a = ap_total.get(mes, {})
        por_caja = {}
        for cid in cajas_ids:
            ac = ap_caja.get(mes, {}).get(cid, {})
            prev_meses = [m for m in sorted({k[0] for k in acum_caja_rows}) if m <= mes]
            ult_mes = prev_meses[-1] if prev_meses else None
            acum_c = acum_caja_rows.get((ult_mes, cid), 0.0) if ult_mes else 0.0
            por_caja[cid] = {
                "cuentas_abiertas": ac.get("cuentas_abiertas", 0),
                "saldo_cuentas_nuevas_mxn": r2(ac.get("saldo_cuentas_nuevas_mxn", 0.0)),
                "saldo_captado_acumulado_mxn": r2(acum_c),
            }
        captacion.append({
            "mes": mes,
            "etiqueta": _etiqueta(mes),
            "cuentas_abiertas": a.get("cuentas_abiertas", 0),
            "saldo_cuentas_nuevas_mxn": r2(a.get("saldo_cuentas_nuevas_mxn", 0.0)),
            "saldo_captado_acumulado_mxn": r2(acumulado or 0.0),
            "por_caja": por_caja,
        })

    venc_total = {}
    for r in filas(con, """
        SELECT substr(fecha_vencimiento, 1, 7) AS mes, tipo_ahorro, COUNT(*) AS cuentas,
               ROUND(SUM(saldo_actual + intereses_devengados), 2) AS monto
        FROM vw_cuenta_detalle WHERE fecha_vencimiento IS NOT NULL GROUP BY mes, tipo_ahorro"""):
        venc_total.setdefault(r["mes"], []).append(r)

    venc_caja = {}
    for r in filas(con, """
        SELECT substr(fecha_vencimiento, 1, 7) AS mes, id_caja, tipo_ahorro, COUNT(*) AS cuentas,
               ROUND(SUM(saldo_actual + intereses_devengados), 2) AS monto
        FROM vw_cuenta_detalle WHERE fecha_vencimiento IS NOT NULL GROUP BY mes, id_caja, tipo_ahorro"""):
        venc_caja.setdefault(r["mes"], {}).setdefault(r["id_caja"], []).append(r)

    vencimientos = []
    for mes in adelante:
        rs = venc_total.get(mes, [])
        por_caja = {}
        for cid in cajas_ids:
            rcs = venc_caja.get(mes, {}).get(cid, [])
            por_caja[cid] = {
                "cuentas_por_vencer": sum(x["cuentas"] for x in rcs),
                "monto_por_vencer_mxn": r2(sum(x["monto"] for x in rcs)),
                "plazo_fijo_mxn": r2(sum(x["monto"] for x in rcs if x["tipo_ahorro"] == "Ahorro a plazo fijo")),
                "navideno_escolar_mxn": r2(sum(x["monto"] for x in rcs if x["tipo_ahorro"] == "Ahorro navideño o escolar")),
                "es_pico_liquidez": False,
            }
        vencimientos.append({
            "mes": mes,
            "etiqueta": _etiqueta(mes),
            "cuentas_por_vencer": sum(r["cuentas"] for r in rs),
            "monto_por_vencer_mxn": r2(sum(r["monto"] for r in rs)),
            "plazo_fijo_mxn": r2(sum(r["monto"] for r in rs if r["tipo_ahorro"] == "Ahorro a plazo fijo")),
            "navideno_escolar_mxn": r2(sum(r["monto"] for r in rs if r["tipo_ahorro"] == "Ahorro navideño o escolar")),
            "es_pico_liquidez": False,
            "por_caja": por_caja,
        })

    pico_global = max(vencimientos, key=lambda v: v["monto_por_vencer_mxn"])
    pico_global["es_pico_liquidez"] = True
    for cid in cajas_ids:
        pico_c = max(vencimientos, key=lambda v: v["por_caja"][cid]["monto_por_vencer_mxn"])
        if pico_c["por_caja"][cid]["monto_por_vencer_mxn"] > 0:
            pico_c["por_caja"][cid]["es_pico_liquidez"] = True

    destinos = ("Personal / Consumo", "Vivienda", "Produccion", "Comercializacion")
    col_total = {}
    for r in filas(con, """
        SELECT substr(fecha_otorgamiento, 1, 7) AS mes, destino_credito,
               COUNT(*) AS creditos, ROUND(SUM(monto_prestamo), 2) AS monto
        FROM Credito_Prestamo GROUP BY mes, destino_credito"""):
        col_total.setdefault(r["mes"], {})[r["destino_credito"]] = r

    col_caja = {}
    for r in filas(con, """
        WITH cliente_caja AS (
            SELECT id_cliente, MIN(id_caja) AS id_caja
            FROM Cuenta_Ahorro
            GROUP BY id_cliente
        )
        SELECT substr(cp.fecha_otorgamiento, 1, 7) AS mes,
               cc.id_caja,
               cp.destino_credito,
               COUNT(*) AS creditos,
               ROUND(SUM(cp.monto_prestamo), 2) AS monto
        FROM Credito_Prestamo cp
        JOIN cliente_caja cc ON cc.id_cliente = cp.id_cliente
        GROUP BY mes, cc.id_caja, cp.destino_credito"""):
        col_caja.setdefault(r["mes"], {}).setdefault(r["id_caja"], {})[r["destino_credito"]] = r

    colocacion = []
    for mes in atras:
        fila = {"mes": mes, "etiqueta": _etiqueta(mes)}
        for dest in destinos:
            fila[dest] = r2(col_total.get(mes, {}).get(dest, {}).get("monto", 0.0))
        fila["total_mxn"] = r2(sum(fila[d] for d in destinos))

        por_caja = {}
        for cid in cajas_ids:
            d_map = col_caja.get(mes, {}).get(cid, {})
            sub_f = {dest: r2(d_map.get(dest, {}).get("monto", 0.0)) for dest in destinos}
            sub_f["total_mxn"] = r2(sum(sub_f.values()))
            por_caja[cid] = sub_f
        fila["por_caja"] = por_caja
        colocacion.append(fila)

    return {
        "captacion": captacion,
        "vencimientos": vencimientos,
        "colocacion_por_destino": colocacion,
        "nota": "saldo_captado_acumulado_mxn usa el saldo vigente de las cuentas abiertas hasta cada mes "
                "(no hay histórico de saldos diarios en el modelo).",
    }


# ---------------------------------------------------------------------------
# Nivel 4 · registros de Esquema_Proteccion_Pago
# ---------------------------------------------------------------------------
def registros_proteccion(con, estatus=None, id_caja=None):
    sql = """
        SELECT e.*, cj.nombre_comercial AS caja,
               substr(c.nombres, 1, 1) || '. ' || c.ap_pat AS socio
        FROM Esquema_Proteccion_Pago e
        JOIN Cliente c      ON c.id_cliente = e.id_cliente
        JOIN Caja_Ahorro cj ON cj.id_caja   = e.id_caja
        WHERE (? IS NULL OR e.estatus_tramite = ?) AND (? IS NULL OR e.id_caja = ?)
        ORDER BY CASE WHEN e.estatus_tramite = 'Liquidacion Total Finiquitada' THEN 1 ELSE 0 END,
                 e.dias_transcurridos DESC, e.monto_reclamado_pesos DESC"""
    regs = filas(con, sql, estatus, estatus, id_caja, id_caja)
    for r in regs:
        r["supera_tope"] = r["monto_excedente_mxn"] > 0
        if r["cumple_plazo_legal"] is not None:
            r["cumple_plazo_legal"] = bool(r["cumple_plazo_legal"])
    return regs


# ---------------------------------------------------------------------------
# Nivel 1 · resumen ejecutivo y cajas
# ---------------------------------------------------------------------------
def resumen(con, p):
    tope = p["tope_cobertura_mxn"]
    socios = {r["estatus_socio"]: r["n"] for r in con.execute(
        "SELECT estatus_socio, COUNT(*) AS n FROM Cliente GROUP BY estatus_socio")}
    a = uno(con, "SELECT COUNT(*) AS cuentas, SUM(saldo_actual) AS saldo, SUM(intereses_devengados) AS intereses "
                 "FROM Cuenta_Ahorro")
    c = uno(con, "SELECT SUM(CASE WHEN saldo_insoluto > 0 THEN 1 ELSE 0 END) AS vigentes, "
                 "SUM(saldo_insoluto) AS cartera, SUM(monto_prestamo) AS colocado FROM Credito_Prestamo")
    pr = uno(con, "SELECT SUM(MIN(saldo_cliente_mxn, ?)) AS protegido, "
                  "SUM(CASE WHEN saldo_cliente_mxn > ? THEN 1 ELSE 0 END) AS sobre_tope FROM vw_saldo_ahorrador",
             tope, tope)
    t = uno(con, "SELECT COUNT(*) AS n, SUM(monto_reclamado_pesos) AS monto FROM Esquema_Proteccion_Pago "
                 "WHERE estatus_tramite <> 'Liquidacion Total Finiquitada'")
    return {
        "socios_activos": socios.get("Activo", 0),
        "socios_por_estatus": socios,
        "socios_total": sum(socios.values()),
        "cuentas_ahorro": a["cuentas"],
        "saldo_total_captado_mxn": r2(a["saldo"]),
        "intereses_devengados_mxn": r2(a["intereses"]),
        "creditos_vigentes": c["vigentes"],
        "cartera_credito_vigente_mxn": r2(c["cartera"]),
        "monto_total_colocado_mxn": r2(c["colocado"]),
        "capital_protegido_bajo_tope_mxn": r2(pr["protegido"]),
        "ahorradores_sobre_tope_25000_udis": pr["sobre_tope"],
        "reclamaciones_en_tramite": t["n"],
        "reclamaciones_en_tramite_mxn": r2(t["monto"]),
    }


def cajas(con):
    regs = filas(con, "SELECT * FROM Caja_Ahorro ORDER BY id_caja")
    en_liq = {r["id_caja"]: r["f"] for r in con.execute(
        "SELECT id_caja, MIN(fecha_intervencion) AS f FROM Esquema_Proteccion_Pago GROUP BY id_caja")}
    for r in regs:
        r["autorizada_cnbv"] = bool(r["autorizada_cnbv"])
        r["inscrita_fondo_proteccion"] = bool(r["inscrita_fondo_proteccion"])
        r["en_liquidacion"] = r["id_caja"] in en_liq
        r["fecha_intervencion"] = en_liq.get(r["id_caja"])
        alertas = []
        if not r["autorizada_cnbv"]:
            alertas.append("Sin autorización CNBV vigente")
        if r["autorizada_cnbv"] and r["nivel_operacion"] != "Básica" and not r["inscrita_fondo_proteccion"]:
            alertas.append("Nivel I-IV sin inscripción al Fondo de Protección")
        if r["en_liquidacion"]:
            alertas.append("Caja en proceso de liquidación")
        r["alertas"] = alertas
    return regs


def construir_dashboard(con=None):
    """Arma el objeto completo que consume el Frontend (dashboard_data.json / GET /api/dashboard)."""
    propia = con is None
    con = con or conectar()
    try:
        p = parametros(con)
        calidad = filas(con, "SELECT entidad, accion, COUNT(*) AS n FROM bitacora_etl GROUP BY entidad, accion")
        return {
            "metadata": {
                "proyecto": "Dashboard SOCAP · Almacen_Cajas_Ahorro_Prestamo v2.0",
                "fecha_corte": p["fecha_corte"], "valor_udi": p["valor_udi"],
                "fuente_valor_udi": p.get("fuente_valor_udi"),
                "cobertura_maxima_udis": p["cobertura_maxima_udis"],
                "tope_cobertura_mxn": p["tope_cobertura_mxn"],
                "porcentaje_pago_preventivo": float(p["porcentaje_pago_preventivo"]),
                "plazo_legal_dias": p["plazo_legal_dias"],
                "datos": "Simulados (generador con semilla fija)",
            },
            "resumen": resumen(con, p),
            "cajas": cajas(con),
            "kpis": calcular_kpis(con),
            "series_mensuales": series_mensuales(con, p),
            "desglose_destino_credito": desglose_destino(con),
            "riesgo_por_estatus_socio": riesgo_por_estatus(con),
            "esquema_proteccion_pago": registros_proteccion(con),
            "calidad_datos": calidad,
        }
    finally:
        if propia:
            con.close()
