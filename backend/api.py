"""
API REST local (solo biblioteca estándar) para el Dashboard SOCAP.

    python backend/api.py            # http://localhost:8000
    python backend/api.py --puerto 5000

Endpoints (GET, respuesta JSON, CORS abierto para el frontend local):
    /api/salud                         estado del servicio y fecha de corte
    /api/dashboard                     objeto completo (igual a dashboard_data.json)
    /api/resumen                       tarjetas del Nivel 1
    /api/cajas                         cajas con banderas CNBV / Fondo de Protección
    /api/kpis                          los 8 KPIs
    /api/kpis/KPI-03                   un KPI por id
    /api/series                        series mensuales (captación, vencimientos, colocación)
    /api/destino-credito               desglose por destino_credito (Nivel 3)
    /api/riesgo-estatus                saldo insoluto por estatus_socio
    /api/proteccion?estatus=...&caja=  registros de Esquema_Proteccion_Pago (Nivel 4)
    /                                  redirige a /frontend/index.html (mismo origen)
"""
import json
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kpis  # noqa: E402
from config import ESTATUS_TRAMITE, RAIZ  # noqa: E402


def _uno_de_kpis(con, id_kpi):
    encontrados = [k for k in kpis.calcular_kpis(con) if k["id"].upper() == id_kpi.upper()]
    return encontrados[0] if encontrados else None


RUTAS = {
    "/api/dashboard": lambda con, q: kpis.construir_dashboard(con),
    "/api/resumen": lambda con, q: kpis.resumen(con, kpis.parametros(con)),
    "/api/cajas": lambda con, q: kpis.cajas(con),
    "/api/kpis": lambda con, q: kpis.calcular_kpis(con),
    "/api/series": lambda con, q: kpis.series_mensuales(con, kpis.parametros(con)),
    "/api/destino-credito": lambda con, q: kpis.desglose_destino(con),
    "/api/riesgo-estatus": lambda con, q: kpis.riesgo_por_estatus(con),
    "/api/proteccion": lambda con, q: kpis.registros_proteccion(
        con, q.get("estatus", [None])[0], q.get("caja", [None])[0]),
    "/api/salud": lambda con, q: {"estado": "ok", **{k: v for k, v in kpis.parametros(con).items()
                                                      if k in ("fecha_corte", "valor_udi")}},
}


class Manejador(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(RAIZ), **kwargs)

    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        super().end_headers()

    def _json(self, codigo, cuerpo):
        datos = json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def do_GET(self):
        url = urlparse(self.path)
        ruta = unquote(url.path).rstrip("/")
        if ruta == "":                         # raíz -> dashboard
            self.send_response(302)
            self.send_header("Location", "/frontend/index.html")
            return self.end_headers()
        if not ruta.startswith("/api"):
            return super().do_GET()            # archivos estáticos (frontend/ y data/processed/)
        q = parse_qs(url.query)
        if "estatus" in q and q["estatus"][0] not in ESTATUS_TRAMITE:
            return self._json(400, {"error": "estatus inválido", "validos": ESTATUS_TRAMITE})
        try:
            con = kpis.conectar()
        except FileNotFoundError as e:
            return self._json(503, {"error": str(e)})
        try:
            if ruta.startswith("/api/kpis/"):
                k = _uno_de_kpis(con, ruta.rsplit("/", 1)[1])
                return self._json(200, k) if k else self._json(404, {"error": "KPI no encontrado"})
            if ruta in RUTAS:
                return self._json(200, RUTAS[ruta](con, q))
            return self._json(404, {"error": "Ruta no encontrada", "rutas": sorted(RUTAS) + ["/api/kpis/<id>"]})
        finally:
            con.close()


def main():
    puerto = int(sys.argv[sys.argv.index("--puerto") + 1]) if "--puerto" in sys.argv else 8000
    servidor = ThreadingHTTPServer(("127.0.0.1", puerto), Manejador)
    print(f"API SOCAP escuchando en http://localhost:{puerto}  (Ctrl+C para detener)")
    print(f"  Prueba: http://localhost:{puerto}/api/kpis")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor detenido.")


if __name__ == "__main__":
    main()
