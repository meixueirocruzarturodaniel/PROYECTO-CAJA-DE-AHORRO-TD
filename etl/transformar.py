"""
Fase 2 · TRANSFORMACIÓN Y VALIDACIÓN
Limpia formatos, normaliza catálogos y aplica las reglas de negocio del
documento del Analista. Cada registro que no cumple una regla se envía a la
bitácora con su motivo (RECHAZADO), y cada valor que se pudo reparar sin
alterar su significado se registra como CORREGIDO.

Orden de validación = orden de dependencia referencial:
Caja_Ahorro, Producto_Ahorro -> Cliente -> Cuenta_Ahorro, Credito_Prestamo
-> Esquema_Proteccion_Pago.  Así, un hijo cuyo padre fue rechazado también
se rechaza (llave foránea huérfana) y la base nunca queda inconsistente.
"""
import re
import unicodedata
from datetime import date

import numpy as np
import pandas as pd

from config import (DESTINOS_CREDITO, ESTATUS_SOCIO, ESTATUS_TRAMITE, NIVELES_OPERACION,
                    SEMAFORO_PLAZO, TIPOS_AHORRO)


# ===========================================================================
# Bitácora de calidad de datos
# ===========================================================================
class Bitacora:
    def __init__(self):
        self.registros = []

    def anotar(self, entidad, df, mascara, campo, regla, accion="RECHAZADO", col_id=None):
        """Registra en la bitácora las filas de `df` donde `mascara` es True."""
        col_id = col_id or df.columns[0]
        for _, fila in df[mascara].iterrows():
            self.registros.append({
                "entidad": entidad, "id_registro": fila[col_id], "campo": campo,
                "valor_original": str(fila.get(campo, "")), "regla": regla, "accion": accion,
            })

    def rechazar(self, entidad, df, mascara, campo, regla):
        """Anota y elimina las filas inválidas. Devuelve el DataFrame limpio."""
        mascara = mascara.fillna(True)            # un valor no interpretable también es inválido
        self.anotar(entidad, df, mascara, campo, regla, "RECHAZADO")
        return df[~mascara].copy()

    def a_dataframe(self):
        return pd.DataFrame(self.registros,
                            columns=["entidad", "id_registro", "campo", "valor_original", "regla", "accion"])


# ===========================================================================
# Funciones de limpieza reutilizables
# ===========================================================================
def _clave(texto: str) -> str:
    """'  En Evaluación de COMITÉ ' -> 'en evaluacion de comite' (sin acentos/espacios extra)."""
    sin_acentos = "".join(ch for ch in unicodedata.normalize("NFD", str(texto))
                          if unicodedata.category(ch) != "Mn")
    return re.sub(r"\s+", " ", sin_acentos).strip().lower()


def normalizar_catalogo(serie: pd.Series, catalogo: list[str]) -> pd.Series:
    """Mapea variantes de escritura al valor oficial del catálogo cerrado.
    Lo que no coincide queda como NaN para ser rechazado después."""
    mapa = {_clave(v): v for v in catalogo}
    return serie.map(lambda x: mapa.get(_clave(x), np.nan))


def a_numero(serie: pd.Series) -> pd.Series:
    """'$1,250.50' -> 1250.50 ; '' o texto no numérico -> NaN."""
    limpia = serie.astype(str).str.replace(r"[\$,\s]", "", regex=True).replace("", np.nan)
    return pd.to_numeric(limpia, errors="coerce")


def a_fecha(serie: pd.Series) -> pd.Series:
    """Acepta 'AAAA-MM-DD' (ISO) y 'DD/MM/AAAA'. Vacío -> NaT."""
    iso = pd.to_datetime(serie, format="%Y-%m-%d", errors="coerce")
    dmy = pd.to_datetime(serie, format="%d/%m/%Y", errors="coerce")
    return iso.fillna(dmy)


def a_booleano(serie: pd.Series) -> pd.Series:
    mapa = {"true": 1, "1": 1, "si": 1, "verdadero": 1, "false": 0, "0": 0, "no": 0, "falso": 0}
    return serie.map(lambda x: mapa.get(_clave(x), np.nan))


def recortar_texto(df: pd.DataFrame) -> pd.DataFrame:
    for col in df.columns:
        df[col] = df[col].astype(str).str.strip().str.replace(r"\s+", " ", regex=True)
    return df


def marcar_correcciones(bit, entidad, df, original, nuevo, campo):
    """Anota como CORREGIDO cuando el valor limpio difiere del texto original."""
    cambio = nuevo.notna() & (original.astype(str) != nuevo.astype(str))
    bit.anotar(entidad, df, cambio, campo, "Normalización de formato / catálogo", "CORREGIDO")


def eliminar_duplicados(bit, entidad, df, col_id):
    dup = df.duplicated(subset=[col_id], keep="first")
    return bit.rechazar(entidad, df, dup, col_id, f"Llave primaria duplicada ({col_id})")


# ===========================================================================
# Transformación por entidad
# ===========================================================================
def transformar_caja(df, bit):
    E = "Caja_Ahorro"
    df = eliminar_duplicados(bit, E, recortar_texto(df), "id_caja")
    df["autorizada_cnbv"] = a_booleano(df["autorizada_cnbv"])
    df["inscrita_fondo_proteccion"] = a_booleano(df["inscrita_fondo_proteccion"])
    df["nivel_operacion"] = normalizar_catalogo(df["nivel_operacion"], NIVELES_OPERACION)
    df["cobertura_maxima_udis"] = a_numero(df["cobertura_maxima_udis"]).fillna(25000).astype(int)

    df = bit.rechazar(E, df, df["autorizada_cnbv"].isna(), "autorizada_cnbv", "Booleano inválido")
    df = bit.rechazar(E, df, df["inscrita_fondo_proteccion"].isna(), "inscrita_fondo_proteccion", "Booleano inválido")
    df = bit.rechazar(E, df, df["nivel_operacion"].isna(), "nivel_operacion",
                      "nivel_operacion fuera de catálogo (Básica, I, II, III, IV)")
    # Regla prudencial: toda caja autorizada de nivel I a IV debe estar inscrita al Fondo
    alerta = (df["autorizada_cnbv"] == 1) & (df["nivel_operacion"] != "Básica") & (df["inscrita_fondo_proteccion"] == 0)
    bit.anotar(E, df, alerta, "inscrita_fondo_proteccion",
               "Caja autorizada nivel I-IV sin inscripción al Fondo de Protección", "ADVERTENCIA")
    alerta = df["autorizada_cnbv"] == 0
    bit.anotar(E, df, alerta, "autorizada_cnbv", "Caja sin autorización CNBV vigente (riesgo regulatorio)", "ADVERTENCIA")
    return df.astype({"autorizada_cnbv": int, "inscrita_fondo_proteccion": int})


def transformar_producto(df, bit):
    E = "Producto_Ahorro"
    df = eliminar_duplicados(bit, E, recortar_texto(df), "id_producto")
    df["tipo_ahorro"] = normalizar_catalogo(df["tipo_ahorro"], TIPOS_AHORRO)
    df["disponibilidad_inmediata"] = a_booleano(df["disponibilidad_inmediata"])
    df["plazo_minimo_dias"] = a_numero(df["plazo_minimo_dias"])
    df["tasa_interes_anual"] = a_numero(df["tasa_interes_anual"])

    df = bit.rechazar(E, df, df["tipo_ahorro"].isna(), "tipo_ahorro", "tipo_ahorro fuera de catálogo")
    df = bit.rechazar(E, df, df["disponibilidad_inmediata"].isna(), "disponibilidad_inmediata", "Booleano inválido")
    df = bit.rechazar(E, df, ~(df["plazo_minimo_dias"] >= 0), "plazo_minimo_dias", "plazo_minimo_dias debe ser >= 0")
    df = bit.rechazar(E, df, ~(df["tasa_interes_anual"] >= 0), "tasa_interes_anual", "tasa_interes_anual debe ser >= 0")
    vista_sin_disp = (df["tipo_ahorro"] == "Ahorro regular o a la vista") & (df["disponibilidad_inmediata"] == 0)
    df = bit.rechazar(E, df, vista_sin_disp, "disponibilidad_inmediata",
                      "Ahorro a la vista debe tener disponibilidad_inmediata = True")
    return df.astype({"disponibilidad_inmediata": int, "plazo_minimo_dias": int})


def transformar_cliente(df, bit):
    E = "Cliente"
    df = eliminar_duplicados(bit, E, recortar_texto(df), "id_cliente")

    original = df["estatus_socio"].copy()
    df["estatus_socio"] = normalizar_catalogo(df["estatus_socio"], ESTATUS_SOCIO)
    marcar_correcciones(bit, E, df.assign(estatus_socio=original), original, df["estatus_socio"], "estatus_socio")

    original = df["certificado_aportacion"].copy()
    df["certificado_aportacion"] = a_numero(df["certificado_aportacion"])
    cambio = df["certificado_aportacion"].notna() & original.str.contains(r"[\$,]")
    bit.anotar(E, df.assign(certificado_aportacion=original), cambio, "certificado_aportacion",
               "Formato moneda '$1,000.00' convertido a número", "CORREGIDO")

    df["rfc"] = df["rfc"].str.upper()
    df["curp"] = df["curp"].str.upper()
    df["cp"] = df["cp"].str.zfill(5)
    df["fecha_alta"] = a_fecha(df["fecha_alta"]).dt.strftime("%Y-%m-%d")

    df = bit.rechazar(E, df, ~(df["certificado_aportacion"] > 0), "certificado_aportacion",
                      "certificado_aportacion debe ser > 0.00")
    df = bit.rechazar(E, df, df["estatus_socio"].isna(), "estatus_socio",
                      "estatus_socio fuera de catálogo (Activo, Inactivo, Suspendido, Baja)")
    df = bit.rechazar(E, df, df["rfc"].str.len() != 13, "rfc", "RFC debe tener 13 caracteres")
    df = bit.rechazar(E, df, df["curp"].str.len() != 18, "curp", "CURP debe tener 18 caracteres")
    df = bit.rechazar(E, df, ~df["cp"].str.fullmatch(r"\d{5}"), "cp", "Código postal debe tener 5 dígitos")
    return df


def transformar_cuenta(df, bit, clientes, cajas, productos, fecha_corte):
    E = "Cuenta_Ahorro"
    df = eliminar_duplicados(bit, E, recortar_texto(df), "id_cuenta")

    # Integridad referencial
    df = bit.rechazar(E, df, ~df["id_cliente"].isin(clientes["id_cliente"]), "id_cliente",
                      "FK huérfana: cliente inexistente o rechazado")
    df = bit.rechazar(E, df, ~df["id_caja"].isin(cajas["id_caja"]), "id_caja", "FK huérfana: caja inexistente")
    df = bit.rechazar(E, df, ~df["id_producto"].isin(productos["id_producto"]), "id_producto",
                      "FK huérfana: producto inexistente")

    # Tipos de dato
    for campo in ("saldo_actual", "intereses_devengados"):
        original = df[campo].copy()
        df[campo] = a_numero(df[campo])
        cambio = df[campo].notna() & original.str.contains(r"[\$,]")
        bit.anotar(E, df.assign(**{campo: original}), cambio, campo, "Formato moneda convertido a número", "CORREGIDO")
    original = df["fecha_apertura"].copy()
    df["fecha_apertura"] = a_fecha(df["fecha_apertura"])
    cambio = df["fecha_apertura"].notna() & original.str.contains("/")
    bit.anotar(E, df.assign(fecha_apertura=original), cambio, "fecha_apertura",
               "Fecha DD/MM/AAAA convertida a ISO AAAA-MM-DD", "CORREGIDO")
    df["fecha_vencimiento"] = a_fecha(df["fecha_vencimiento"])

    # Reglas de negocio
    df = bit.rechazar(E, df, ~(df["saldo_actual"] >= 0), "saldo_actual", "saldo_actual debe ser >= 0.00")
    df = bit.rechazar(E, df, ~(df["intereses_devengados"] >= 0), "intereses_devengados",
                      "intereses_devengados debe ser >= 0.00")
    df = bit.rechazar(E, df, df["fecha_apertura"].isna(), "fecha_apertura", "Fecha de apertura inválida")
    df = bit.rechazar(E, df, df["fecha_apertura"] > pd.Timestamp(fecha_corte), "fecha_apertura",
                      "fecha_apertura posterior a la fecha de corte")

    disp = df["id_producto"].map(productos.set_index("id_producto")["disponibilidad_inmediata"])
    df = bit.rechazar(E, df, (disp == 0) & df["fecha_vencimiento"].isna(), "fecha_vencimiento",
                      "fecha_vencimiento obligatoria cuando disponibilidad_inmediata = False")
    df = bit.rechazar(E, df, df["fecha_vencimiento"].notna() & (df["fecha_vencimiento"] <= df["fecha_apertura"]),
                      "fecha_vencimiento", "fecha_vencimiento debe ser > fecha_apertura")
    disp = df["id_producto"].map(productos.set_index("id_producto")["disponibilidad_inmediata"])
    sobra = (disp == 1) & df["fecha_vencimiento"].notna()
    bit.anotar(E, df, sobra, "fecha_vencimiento", "Ahorro a la vista debe tener fecha_vencimiento NULL", "CORREGIDO")
    df.loc[sobra, "fecha_vencimiento"] = pd.NaT

    df["fecha_apertura"] = df["fecha_apertura"].dt.strftime("%Y-%m-%d")
    df["fecha_vencimiento"] = df["fecha_vencimiento"].dt.strftime("%Y-%m-%d")
    return df


def transformar_credito(df, bit, clientes, fecha_corte):
    E = "Credito_Prestamo"
    df = eliminar_duplicados(bit, E, recortar_texto(df), "id_credito")
    df = bit.rechazar(E, df, ~df["id_cliente"].isin(clientes["id_cliente"]), "id_cliente",
                      "FK huérfana: cliente inexistente o rechazado")

    original = df["destino_credito"].copy()
    df["destino_credito"] = normalizar_catalogo(df["destino_credito"], DESTINOS_CREDITO)
    marcar_correcciones(bit, E, df.assign(destino_credito=original), original, df["destino_credito"], "destino_credito")

    for campo in ("monto_prestamo", "tasa_interes_anual", "plazo_meses", "saldo_insoluto"):
        df[campo] = a_numero(df[campo])
    df["fecha_otorgamiento"] = a_fecha(df["fecha_otorgamiento"])

    df = bit.rechazar(E, df, df["destino_credito"].isna(), "destino_credito",
                      "destino_credito fuera de catálogo (Personal / Consumo, Vivienda, Produccion, Comercializacion)")
    df = bit.rechazar(E, df, ~(df["monto_prestamo"] > 0), "monto_prestamo", "monto_prestamo debe ser > 0.00")
    df = bit.rechazar(E, df, ~(df["tasa_interes_anual"] > 0), "tasa_interes_anual", "tasa_interes_anual debe ser > 0.00")
    df = bit.rechazar(E, df, ~(df["plazo_meses"] >= 1), "plazo_meses", "plazo_meses debe ser >= 1")
    df = bit.rechazar(E, df, ~((df["saldo_insoluto"] >= 0) & (df["saldo_insoluto"] <= df["monto_prestamo"])),
                      "saldo_insoluto", "Debe cumplirse 0 <= saldo_insoluto <= monto_prestamo")
    df = bit.rechazar(E, df, df["fecha_otorgamiento"].isna() | (df["fecha_otorgamiento"] > pd.Timestamp(fecha_corte)),
                      "fecha_otorgamiento", "fecha_otorgamiento inválida o posterior al corte")

    # Advertencia: un socio en Baja no debería conservar adeudos
    estatus = df["id_cliente"].map(clientes.set_index("id_cliente")["estatus_socio"])
    bit.anotar(E, df, (estatus == "Baja") & (df["saldo_insoluto"] > 0), "saldo_insoluto",
               "Socio en Baja con saldo insoluto pendiente", "ADVERTENCIA")

    df["plazo_meses"] = df["plazo_meses"].astype(int)
    df["fecha_otorgamiento"] = df["fecha_otorgamiento"].dt.strftime("%Y-%m-%d")
    return df


def transformar_proteccion(df, bit, clientes, cajas, params):
    """Valida los trámites y calcula los campos del seguro de depósito:
    tope de 25,000 UDIS en pesos, monto cubierto, pago preventivo (50 %),
    remanente y días transcurridos dentro del plazo legal de 180 días."""
    E = "Esquema_Proteccion_Pago"
    udi = float(params["valor_udi"])
    plazo = int(params["plazo_legal_dias"])
    corte = pd.Timestamp(params["fecha_corte"])

    df = eliminar_duplicados(bit, E, recortar_texto(df), "id_tramite_pago")
    df = bit.rechazar(E, df, ~df["id_cliente"].isin(clientes["id_cliente"]), "id_cliente",
                      "FK huérfana: cliente inexistente o rechazado")
    df = bit.rechazar(E, df, ~df["id_caja"].isin(cajas["id_caja"]), "id_caja", "FK huérfana: caja inexistente")

    original = df["estatus_tramite"].copy()
    df["estatus_tramite"] = normalizar_catalogo(df["estatus_tramite"], ESTATUS_TRAMITE)
    marcar_correcciones(bit, E, df.assign(estatus_tramite=original), original, df["estatus_tramite"], "estatus_tramite")
    df = bit.rechazar(E, df, df["estatus_tramite"].isna(), "estatus_tramite",
                      "estatus_tramite fuera de catálogo (4 etapas oficiales)")

    df["monto_reclamado_pesos"] = a_numero(df["monto_reclamado_pesos"])
    df = bit.rechazar(E, df, ~(df["monto_reclamado_pesos"] > 0), "monto_reclamado_pesos",
                      "monto_reclamado_pesos debe ser > 0.00")

    # Valores fijos / por defecto del esquema
    lim = a_numero(df["limite_cobertura_udis"])
    bit.anotar(E, df, lim != 25000, "limite_cobertura_udis", "Valor fijo 25,000 UDIS aplicado", "CORREGIDO")
    df["limite_cobertura_udis"] = 25000
    df["porcentaje_pago_preventivo"] = a_numero(df["porcentaje_pago_preventivo"]).fillna(params["porcentaje_pago_preventivo"])
    df = bit.rechazar(E, df, ~df["porcentaje_pago_preventivo"].between(0.01, 50), "porcentaje_pago_preventivo",
                      "El pago preventivo debe ser de hasta 50 %")

    for campo in ("fecha_intervencion", "fecha_solicitud", "fecha_pago_preventivo", "fecha_liquidacion"):
        df[campo] = a_fecha(df[campo])
    df = bit.rechazar(E, df, df["fecha_intervencion"].isna(), "fecha_intervencion", "Fecha de intervención obligatoria")
    df = bit.rechazar(E, df, df["fecha_solicitud"].isna() | (df["fecha_solicitud"] < df["fecha_intervencion"]),
                      "fecha_solicitud", "fecha_solicitud debe existir y ser >= fecha_intervencion")
    con_pago = df["estatus_tramite"].isin(["Pago Preventivo Efectuado", "Liquidacion Total Finiquitada"])
    df = bit.rechazar(E, df, con_pago & df["fecha_pago_preventivo"].isna(), "fecha_pago_preventivo",
                      "Estatus con pago preventivo sin fecha de pago")
    liquidado = df["estatus_tramite"] == "Liquidacion Total Finiquitada"
    df = bit.rechazar(E, df, liquidado & df["fecha_liquidacion"].isna(), "fecha_liquidacion",
                      "Liquidación finiquitada sin fecha de liquidación")

    # ---------------- Cálculos del seguro de depósito ----------------
    con_pago = df["estatus_tramite"].isin(["Pago Preventivo Efectuado", "Liquidacion Total Finiquitada"])
    liquidado = df["estatus_tramite"] == "Liquidacion Total Finiquitada"

    df["valor_udi"] = udi
    df["tope_cobertura_mxn"] = (df["limite_cobertura_udis"] * udi).round(2)
    df["monto_cubierto_mxn"] = np.minimum(df["monto_reclamado_pesos"], df["tope_cobertura_mxn"]).round(2)
    df["monto_cubierto_udis"] = (df["monto_cubierto_mxn"] / udi).round(2)
    df["monto_excedente_mxn"] = (df["monto_reclamado_pesos"] - df["tope_cobertura_mxn"]).clip(lower=0).round(2)
    df["pago_preventivo_mxn"] = (df["monto_cubierto_mxn"] * df["porcentaje_pago_preventivo"] / 100).round(2)
    df["remanente_por_pagar_mxn"] = np.select(
        [liquidado, con_pago],
        [0.0, df["monto_cubierto_mxn"] - df["pago_preventivo_mxn"]],
        default=df["monto_cubierto_mxn"]).round(2)

    df["fecha_limite_legal"] = df["fecha_intervencion"] + pd.Timedelta(days=plazo)
    fin = df["fecha_liquidacion"].where(liquidado, corte)          # cerrado: fecha real; abierto: corte
    df["dias_transcurridos"] = (fin - df["fecha_intervencion"]).dt.days.astype(int)
    df["dias_restantes_plazo"] = plazo - df["dias_transcurridos"]
    df["cumple_plazo_legal"] = np.select(
        [liquidado & (df["dias_transcurridos"] <= plazo),
         liquidado | (df["dias_transcurridos"] > plazo)],
        [1, 0], default=np.nan)                                     # NaN = en curso, aún dentro del plazo
    df["semaforo_plazo"] = np.select(
        [liquidado & (df["dias_transcurridos"] <= plazo),
         liquidado,
         df["dias_transcurridos"] > plazo,
         df["dias_transcurridos"] > SEMAFORO_PLAZO["amarillo_hasta"],
         df["dias_transcurridos"] > SEMAFORO_PLAZO["verde_hasta"]],
        ["Cerrado en plazo", "Cerrado fuera de plazo", "Vencido", "Rojo", "Amarillo"], default="Verde")

    for campo in ("fecha_intervencion", "fecha_solicitud", "fecha_pago_preventivo",
                  "fecha_liquidacion", "fecha_limite_legal"):
        df[campo] = df[campo].dt.strftime("%Y-%m-%d")
    return df


# ===========================================================================
# Orquestador de la fase de transformación
# ===========================================================================
def transformar(datos: dict, params: dict):
    bit = Bitacora()
    corte = date.fromisoformat(params["fecha_corte"])
    limpio = {}
    limpio["Caja_Ahorro"] = transformar_caja(datos["Caja_Ahorro"], bit)
    limpio["Producto_Ahorro"] = transformar_producto(datos["Producto_Ahorro"], bit)
    limpio["Cliente"] = transformar_cliente(datos["Cliente"], bit)
    limpio["Cuenta_Ahorro"] = transformar_cuenta(datos["Cuenta_Ahorro"], bit, limpio["Cliente"],
                                                 limpio["Caja_Ahorro"], limpio["Producto_Ahorro"], corte)
    limpio["Credito_Prestamo"] = transformar_credito(datos["Credito_Prestamo"], bit, limpio["Cliente"], corte)
    limpio["Esquema_Proteccion_Pago"] = transformar_proteccion(datos["Esquema_Proteccion_Pago"], bit,
                                                               limpio["Cliente"], limpio["Caja_Ahorro"], params)
    bitacora = bit.a_dataframe()
    for entidad, df in limpio.items():
        rech = ((bitacora["entidad"] == entidad) & (bitacora["accion"] == "RECHAZADO")).sum()
        print(f"  [T] {entidad:<25} {len(df):>6} válidas · {rech:>3} rechazadas")
    return limpio, bitacora
