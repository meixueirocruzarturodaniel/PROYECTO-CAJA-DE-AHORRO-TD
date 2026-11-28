-- ============================================================================
-- Almacen_Cajas_Ahorro_Prestamo v2.0  ·  DBMS: SQLite 3
-- Esquema físico del Dashboard SOCAP (Equipo The Boys)
--
-- Las reglas de negocio del documento del Analista se validan dos veces:
--   1) en Python durante la fase de Transformación del ETL (etl/transformar.py)
--   2) aquí, como restricciones CHECK / FOREIGN KEY (defensa en profundidad)
-- ============================================================================
PRAGMA foreign_keys = ON;

DROP VIEW  IF EXISTS vw_saldo_ahorrador;
DROP VIEW  IF EXISTS vw_cuenta_detalle;
DROP TABLE IF EXISTS bitacora_etl;
DROP TABLE IF EXISTS parametros;
DROP TABLE IF EXISTS Esquema_Proteccion_Pago;
DROP TABLE IF EXISTS Credito_Prestamo;
DROP TABLE IF EXISTS Cuenta_Ahorro;
DROP TABLE IF EXISTS Cliente;
DROP TABLE IF EXISTS Producto_Ahorro;
DROP TABLE IF EXISTS Caja_Ahorro;

-- ---------------------------------------------------------------------------
-- 1. Caja_Ahorro: marco institucional y regulatorio
-- ---------------------------------------------------------------------------
CREATE TABLE Caja_Ahorro (
    id_caja                   TEXT    PRIMARY KEY,
    razon_social              TEXT    NOT NULL,
    nombre_comercial          TEXT    NOT NULL,
    autorizada_cnbv           INTEGER NOT NULL CHECK (autorizada_cnbv IN (0, 1)),
    nivel_operacion           TEXT    NOT NULL CHECK (nivel_operacion IN ('Básica','I','II','III','IV')),
    inscrita_fondo_proteccion INTEGER NOT NULL CHECK (inscrita_fondo_proteccion IN (0, 1)),
    cobertura_maxima_udis     INTEGER NOT NULL DEFAULT 25000
);

-- ---------------------------------------------------------------------------
-- 2. Producto_Ahorro: catálogo de modalidades de captación
-- ---------------------------------------------------------------------------
CREATE TABLE Producto_Ahorro (
    id_producto              TEXT    PRIMARY KEY,
    nombre_producto          TEXT    NOT NULL,
    tipo_ahorro              TEXT    NOT NULL CHECK (tipo_ahorro IN (
                                 'Ahorro regular o a la vista','Ahorro a plazo fijo',
                                 'Ahorro infantil o juvenil','Ahorro navideño o escolar')),
    disponibilidad_inmediata INTEGER NOT NULL CHECK (disponibilidad_inmediata IN (0, 1)),
    plazo_minimo_dias        INTEGER NOT NULL CHECK (plazo_minimo_dias >= 0),
    tasa_interes_anual       REAL    NOT NULL CHECK (tasa_interes_anual >= 0),
    -- El ahorro a la vista siempre es de disponibilidad inmediata
    CHECK (tipo_ahorro <> 'Ahorro regular o a la vista' OR disponibilidad_inmediata = 1)
);

-- ---------------------------------------------------------------------------
-- 3. Cliente: registro maestro de socios
-- ---------------------------------------------------------------------------
CREATE TABLE Cliente (
    id_cliente             TEXT    PRIMARY KEY,
    nombres                TEXT    NOT NULL,
    ap_pat                 TEXT    NOT NULL,
    ap_mat                 TEXT,
    rfc                    TEXT    NOT NULL CHECK (length(rfc) = 13),
    curp                   TEXT    NOT NULL CHECK (length(curp) = 18),
    calle                  TEXT,
    municipio              TEXT,
    cp                     TEXT    NOT NULL CHECK (length(cp) = 5),
    estado                 TEXT    NOT NULL,
    fecha_alta             TEXT,
    certificado_aportacion REAL    NOT NULL CHECK (certificado_aportacion > 0),
    estatus_socio          TEXT    NOT NULL CHECK (estatus_socio IN ('Activo','Inactivo','Suspendido','Baja'))
);

-- ---------------------------------------------------------------------------
-- 4. Cuenta_Ahorro: captación transaccional
-- ---------------------------------------------------------------------------
CREATE TABLE Cuenta_Ahorro (
    id_cuenta            TEXT PRIMARY KEY,
    id_cliente           TEXT NOT NULL REFERENCES Cliente(id_cliente),
    id_caja              TEXT NOT NULL REFERENCES Caja_Ahorro(id_caja),
    id_producto          TEXT NOT NULL REFERENCES Producto_Ahorro(id_producto),
    fecha_apertura       TEXT NOT NULL,
    fecha_vencimiento    TEXT,
    saldo_actual         REAL NOT NULL CHECK (saldo_actual >= 0),
    intereses_devengados REAL NOT NULL CHECK (intereses_devengados >= 0),
    CHECK (fecha_vencimiento IS NULL OR fecha_vencimiento > fecha_apertura)
);

-- ---------------------------------------------------------------------------
-- 5. Credito_Prestamo: cartera de financiamientos
-- ---------------------------------------------------------------------------
CREATE TABLE Credito_Prestamo (
    id_credito         TEXT PRIMARY KEY,
    id_cliente         TEXT NOT NULL REFERENCES Cliente(id_cliente),
    destino_credito    TEXT NOT NULL CHECK (destino_credito IN
                           ('Personal / Consumo','Vivienda','Produccion','Comercializacion')),
    fecha_otorgamiento TEXT NOT NULL,
    monto_prestamo     REAL NOT NULL CHECK (monto_prestamo > 0),
    tasa_interes_anual REAL NOT NULL CHECK (tasa_interes_anual > 0),
    plazo_meses        INTEGER NOT NULL CHECK (plazo_meses >= 1),
    saldo_insoluto     REAL NOT NULL CHECK (saldo_insoluto >= 0 AND saldo_insoluto <= monto_prestamo)
);

-- ---------------------------------------------------------------------------
-- 6. Esquema_Proteccion_Pago: seguro de depósito y liquidación
--    (incluye columnas calculadas por el ETL: tope en pesos, pago preventivo,
--     días transcurridos dentro del plazo legal de 180 días naturales)
-- ---------------------------------------------------------------------------
CREATE TABLE Esquema_Proteccion_Pago (
    id_tramite_pago            TEXT PRIMARY KEY,
    id_caja                    TEXT NOT NULL REFERENCES Caja_Ahorro(id_caja),
    id_cliente                 TEXT NOT NULL REFERENCES Cliente(id_cliente),
    fecha_intervencion         TEXT NOT NULL,
    fecha_solicitud            TEXT NOT NULL,
    fecha_pago_preventivo      TEXT,
    fecha_liquidacion          TEXT,
    monto_reclamado_pesos      REAL NOT NULL CHECK (monto_reclamado_pesos > 0),
    limite_cobertura_udis      INTEGER NOT NULL DEFAULT 25000 CHECK (limite_cobertura_udis = 25000),
    porcentaje_pago_preventivo REAL NOT NULL DEFAULT 50.00
                               CHECK (porcentaje_pago_preventivo > 0 AND porcentaje_pago_preventivo <= 50),
    estatus_tramite            TEXT NOT NULL CHECK (estatus_tramite IN ('Solicitud Presentada',
                                   'En Evaluacion de Comite','Pago Preventivo Efectuado',
                                   'Liquidacion Total Finiquitada')),
    -- Campos derivados (ETL)
    valor_udi                  REAL NOT NULL,
    tope_cobertura_mxn         REAL NOT NULL,
    monto_cubierto_mxn         REAL NOT NULL,
    monto_cubierto_udis        REAL NOT NULL,
    monto_excedente_mxn        REAL NOT NULL,
    pago_preventivo_mxn        REAL NOT NULL,
    remanente_por_pagar_mxn    REAL NOT NULL,
    fecha_limite_legal         TEXT NOT NULL,
    dias_transcurridos         INTEGER NOT NULL,
    dias_restantes_plazo       INTEGER NOT NULL,
    cumple_plazo_legal         INTEGER CHECK (cumple_plazo_legal IN (0, 1)),
    semaforo_plazo             TEXT NOT NULL
);

-- ---------------------------------------------------------------------------
-- Parámetros de la corrida (valor de la UDI, fecha de corte, etc.)
-- ---------------------------------------------------------------------------
CREATE TABLE parametros (
    clave TEXT PRIMARY KEY,
    valor TEXT NOT NULL
);

-- Bitácora de calidad de datos (rechazos, correcciones y advertencias del ETL)
CREATE TABLE bitacora_etl (
    entidad        TEXT,
    id_registro    TEXT,
    campo          TEXT,
    valor_original TEXT,
    regla          TEXT,
    accion         TEXT CHECK (accion IN ('RECHAZADO','CORREGIDO','ADVERTENCIA'))
);

-- ---------------------------------------------------------------------------
-- Índices para las consultas del dashboard
-- ---------------------------------------------------------------------------
CREATE INDEX ix_cuenta_cliente   ON Cuenta_Ahorro(id_cliente);
CREATE INDEX ix_cuenta_caja      ON Cuenta_Ahorro(id_caja);
CREATE INDEX ix_cuenta_venc      ON Cuenta_Ahorro(fecha_vencimiento);
CREATE INDEX ix_credito_cliente  ON Credito_Prestamo(id_cliente);
CREATE INDEX ix_credito_destino  ON Credito_Prestamo(destino_credito);
CREATE INDEX ix_tramite_estatus  ON Esquema_Proteccion_Pago(estatus_tramite);

-- ---------------------------------------------------------------------------
-- Vistas de apoyo
-- ---------------------------------------------------------------------------
CREATE VIEW vw_cuenta_detalle AS
SELECT ca.*, p.tipo_ahorro, p.disponibilidad_inmediata, p.tasa_interes_anual AS tasa_ahorro,
       c.estatus_socio, c.estado
FROM Cuenta_Ahorro ca
JOIN Producto_Ahorro p ON p.id_producto = ca.id_producto
JOIN Cliente c         ON c.id_cliente  = ca.id_cliente;

-- Saldo protegible por ahorrador y caja (base del KPI-06)
CREATE VIEW vw_saldo_ahorrador AS
SELECT id_cliente, id_caja,
       SUM(saldo_actual + intereses_devengados) AS saldo_cliente_mxn,
       COUNT(*)                                 AS num_cuentas
FROM Cuenta_Ahorro
GROUP BY id_cliente, id_caja;
