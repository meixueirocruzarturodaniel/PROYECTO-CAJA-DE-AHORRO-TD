"""
Exporta todo lo que necesita el Frontend a data/processed/dashboard_data.json
para que el dashboard funcione sin servidor y sin internet.

    python backend/exportar_dashboard.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kpis import construir_dashboard  # noqa: E402
from config import RUTA_DASHBOARD_JSON  # noqa: E402  (kpis ya agregó etl/ al path)


def exportar(ruta=RUTA_DASHBOARD_JSON):
    datos = construir_dashboard()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    # Copia como módulo JS: permite abrir index.html con doble clic (file://) sin bloqueo CORS
    (ruta.parent / "dashboard_data.js").write_text(
        "window.DASHBOARD_DATA = " + json.dumps(datos, ensure_ascii=False) + ";\n", encoding="utf-8")
    return ruta


if __name__ == "__main__":
    print(exportar())
