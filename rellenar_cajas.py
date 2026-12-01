import csv
import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
RUTA_CSV = RAIZ / "data" / "raw" / "esquema_proteccion_pago.csv"
RUTA_DB = RAIZ / "db" / "socap.db"
FECHA_CORTE = date(2026, 11, 25)
REGISTROS_POR_CAJA = 35

ESTATUS_OPCIONES = [
    "Solicitud Presentada",
    "En Evaluacion de Comite",
    "Pago Preventivo Efectuado",
    "Liquidacion Total Finiquitada",
]

PERFILES_CAJA = {
    "CJ001": {
        "interv_min": date(2026, 5, 1),
        "interv_max": date(2026, 9, 20),
        "pesos_estatus": [0.35, 0.30, 0.25, 0.10],
        "monto_min": 2500.0,
        "monto_max": 295000.0,
    },
    "CJ002": {
        "interv_min": date(2026, 5, 10),
        "interv_max": date(2026, 10, 1),
        "pesos_estatus": [0.30, 0.35, 0.25, 0.10],
        "monto_min": 1800.0,
        "monto_max": 260000.0,
    },
    "CJ003": {
        "interv_min": date(2026, 6, 1),
        "interv_max": date(2026, 10, 15),
        "pesos_estatus": [0.40, 0.30, 0.20, 0.10],
        "monto_min": 1500.0,
        "monto_max": 185000.0,
    },
    "CJ004": {
        "interv_min": date(2026, 7, 20),
        "interv_max": date(2026, 9, 10),
        "pesos_estatus": [0.25, 0.30, 0.30, 0.15],
        "monto_min": 3200.0,
        "monto_max": 320000.0,
    },
    "CJ005": {
        "interv_min": date(2026, 4, 10),
        "interv_max": date(2026, 7, 15),
        "pesos_estatus": [0.10, 0.15, 0.25, 0.50],
        "monto_min": 2200.0,
        "monto_max": 340000.0,
    },
}


def fecha_aleatoria(rng, inicio, fin):
    if fin <= inicio:
        return inicio
    dias = (fin - inicio).days
    return inicio + timedelta(days=rng.randint(0, dias))


def main():
    rng = random.Random(20261129)
    con = sqlite3.connect(RUTA_DB)
    clientes_por_caja = {}
    for cid, _ in con.execute("SELECT id_caja, razon_social FROM Caja_Ahorro ORDER BY id_caja"):
        filas_cli = con.execute(
            "SELECT DISTINCT id_cliente FROM Cuenta_Ahorro WHERE id_caja = ? ORDER BY id_cliente",
            (cid,),
        ).fetchall()
        clientes_por_caja[cid] = [r[0] for r in filas_cli]
    con.close()

    with open(RUTA_CSV, mode="r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        existentes = list(reader)

    max_num = 0
    for row in existentes:
        folio = (row.get("id_tramite_pago") or "").strip()
        if folio.startswith("TR") and folio[2:].isdigit():
            max_num = max(max_num, int(folio[2:]))

    nuevas_filas = []
    for cid in ["CJ001", "CJ002", "CJ003", "CJ004", "CJ005"]:
        pool_clientes = clientes_por_caja.get(cid, [])
        if not pool_clientes:
            continue
        perfil = PERFILES_CAJA[cid]
        for _ in range(REGISTROS_POR_CAJA):
            max_num += 1
            folio = f"TR{max_num:04d}"
            id_cliente = rng.choice(pool_clientes)
            estatus = rng.choices(ESTATUS_OPCIONES, weights=perfil["pesos_estatus"], k=1)[0]

            f_interv = fecha_aleatoria(rng, perfil["interv_min"], perfil["interv_max"])
            f_sol = fecha_aleatoria(rng, f_interv, min(FECHA_CORTE, f_interv + timedelta(days=25)))

            f_prev_str = ""
            f_liq_str = ""
            if estatus in ("Pago Preventivo Efectuado", "Liquidacion Total Finiquitada"):
                f_prev = fecha_aleatoria(rng, f_sol, min(FECHA_CORTE, f_sol + timedelta(days=20)))
                f_prev_str = f_prev.isoformat()
                if estatus == "Liquidacion Total Finiquitada":
                    f_liq = fecha_aleatoria(rng, f_prev, min(FECHA_CORTE, f_prev + timedelta(days=90)))
                    f_liq_str = f_liq.isoformat()

            if rng.random() < 0.18:
                monto = round(rng.uniform(225000.0, perfil["monto_max"]), 2)
            else:
                monto = round(rng.uniform(perfil["monto_min"], 220000.0), 2)

            nuevas_filas.append({
                "id_tramite_pago": folio,
                "id_caja": cid,
                "id_cliente": id_cliente,
                "fecha_intervencion": f_interv.isoformat(),
                "fecha_solicitud": f_sol.isoformat(),
                "fecha_pago_preventivo": f_prev_str,
                "fecha_liquidacion": f_liq_str,
                "monto_reclamado_pesos": f"{monto:.2f}",
                "limite_cobertura_udis": "25000",
                "porcentaje_pago_preventivo": "50.0",
                "estatus_tramite": estatus,
            })

    with open(RUTA_CSV, mode="a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writerows(nuevas_filas)

    print(f"Agregados {len(nuevas_filas)} registros ({REGISTROS_POR_CAJA} por caja) a {RUTA_CSV}")


if __name__ == "__main__":
    main()