"""
Configuración central del ETL y del backend del Dashboard SOCAP.

Todas las rutas son relativas a la raíz del repositorio, así que los scripts
funcionan igual en Windows, Linux o macOS sin modificar nada.
"""
import json
from pathlib import Path

# ---------------------------------------------------------------------------
# Rutas del proyecto
# ---------------------------------------------------------------------------
RAIZ = Path(__file__).resolve().parent.parent
DIR_RAW = RAIZ / "data" / "raw"
DIR_PROCESSED = RAIZ / "data" / "processed"
DIR_DB = RAIZ / "db"

RUTA_DB = DIR_DB / "socap.db"
RUTA_SCHEMA = DIR_DB / "schema.sql"
RUTA_PARAMETROS = DIR_RAW / "parametros.json"
RUTA_DASHBOARD_JSON = DIR_PROCESSED / "dashboard_data.json"
RUTA_RECHAZOS = DIR_PROCESSED / "rechazos_etl.csv"
RUTA_REPORTE_CALIDAD = DIR_PROCESSED / "reporte_calidad.json"

# Archivo CSV de entrada por entidad (orden = orden de carga por integridad referencial)
ARCHIVOS_RAW = {
    "Caja_Ahorro": "caja_ahorro.csv",
    "Producto_Ahorro": "producto_ahorro.csv",
    "Cliente": "cliente.csv",
    "Cuenta_Ahorro": "cuenta_ahorro.csv",
    "Credito_Prestamo": "credito_prestamo.csv",
    "Esquema_Proteccion_Pago": "esquema_proteccion_pago.csv",
}

# ---------------------------------------------------------------------------
# Catálogos cerrados (documento del Analista, sección Arquitectura del Modelo)
# ---------------------------------------------------------------------------
ESTATUS_SOCIO = ["Activo", "Inactivo", "Suspendido", "Baja"]
NIVELES_OPERACION = ["Básica", "I", "II", "III", "IV"]
TIPOS_AHORRO = [
    "Ahorro regular o a la vista",
    "Ahorro a plazo fijo",
    "Ahorro infantil o juvenil",
    "Ahorro navideño o escolar",
]
DESTINOS_CREDITO = ["Personal / Consumo", "Vivienda", "Produccion", "Comercializacion"]
ESTATUS_TRAMITE = [
    "Solicitud Presentada",
    "En Evaluacion de Comite",
    "Pago Preventivo Efectuado",
    "Liquidacion Total Finiquitada",
]

# ---------------------------------------------------------------------------
# Parámetros regulatorios
# ---------------------------------------------------------------------------
COBERTURA_MAXIMA_UDIS = 25_000          # Tope legal por ahorrador
PORCENTAJE_PAGO_PREVENTIVO = 50.00      # Anticipo inmediato (%)
PLAZO_LEGAL_DIAS = 180                  # Días naturales para liquidación total

# Umbrales del semáforo de plazo (días transcurridos desde la intervención)
SEMAFORO_PLAZO = {"verde_hasta": 120, "amarillo_hasta": 150}  # >150 rojo, >180 vencido


def cargar_parametros() -> dict:
    """Lee data/raw/parametros.json (valor de la UDI y fecha de corte).

    El valor de la UDI se mantiene como parámetro para poder actualizarlo con el
    dato oficial que publica Banco de México en el DOF sin tocar el código.
    """
    with open(RUTA_PARAMETROS, encoding="utf-8") as f:
        p = json.load(f)
    p.setdefault("cobertura_maxima_udis", COBERTURA_MAXIMA_UDIS)
    p.setdefault("porcentaje_pago_preventivo", PORCENTAJE_PAGO_PREVENTIVO)
    p.setdefault("plazo_legal_dias", PLAZO_LEGAL_DIAS)
    return p
