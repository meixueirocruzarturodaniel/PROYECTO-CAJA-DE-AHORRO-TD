"""
Fase 3 · CARGA
Crea la base SQLite a partir de db/schema.sql (con llaves foráneas y CHECK)
e inserta los datos ya validados en orden de dependencia. Todo ocurre dentro
de una transacción: si cualquier fila viola una restricción, no se carga nada.
También guarda la bitácora de calidad en data/processed/.
"""
import json
import sqlite3

import pandas as pd

from config import (DIR_DB, DIR_PROCESSED, RUTA_DB, RUTA_RECHAZOS, RUTA_REPORTE_CALIDAD,
                    RUTA_SCHEMA)

COLUMNAS = {  # columnas que existen en cada tabla del esquema físico (descarta auxiliares)
    "Caja_Ahorro": ["id_caja", "razon_social", "nombre_comercial", "autorizada_cnbv", "nivel_operacion",
                    "inscrita_fondo_proteccion", "cobertura_maxima_udis"],
    "Producto_Ahorro": ["id_producto", "nombre_producto", "tipo_ahorro", "disponibilidad_inmediata",
                        "plazo_minimo_dias", "tasa_interes_anual"],
    "Cliente": ["id_cliente", "nombres", "ap_pat", "ap_mat", "rfc", "curp", "calle", "municipio", "cp",
                "estado", "fecha_alta", "certificado_aportacion", "estatus_socio"],
    "Cuenta_Ahorro": ["id_cuenta", "id_cliente", "id_caja", "id_producto", "fecha_apertura",
                      "fecha_vencimiento", "saldo_actual", "intereses_devengados"],
    "Credito_Prestamo": ["id_credito", "id_cliente", "destino_credito", "fecha_otorgamiento",
                         "monto_prestamo", "tasa_interes_anual", "plazo_meses", "saldo_insoluto"],
    "Esquema_Proteccion_Pago": [
        "id_tramite_pago", "id_caja", "id_cliente", "fecha_intervencion", "fecha_solicitud",
        "fecha_pago_preventivo", "fecha_liquidacion", "monto_reclamado_pesos", "limite_cobertura_udis",
        "porcentaje_pago_preventivo", "estatus_tramite", "valor_udi", "tope_cobertura_mxn",
        "monto_cubierto_mxn", "monto_cubierto_udis", "monto_excedente_mxn", "pago_preventivo_mxn",
        "remanente_por_pagar_mxn", "fecha_limite_legal", "dias_transcurridos", "dias_restantes_plazo",
        "cumple_plazo_legal", "semaforo_plazo"],
}


def cargar(limpio: dict, bitacora: pd.DataFrame, params: dict, totales_raw: dict):
    DIR_DB.mkdir(parents=True, exist_ok=True)
    DIR_PROCESSED.mkdir(parents=True, exist_ok=True)

    con = sqlite3.connect(RUTA_DB)
    try:
        con.executescript(RUTA_SCHEMA.read_text(encoding="utf-8"))   # recrea tablas, vistas e índices
        con.execute("PRAGMA foreign_keys = ON")
        with con:                                                     # una sola transacción
            for entidad, columnas in COLUMNAS.items():
                df = limpio[entidad][columnas].replace({"": None})
                df = df.astype(object).where(df.notna(), None)          # NaN/NaT -> NULL
                marcadores = ",".join("?" * len(columnas))
                con.executemany(f"INSERT INTO {entidad} ({','.join(columnas)}) VALUES ({marcadores})",
                                df.itertuples(index=False, name=None))
                print(f"  [L] {entidad:<25} {len(df):>6} filas cargadas en SQLite")
            con.executemany("INSERT INTO parametros VALUES (?, ?)",
                            [(k, str(v)) for k, v in params.items()])
            con.executemany("INSERT INTO bitacora_etl VALUES (?,?,?,?,?,?)",
                            bitacora.itertuples(index=False, name=None))
        # Verificación de integridad referencial a nivel motor
        huerfanas = con.execute("PRAGMA foreign_key_check").fetchall()
        if huerfanas:
            raise RuntimeError(f"Integridad referencial violada: {huerfanas[:5]}")
    finally:
        con.close()

    # Archivos de calidad de datos para auditoría / documentación
    bitacora.to_csv(RUTA_RECHAZOS, index=False, encoding="utf-8-sig")
    reporte = {
        "fecha_corte": params["fecha_corte"],
        "por_entidad": {
            e: {
                "filas_leidas": int(totales_raw[e]),
                "filas_cargadas": int(len(limpio[e])),
                "rechazadas": int(((bitacora.entidad == e) & (bitacora.accion == "RECHAZADO")).sum()),
                "corregidas": int(((bitacora.entidad == e) & (bitacora.accion == "CORREGIDO")).sum()),
                "advertencias": int(((bitacora.entidad == e) & (bitacora.accion == "ADVERTENCIA")).sum()),
            } for e in COLUMNAS
        },
        "rechazos_por_regla": (bitacora[bitacora.accion == "RECHAZADO"]
                               .groupby(["entidad", "regla"]).size()
                               .reset_index(name="filas").to_dict(orient="records")),
    }
    RUTA_REPORTE_CALIDAD.write_text(json.dumps(reporte, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  [L] Bitácora: {len(bitacora)} incidencias -> {RUTA_RECHAZOS.name}, {RUTA_REPORTE_CALIDAD.name}")
