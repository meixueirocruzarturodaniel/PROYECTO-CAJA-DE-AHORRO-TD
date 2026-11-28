"""
Generador de datos de muestra/simulación para las 6 entidades del modelo
Almacen_Cajas_Ahorro_Prestamo v2.0.

- Usa una semilla fija: siempre produce exactamente los mismos CSV.
- Escribe en data/raw/ los archivos "crudos" tal como llegarían de los
  sistemas operativos de las cajas, INCLUYENDO errores intencionales
  (montos con "$" y comas, fechas dd/mm/aaaa, acentos, mayúsculas, valores
  fuera de catálogo, saldos imposibles, llaves huérfanas, duplicados) para
  demostrar que la fase de Transformación/Validación del ETL los detecta.

Uso:  python etl/generar_datos_simulados.py
"""
import csv
import random
from datetime import date, timedelta

from config import DIR_RAW, ARCHIVOS_RAW

SEMILLA = 2026
FECHA_CORTE = date(2026, 11, 25)
N_CLIENTES = 4300
rnd = random.Random(SEMILLA)

# ---------------------------------------------------------------------------
# Catálogos auxiliares para nombres y domicilios (Oaxaca y estados vecinos)
# ---------------------------------------------------------------------------
NOMBRES_H = ["Juan", "José", "Luis", "Carlos", "Miguel", "Pedro", "Jorge", "Arturo", "Daniel", "Raúl",
             "Fernando", "Ricardo", "Alejandro", "Eduardo", "Javier", "Roberto", "Manuel", "Héctor"]
NOMBRES_M = ["María", "Guadalupe", "Juana", "Rosa", "Ana", "Leticia", "Patricia", "Carmen", "Laura",
             "Elena", "Silvia", "Teresa", "Alejandra", "Verónica", "Gabriela", "Martha", "Adriana", "Sofía"]
APELLIDOS = ["López", "García", "Hernández", "Martínez", "Pérez", "Ruiz", "Cruz", "Santiago", "Mendoza",
             "Jiménez", "Ramírez", "Vásquez", "Méndez", "Ortiz", "Juárez", "Morales", "Reyes", "Díaz",
             "Gómez", "Aquino", "Matus", "Toledo", "Meixueiro", "Gaytán", "Luis", "Bautista"]
DOMICILIOS = [  # (estado, municipio, cp_base, peso)
    ("Oaxaca", "Oaxaca de Juárez", 68000, 30), ("Oaxaca", "Santa Cruz Xoxocotlán", 71230, 8),
    ("Oaxaca", "Juchitán de Zaragoza", 70000, 7), ("Oaxaca", "Salina Cruz", 70600, 5),
    ("Oaxaca", "Tuxtepec", 68300, 5), ("Oaxaca", "Huajuapan de León", 69000, 5),
    ("Oaxaca", "Puerto Escondido", 71980, 4), ("Puebla", "Puebla", 72000, 9),
    ("Veracruz", "Coatzacoalcos", 96400, 6), ("Chiapas", "Tuxtla Gutiérrez", 29000, 6),
    ("Guerrero", "Acapulco de Juárez", 39300, 5), ("Ciudad de México", "Iztapalapa", 9000, 10),
]
CALLES = ["Av. Independencia", "Calle Morelos", "Calle Hidalgo", "Av. Juárez", "Calle Allende",
          "Calzada Porfirio Díaz", "Calle Reforma", "Av. Ferrocarril", "Calle Libres", "Calle Abasolo"]


def fecha_aleatoria(inicio: date, fin: date) -> date:
    return inicio + timedelta(days=rnd.randint(0, (fin - inicio).days))


def fecha_reciente_ponderada() -> date:
    """Más aperturas en los últimos 12 meses (crecimiento de la caja)."""
    if rnd.random() < 0.45:
        return fecha_aleatoria(date(2025, 12, 1), FECHA_CORTE)
    return fecha_aleatoria(date(2019, 1, 1), date(2025, 11, 30))


def rfc_curp(nombre, ap_pat, ap_mat, nacimiento, sexo):
    sin_acentos = str.maketrans("ÁÉÍÓÚÑáéíóúñ", "AEIOUXaeioux")
    a, b, n = (x.translate(sin_acentos).upper() for x in (ap_pat, ap_mat, nombre))
    base = a[:2] + b[0] + n[0] + nacimiento.strftime("%y%m%d")
    homoclave = "".join(rnd.choice("ABCDEFGHJKLMNPQRSTUVWXYZ0123456789") for _ in range(3))
    rfc = base + homoclave                                         # 13 caracteres
    curp = base + sexo + "OC" + a[1:2] + b[1:2] + n[1:2] + str(rnd.randint(0, 9)) + str(rnd.randint(0, 9))
    return rfc, curp[:18].ljust(18, "X")


def escribir_csv(entidad, columnas, filas):
    ruta = DIR_RAW / ARCHIVOS_RAW[entidad]
    with open(ruta, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columnas)
        w.writeheader()
        w.writerows(filas)
    print(f"  {entidad:<25} {len(filas):>6} filas -> {ruta.relative_to(DIR_RAW.parent.parent)}")


# ---------------------------------------------------------------------------
# 1. Caja_Ahorro
# ---------------------------------------------------------------------------
CAJAS = [
    # id, razón social, nombre comercial, autorizada, nivel, inscrita, peso socios
    ("CJ001", "Caja Popular Oaxaqueña, S.C. de A.P. de R.L. de C.V.", "Caja Popular Oaxaqueña", True, "II", True, 45),
    ("CJ002", "Caja Solidaria Mixteca, S.C. de A.P. de R.L. de C.V.", "Solidaria Mixteca", True, "I", True, 22),
    ("CJ003", "Caja Comunitaria Valles Centrales, S.C. de A.P. de R.L. de C.V.", "Valles Centrales", True, "Básica", False, 15),
    ("CJ004", "Caja de Ahorro del Istmo, S.C. de A.P. de R.L. de C.V.", "Ahorro del Istmo", True, "I", True, 10),
    ("CJ005", "Cooperativa Costa Chica, S.C. de A.P. de R.L. de C.V.", "Costa Chica", False, "Básica", False, 8),
]
# Cajas en proceso de liquidación supervisada (originan trámites de protección)
INTERVENCIONES = {"CJ004": date(2026, 7, 20), "CJ005": date(2026, 4, 10)}

cajas = [{
    "id_caja": c[0], "razon_social": c[1], "nombre_comercial": c[2],
    "autorizada_cnbv": c[3], "nivel_operacion": c[4],
    "inscrita_fondo_proteccion": c[5], "cobertura_maxima_udis": 25000,
} for c in CAJAS]

# ---------------------------------------------------------------------------
# 2. Producto_Ahorro
# ---------------------------------------------------------------------------
productos = [
    {"id_producto": "PA01", "nombre_producto": "Ahorro a la Vista", "tipo_ahorro": "Ahorro regular o a la vista",
     "disponibilidad_inmediata": True, "plazo_minimo_dias": 0, "tasa_interes_anual": 1.50},
    {"id_producto": "PA02", "nombre_producto": "Inversión Plazo 90", "tipo_ahorro": "Ahorro a plazo fijo",
     "disponibilidad_inmediata": False, "plazo_minimo_dias": 90, "tasa_interes_anual": 6.50},
    {"id_producto": "PA03", "nombre_producto": "Inversión Plazo 180", "tipo_ahorro": "Ahorro a plazo fijo",
     "disponibilidad_inmediata": False, "plazo_minimo_dias": 180, "tasa_interes_anual": 7.25},
    {"id_producto": "PA04", "nombre_producto": "Inversión Plazo 360", "tipo_ahorro": "Ahorro a plazo fijo",
     "disponibilidad_inmediata": False, "plazo_minimo_dias": 360, "tasa_interes_anual": 8.00},
    {"id_producto": "PA05", "nombre_producto": "Ahorro Infantil Pequeño Socio", "tipo_ahorro": "Ahorro infantil o juvenil",
     "disponibilidad_inmediata": True, "plazo_minimo_dias": 0, "tasa_interes_anual": 3.00},
    {"id_producto": "PA06", "nombre_producto": "Ahorro Navideño", "tipo_ahorro": "Ahorro navideño o escolar",
     "disponibilidad_inmediata": False, "plazo_minimo_dias": 180, "tasa_interes_anual": 4.50},
    {"id_producto": "PA07", "nombre_producto": "Ahorro Escolar", "tipo_ahorro": "Ahorro navideño o escolar",
     "disponibilidad_inmediata": False, "plazo_minimo_dias": 180, "tasa_interes_anual": 4.50},
]
PROD = {p["id_producto"]: p for p in productos}

# ---------------------------------------------------------------------------
# 3. Cliente
# ---------------------------------------------------------------------------
clientes, caja_de_cliente = [], {}
for i in range(1, N_CLIENTES + 1):
    sexo = rnd.choice("HM")
    nombre = rnd.choice(NOMBRES_H if sexo == "H" else NOMBRES_M)
    ap_pat, ap_mat = rnd.choice(APELLIDOS), rnd.choice(APELLIDOS)
    nac = fecha_aleatoria(date(1950, 1, 1), date(2005, 12, 31))
    rfc, curp = rfc_curp(nombre, ap_pat, ap_mat, nac, sexo)
    estado, municipio, cp_base, _ = rnd.choices(DOMICILIOS, weights=[d[3] for d in DOMICILIOS])[0]
    estatus = rnd.choices(ESTATUS := ["Activo", "Inactivo", "Suspendido", "Baja"], weights=[78, 12, 6, 4])[0]
    id_cliente = f"CL{i:05d}"
    caja_de_cliente[id_cliente] = rnd.choices([c[0] for c in CAJAS], weights=[c[6] for c in CAJAS])[0]
    clientes.append({
        "id_cliente": id_cliente, "nombres": nombre, "ap_pat": ap_pat, "ap_mat": ap_mat,
        "rfc": rfc, "curp": curp,
        "calle": f"{rnd.choice(CALLES)} {rnd.randint(1, 999)}", "municipio": municipio,
        "cp": f"{cp_base + rnd.randint(0, 99):05d}", "estado": estado,
        "fecha_alta": fecha_aleatoria(date(2015, 1, 1), date(2025, 12, 31)).isoformat(),
        "certificado_aportacion": f"{rnd.choice([500, 1000, 1000, 1500, 2000, 2500, 5000]):.2f}",
        "estatus_socio": estatus,
    })
ESTATUS_DE = {c["id_cliente"]: c["estatus_socio"] for c in clientes}

# ---------------------------------------------------------------------------
# 4. Cuenta_Ahorro
# ---------------------------------------------------------------------------
def saldo_por_producto(id_prod):
    medianas = {"PA01": 6500, "PA02": 25000, "PA03": 32000, "PA04": 42000,
                "PA05": 2500, "PA06": 4500, "PA07": 4000}
    s = rnd.lognormvariate(0, 0.85) * medianas[id_prod]
    if id_prod in ("PA03", "PA04") and rnd.random() < 0.03:   # grandes ahorradores (> tope UDIS)
        s = rnd.uniform(225_000, 650_000)
    return round(s, 2)


def vencimiento(id_prod, apertura):
    p = PROD[id_prod]
    if p["disponibilidad_inmediata"]:
        return None
    if id_prod == "PA06":                         # navideño: vence el 15 de diciembre
        v = date(apertura.year, 12, 15)
        return v if v > apertura else date(apertura.year + 1, 12, 15)
    if id_prod == "PA07":                         # escolar: vence el 1 de agosto
        v = date(apertura.year, 8, 1)
        return v if v > apertura else date(apertura.year + 1, 8, 1)
    v = apertura + timedelta(days=p["plazo_minimo_dias"])
    while v <= FECHA_CORTE:                       # renovación automática del plazo fijo
        v += timedelta(days=p["plazo_minimo_dias"])
    return v


cuentas, n_cta = [], 0
for c in clientes:
    if c["estatus_socio"] == "Baja":
        continue
    n = rnd.choices([1, 2, 3], weights=[55, 33, 12])[0]
    prods = ["PA01"] + rnd.sample(["PA02", "PA03", "PA04", "PA05", "PA06", "PA07", "PA01"], n - 1)
    for id_prod in prods:
        n_cta += 1
        if id_prod in ("PA06", "PA07"):
            apertura = fecha_aleatoria(date(2025, 12, 16), FECHA_CORTE)
        else:
            apertura = fecha_reciente_ponderada()
        saldo = saldo_por_producto(id_prod)
        if c["estatus_socio"] == "Inactivo":
            saldo = round(saldo * rnd.uniform(0.05, 0.4), 2)
        tasa = PROD[id_prod]["tasa_interes_anual"]
        dias_devengo = min((FECHA_CORTE - apertura).days, PROD[id_prod]["plazo_minimo_dias"] or 30)
        intereses = round(saldo * tasa / 100 * dias_devengo / 365, 2)
        v = vencimiento(id_prod, apertura)
        cuentas.append({
            "id_cuenta": f"CA{n_cta:06d}", "id_cliente": c["id_cliente"],
            "id_caja": caja_de_cliente[c["id_cliente"]], "id_producto": id_prod,
            "fecha_apertura": apertura.isoformat(),
            "fecha_vencimiento": v.isoformat() if v else "",
            "saldo_actual": f"{saldo:.2f}", "intereses_devengados": f"{intereses:.2f}",
        })

# ---------------------------------------------------------------------------
# 5. Credito_Prestamo
# ---------------------------------------------------------------------------
PERFIL_DESTINO = {   # monto (min,max), tasa (min,max), plazo (min,max) meses, peso
    "Personal / Consumo": ((8_000, 70_000), (24.0, 32.0), (6, 24), 48),
    "Vivienda": ((120_000, 450_000), (12.0, 15.0), (60, 180), 12),
    "Comercializacion": ((30_000, 200_000), (18.0, 24.0), (12, 36), 22),
    "Produccion": ((40_000, 250_000), (16.0, 22.0), (12, 48), 17),
}
creditos, n_cred = [], 0
for c in clientes:
    e = c["estatus_socio"]
    prob = {"Activo": 0.32, "Inactivo": 0.20, "Suspendido": 0.85, "Baja": 0.25}[e]
    if rnd.random() > prob:
        continue
    for _ in range(rnd.choices([1, 2], weights=[80, 20])[0]):
        n_cred += 1
        destino = rnd.choices(list(PERFIL_DESTINO), weights=[p[3] for p in PERFIL_DESTINO.values()])[0]
        (mmin, mmax), (tmin, tmax), (pmin, pmax), _ = PERFIL_DESTINO[destino]
        monto = round(rnd.uniform(mmin, mmax), -2)
        plazo = rnd.randint(pmin, pmax)
        if rnd.random() < 0.35:
            otorgado = fecha_aleatoria(date(2025, 12, 1), FECHA_CORTE)
        else:
            otorgado = fecha_aleatoria(date(2021, 1, 1), date(2025, 11, 30))
        meses_trans = (FECHA_CORTE.year - otorgado.year) * 12 + FECHA_CORTE.month - otorgado.month
        avance = min(1.0, meses_trans / plazo)
        if e == "Suspendido":            # mora: amortiza mucho menos de lo pactado
            avance *= rnd.uniform(0.1, 0.5)
        elif e == "Inactivo":
            avance *= rnd.uniform(0.5, 0.9)
        elif e == "Baja":                # Baja exige adeudos liquidados
            avance = 1.0
        saldo = round(monto * (1 - avance) ** 0.9, 2)
        creditos.append({
            "id_credito": f"CR{n_cred:06d}", "id_cliente": c["id_cliente"],
            "destino_credito": destino, "fecha_otorgamiento": otorgado.isoformat(),
            "monto_prestamo": f"{monto:.2f}", "tasa_interes_anual": f"{rnd.uniform(tmin, tmax):.2f}",
            "plazo_meses": plazo, "saldo_insoluto": f"{saldo:.2f}",
        })

# ---------------------------------------------------------------------------
# 6. Esquema_Proteccion_Pago (trámites de las cajas en liquidación)
# ---------------------------------------------------------------------------
saldos_cliente_caja = {}
for cta in cuentas:
    k = (cta["id_cliente"], cta["id_caja"])
    saldos_cliente_caja[k] = saldos_cliente_caja.get(k, 0) + float(cta["saldo_actual"]) + float(cta["intereses_devengados"])

tramites, n_tr = [], 0
for (id_cliente, id_caja), monto in sorted(saldos_cliente_caja.items()):
    if id_caja not in INTERVENCIONES or rnd.random() > (0.14 if monto < 220_000 else 0.95):
        continue
    n_tr += 1
    interv = INTERVENCIONES[id_caja]
    solicitud = interv + timedelta(days=rnd.randint(3, 30))
    dias_disp = (FECHA_CORTE - interv).days
    if id_caja == "CJ005":     # intervenida hace ~229 días: casi todo debería estar cerrado
        estatus = rnd.choices(["Liquidacion Total Finiquitada", "Pago Preventivo Efectuado",
                               "En Evaluacion de Comite"], weights=[78, 15, 7])[0]
    else:                      # intervenida hace ~128 días: flujo en curso
        estatus = rnd.choices(["Solicitud Presentada", "En Evaluacion de Comite",
                               "Pago Preventivo Efectuado", "Liquidacion Total Finiquitada"],
                              weights=[18, 32, 38, 12])[0]
    f_pago = f_liq = None
    if estatus in ("Pago Preventivo Efectuado", "Liquidacion Total Finiquitada"):
        f_pago = solicitud + timedelta(days=rnd.randint(10, 45))
    if estatus == "Liquidacion Total Finiquitada":
        f_liq = interv + timedelta(days=rnd.randint(110, min(205, dias_disp)))
        f_liq = max(f_liq, f_pago + timedelta(days=15))
    tramites.append({
        "id_tramite_pago": f"TR{n_tr:04d}", "id_caja": id_caja, "id_cliente": id_cliente,
        "fecha_intervencion": interv.isoformat(), "fecha_solicitud": solicitud.isoformat(),
        "fecha_pago_preventivo": f_pago.isoformat() if f_pago else "",
        "fecha_liquidacion": f_liq.isoformat() if f_liq else "",
        "monto_reclamado_pesos": f"{monto:.2f}", "limite_cobertura_udis": 25000,
        "porcentaje_pago_preventivo": "50.00", "estatus_tramite": estatus,
    })

# ---------------------------------------------------------------------------
# 7. Inyección de errores intencionales (para probar las validaciones)
# ---------------------------------------------------------------------------
def tomar(lista, n):
    return rnd.sample(lista, n)

# Cliente: certificado <= 0, estatus fuera de catálogo, formato sucio y un duplicado
for c in tomar(clientes, 3):
    c["certificado_aportacion"] = rnd.choice(["0.00", "-500.00", ""])
for c in tomar(clientes, 2):
    c["estatus_socio"] = "Moroso"
for c in tomar(clientes, 6):
    if c["estatus_socio"] in ("Activo", "Inactivo"):
        c["estatus_socio"] = rnd.choice(["  activo", "ACTIVO ", "inactivo"]) if c["estatus_socio"] == "Activo" else "INACTIVO"
for c in tomar(clientes, 5):
    c["certificado_aportacion"] = f"${float(c['certificado_aportacion'] or 1000):,.2f}"
dup = dict(rnd.choice(clientes))
dup["nombres"] = dup["nombres"] + " (captura doble)"
clientes.append(dup)

# Cuenta: vencimiento antes de apertura, saldos negativos, huérfanas, plazo sin vencimiento
plazo_ctas = [c for c in cuentas if c["fecha_vencimiento"]]
for c in tomar(plazo_ctas, 3):
    c["fecha_vencimiento"] = (date.fromisoformat(c["fecha_apertura"]) - timedelta(days=rnd.randint(5, 60))).isoformat()
for c in tomar(cuentas, 2):
    c["saldo_actual"] = f"-{c['saldo_actual']}"
for c in tomar(cuentas, 2):
    c["id_cliente"] = f"CL9{rnd.randint(1000, 9999)}"
for c in tomar(plazo_ctas, 2):
    c["fecha_vencimiento"] = ""
for c in tomar(cuentas, 8):          # formato de origen distinto (dd/mm/aaaa y moneda con $)
    d = date.fromisoformat(c["fecha_apertura"])
    c["fecha_apertura"] = d.strftime("%d/%m/%Y")
    c["saldo_actual"] = f"${float(c['saldo_actual'].lstrip('-')):,.2f}"

# Credito: saldo > monto, acentos, destino inválido, saldo negativo
for c in tomar(creditos, 3):
    c["saldo_insoluto"] = f"{float(c['monto_prestamo']) * 1.15:.2f}"
for c in tomar([c for c in creditos if c["destino_credito"] in ("Produccion", "Comercializacion")], 6):
    c["destino_credito"] = {"Produccion": "Producción", "Comercializacion": "COMERCIALIZACIÓN"}[c["destino_credito"]]
for c in tomar(creditos, 2):
    c["destino_credito"] = "Automotriz"
for c in tomar(creditos, 1):
    c["saldo_insoluto"] = "-1500.00"

# Trámites: estatus inválido, acentos, monto 0
for t in tomar(tramites, 2):
    t["estatus_tramite"] = "Pagado"
for t in tomar([t for t in tramites if t["estatus_tramite"] == "En Evaluacion de Comite"], 3):
    t["estatus_tramite"] = "En Evaluación de Comité"
for t in tomar(tramites, 1):
    t["monto_reclamado_pesos"] = "0.00"

rnd.shuffle(cuentas)

# ---------------------------------------------------------------------------
# 8. Escritura de CSV
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    DIR_RAW.mkdir(parents=True, exist_ok=True)
    print("Generando datos simulados (semilla %d, corte %s)" % (SEMILLA, FECHA_CORTE))
    escribir_csv("Caja_Ahorro", list(cajas[0]), cajas)
    escribir_csv("Producto_Ahorro", list(productos[0]), productos)
    escribir_csv("Cliente", list(clientes[0]), clientes)
    escribir_csv("Cuenta_Ahorro", list(cuentas[0]), cuentas)
    escribir_csv("Credito_Prestamo", list(creditos[0]), creditos)
    escribir_csv("Esquema_Proteccion_Pago", list(tramites[0]), tramites)
