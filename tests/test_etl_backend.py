"""
Pruebas del ETL y del backend.   Ejecutar desde la raíz del repo:

    python -m unittest discover -s tests -v

Requiere haber corrido antes:  python etl/run_etl.py
"""
import json
import sqlite3
import sys
import threading
import unittest
import urllib.request
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "etl"))
sys.path.insert(0, str(RAIZ / "backend"))

import kpis  # noqa: E402
from config import RUTA_DB, cargar_parametros  # noqa: E402
from transformar import Bitacora, a_fecha, a_numero, normalizar_catalogo, transformar_proteccion  # noqa: E402
from config import DESTINOS_CREDITO, ESTATUS_TRAMITE  # noqa: E402


class TestFuncionesLimpieza(unittest.TestCase):
    def test_numero_con_formato_moneda(self):
        s = a_numero(pd.Series(["$1,250.50", "300", "", "abc"]))
        self.assertEqual(s[0], 1250.50)
        self.assertEqual(s[1], 300)
        self.assertTrue(pd.isna(s[2]) and pd.isna(s[3]))

    def test_fechas_iso_y_dd_mm_aaaa(self):
        s = a_fecha(pd.Series(["2026-11-25", "25/11/2026", "", "2026-13-01"]))
        self.assertEqual(s[0], s[1])
        self.assertTrue(pd.isna(s[2]) and pd.isna(s[3]))

    def test_catalogo_normaliza_acentos_y_mayusculas(self):
        s = normalizar_catalogo(pd.Series(["Producción", "COMERCIALIZACIÓN", " vivienda ", "Automotriz"]),
                                DESTINOS_CREDITO)
        self.assertEqual(list(s[:3]), ["Produccion", "Comercializacion", "Vivienda"])
        self.assertTrue(pd.isna(s[3]))

    def test_calculo_tope_pago_preventivo_y_plazo(self):
        params = {"valor_udi": 8.0, "plazo_legal_dias": 180, "fecha_corte": "2026-11-25",
                  "porcentaje_pago_preventivo": 50.0}
        df = pd.DataFrame([
            # reclamado por arriba del tope (25,000 * 8 = 200,000)
            {"id_tramite_pago": "T1", "id_caja": "C1", "id_cliente": "X1", "fecha_intervencion": "2026-06-01",
             "fecha_solicitud": "2026-06-05", "fecha_pago_preventivo": "2026-06-20", "fecha_liquidacion": "",
             "monto_reclamado_pesos": "250000", "limite_cobertura_udis": "25000",
             "porcentaje_pago_preventivo": "50", "estatus_tramite": "Pago Preventivo Efectuado"},
            # reclamado por debajo del tope, liquidado en 150 días
            {"id_tramite_pago": "T2", "id_caja": "C1", "id_cliente": "X1", "fecha_intervencion": "2026-06-01",
             "fecha_solicitud": "2026-06-05", "fecha_pago_preventivo": "2026-06-20",
             "fecha_liquidacion": "2026-10-29", "monto_reclamado_pesos": "80000", "limite_cobertura_udis": "25000",
             "porcentaje_pago_preventivo": "", "estatus_tramite": "liquidacion total finiquitada"},
        ])
        cli = pd.DataFrame({"id_cliente": ["X1"]})
        caj = pd.DataFrame({"id_caja": ["C1"]})
        r = transformar_proteccion(df, Bitacora(), cli, caj, params).set_index("id_tramite_pago")
        self.assertEqual(r.loc["T1", "tope_cobertura_mxn"], 200000)
        self.assertEqual(r.loc["T1", "monto_cubierto_mxn"], 200000)
        self.assertEqual(r.loc["T1", "monto_excedente_mxn"], 50000)
        self.assertEqual(r.loc["T1", "pago_preventivo_mxn"], 100000)
        self.assertEqual(r.loc["T1", "remanente_por_pagar_mxn"], 100000)
        self.assertEqual(r.loc["T1", "dias_transcurridos"], 177)        # 1-jun -> 25-nov
        self.assertEqual(r.loc["T1", "semaforo_plazo"], "Rojo")
        self.assertEqual(r.loc["T2", "pago_preventivo_mxn"], 40000)     # 50 % por defecto
        self.assertEqual(r.loc["T2", "dias_transcurridos"], 150)
        self.assertEqual(r.loc["T2", "cumple_plazo_legal"], 1)
        self.assertEqual(r.loc["T2", "estatus_tramite"], "Liquidacion Total Finiquitada")


class TestReglasEnBaseDeDatos(unittest.TestCase):
    """Ninguna fila cargada debe violar las reglas del documento del Analista."""

    @classmethod
    def setUpClass(cls):
        cls.con = sqlite3.connect(RUTA_DB)

    @classmethod
    def tearDownClass(cls):
        cls.con.close()

    def cero(self, sql):
        self.assertEqual(self.con.execute(sql).fetchone()[0], 0, sql)

    def test_reglas(self):
        self.cero("SELECT COUNT(*) FROM Cliente WHERE certificado_aportacion <= 0")
        self.cero("SELECT COUNT(*) FROM Cliente WHERE estatus_socio NOT IN ('Activo','Inactivo','Suspendido','Baja')")
        self.cero("SELECT COUNT(*) FROM Cuenta_Ahorro WHERE fecha_vencimiento <= fecha_apertura")
        self.cero("""SELECT COUNT(*) FROM Cuenta_Ahorro c JOIN Producto_Ahorro p USING(id_producto)
                     WHERE p.disponibilidad_inmediata = 0 AND c.fecha_vencimiento IS NULL""")
        self.cero("SELECT COUNT(*) FROM Credito_Prestamo WHERE saldo_insoluto < 0 OR saldo_insoluto > monto_prestamo")
        self.cero("""SELECT COUNT(*) FROM Credito_Prestamo WHERE destino_credito NOT IN
                     ('Personal / Consumo','Vivienda','Produccion','Comercializacion')""")
        self.cero("SELECT COUNT(*) FROM Esquema_Proteccion_Pago WHERE estatus_tramite NOT IN (%s)"
                  % ",".join(f"'{e}'" for e in ESTATUS_TRAMITE))
        self.cero("SELECT COUNT(*) FROM Esquema_Proteccion_Pago WHERE monto_cubierto_udis > 25000.01")
        self.assertEqual(self.con.execute("PRAGMA foreign_key_check").fetchall(), [])


class TestKPIsContraCalculoIndependiente(unittest.TestCase):
    """Recalcula los 8 KPIs con pandas (sin reutilizar el SQL del backend) y compara."""

    @classmethod
    def setUpClass(cls):
        con = sqlite3.connect(RUTA_DB)
        cls.t = {n: pd.read_sql(f"SELECT * FROM {n}", con) for n in
                 ("Cliente", "Cuenta_Ahorro", "Producto_Ahorro", "Credito_Prestamo", "Esquema_Proteccion_Pago")}
        con.close()
        cls.k = {x["id"]: x["valor"] for x in kpis.calcular_kpis()}
        cls.udi = cargar_parametros()["valor_udi"]

    def test_los_8_kpis(self):
        cl, cu, pr, cr, ep = (self.t[n] for n in ("Cliente", "Cuenta_Ahorro", "Producto_Ahorro",
                                                  "Credito_Prestamo", "Esquema_Proteccion_Pago"))
        esperado = {}
        esperado["KPI-01"] = cl[cl.estatus_socio != "Baja"].certificado_aportacion.sum() / cr.saldo_insoluto.sum() * 100
        cp = cu.merge(pr, on="id_producto")
        esperado["KPI-02"] = (cp[cp.disponibilidad_inmediata == 1].saldo_actual.sum()
                              / (cp.saldo_actual + cp.intereses_devengados).sum() * 100)
        esperado["KPI-03"] = cr.saldo_insoluto.sum() / cr.monto_prestamo.sum() * 100
        esperado["KPI-04"] = (cr.groupby("destino_credito").saldo_insoluto.sum() / cr.saldo_insoluto.sum()).max() * 100
        v = cr[cr.saldo_insoluto > 0]
        a = cp[cp.saldo_actual > 0]
        esperado["KPI-05"] = ((v.tasa_interes_anual * v.saldo_insoluto).sum() / v.saldo_insoluto.sum()
                              - (a.tasa_interes_anual * a.saldo_actual).sum() / a.saldo_actual.sum())
        s = (cu.assign(t=cu.saldo_actual + cu.intereses_devengados).groupby(["id_cliente", "id_caja"]).t.sum())
        esperado["KPI-06"] = (s - 25000 * self.udi).clip(lower=0).sum() / s.sum() * 100
        esperado["KPI-07"] = ep.estatus_tramite.isin(["Pago Preventivo Efectuado",
                                                      "Liquidacion Total Finiquitada"]).mean() * 100
        esperado["KPI-08"] = ((ep.estatus_tramite == "Liquidacion Total Finiquitada")
                              & (ep.dias_transcurridos <= 180)).mean() * 100
        for id_kpi, val in esperado.items():
            with self.subTest(kpi=id_kpi):
                self.assertAlmostEqual(self.k[id_kpi], round(val, 2), places=2)


class TestAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import api
        api.Manejador.log_message = lambda *a: None
        cls.srv = api.ThreadingHTTPServer(("127.0.0.1", 0), api.Manejador)
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def get(self, ruta):
        with urllib.request.urlopen(self.base + ruta) as r:
            return json.loads(r.read().decode("utf-8"))

    def test_endpoints(self):
        self.assertEqual(len(self.get("/api/kpis")), 8)
        self.assertEqual(self.get("/api/kpis/KPI-07")["id"], "KPI-07")
        filtrado = self.get("/api/proteccion?estatus=Solicitud%20Presentada")
        self.assertTrue(filtrado and all(r["estatus_tramite"] == "Solicitud Presentada" for r in filtrado))
        self.assertEqual(len(self.get("/api/destino-credito")), 4)

    def test_json_exportado_igual_a_api(self):
        archivo = json.loads((RAIZ / "data" / "processed" / "dashboard_data.json").read_text(encoding="utf-8"))
        self.assertEqual(archivo["kpis"], self.get("/api/dashboard")["kpis"])


if __name__ == "__main__":
    unittest.main()
