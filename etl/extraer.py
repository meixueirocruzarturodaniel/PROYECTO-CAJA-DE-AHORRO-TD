"""
Fase 1 · EXTRACCIÓN
Lee los CSV crudos de data/raw/ como texto (dtype=str) para que ningún valor
se pierda o se convierta de forma implícita antes de validarlo.
"""
import pandas as pd

from config import ARCHIVOS_RAW, DIR_RAW


def extraer() -> dict[str, pd.DataFrame]:
    datos = {}
    for entidad, archivo in ARCHIVOS_RAW.items():
        ruta = DIR_RAW / archivo
        if not ruta.exists():
            raise FileNotFoundError(
                f"Falta {ruta}. Ejecuta primero: python etl/generar_datos_simulados.py")
        df = pd.read_csv(ruta, dtype=str, keep_default_na=False, encoding="utf-8")
        df.columns = [c.strip().lower() for c in df.columns]
        datos[entidad] = df
        print(f"  [E] {entidad:<25} {len(df):>6} filas leídas de {archivo}")
    return datos
