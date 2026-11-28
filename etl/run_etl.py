"""
Punto de entrada del pipeline completo.

    python etl/run_etl.py            # Extrae -> Transforma/Valida -> Carga -> exporta JSON del dashboard
    python etl/run_etl.py --regenerar  # además vuelve a generar los CSV simulados de data/raw/
"""
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from config import RUTA_DB, cargar_parametros  # noqa: E402
from extraer import extraer  # noqa: E402
from transformar import transformar  # noqa: E402
from cargar import cargar  # noqa: E402


def main():
    inicio = time.perf_counter()
    if "--regenerar" in sys.argv:
        subprocess.run([sys.executable, str(Path(__file__).parent / "generar_datos_simulados.py")], check=True)

    params = cargar_parametros()
    print(f"ETL SOCAP · corte {params['fecha_corte']} · UDI = {params['valor_udi']}")

    print("1) EXTRACCIÓN")
    crudos = extraer()
    print("2) TRANSFORMACIÓN / VALIDACIÓN")
    limpio, bitacora = transformar(crudos, params)
    print("3) CARGA")
    cargar(limpio, bitacora, params, {e: len(df) for e, df in crudos.items()})

    print("4) EXPORTACIÓN PARA EL DASHBOARD")
    from exportar_dashboard import exportar  # import tardío: requiere la BD ya cargada
    ruta = exportar()
    print(f"  [OK] {ruta}")
    print(f"Base de datos: {RUTA_DB}  ·  {time.perf_counter() - inicio:.2f} s")


if __name__ == "__main__":
    main()
