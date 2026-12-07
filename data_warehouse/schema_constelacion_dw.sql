-- =============================================================================
-- PROYECTO: Plataforma Centralizada para el Control Biométrico de Acceso,
--           Monitoreo de Video en Vivo, Colorimetría y Gestión Analítica (E9)
-- MODELO ANALÍTICO MULTIDIMENSIONAL: Esquema de Constelación de Hechos (Fact Constellation)
-- MOTOR: PostgreSQL 18.x
-- ESQUEMA: dw
-- ARCHIVO: data_warehouse/schema_constelacion_dw.sql
-- =============================================================================

CREATE SCHEMA IF NOT EXISTS dw;

-- =============================================================================
-- 1. DIMENSIONES CONFORMADAS (COMPARTIDAS ENTRE DATA MARTS)
-- =============================================================================

-- Dimensión Tiempo (Granularidad horaria para turnos de laboratorio)
CREATE TABLE IF NOT EXISTS dw.dim_tiempo (
    id_tiempo INT PRIMARY KEY, -- Formato YYYYMMDDHH (ej: 2026092521)
    fecha DATE NOT NULL,
    anio INT NOT NULL,
    semestre_academico VARCHAR(20) NOT NULL, -- '2026-I', '2026-II'
    trimestre INT NOT NULL,
    mes INT NOT NULL,
    nombre_mes VARCHAR(20) NOT NULL,
    dia INT NOT NULL,
    dia_semana VARCHAR(20) NOT NULL,
    es_fin_de_semana BOOLEAN NOT NULL,
    hora INT NOT NULL,
    turno VARCHAR(20) NOT NULL -- 'Matutino' (07:00-12:59), 'Vespertino' (13:00-18:59), 'Nocturno'
);

-- Dimensión Usuario (Desnormalizada para análisis de personal y alumnado)
CREATE TABLE IF NOT EXISTS dw.dim_usuario (
    id_dim_usuario INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_usuario_oltp INT NOT NULL UNIQUE, -- 0 para Desconocido / No Registrado / Sistema
    matricula VARCHAR(50) NOT NULL,
    nombre_completo VARCHAR(150) NOT NULL,
    correo VARCHAR(150),
    rol VARCHAR(50) NOT NULL, -- 'Administrador', 'Docente', 'Alumno Agronomía', 'Laboratorista', 'Desconocido'
    semestre_cursado INT,
    estado_acreditacion VARCHAR(50) NOT NULL, -- 'Acreditado', 'Pendiente', 'Suspendido'
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Dimensión Zona (Delimitación espacial y colorimetría ArUco)
CREATE TABLE IF NOT EXISTS dw.dim_zona (
    id_dim_zona INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_zona_oltp INT NOT NULL UNIQUE, -- 0 para Zona General / No Asignada
    nombre_zona VARCHAR(100) NOT NULL,
    codigo_color VARCHAR(50) NOT NULL, -- 'Verde_Teoria', 'Amarilla_Suelos', 'Roja_Microbiologia'
    id_aruco_ancla INT NOT NULL,
    nivel_riesgo VARCHAR(20) NOT NULL, -- 'Bajo', 'Medio', 'Critico'
    aforo_maximo INT NOT NULL,
    requiere_acreditacion BOOLEAN NOT NULL DEFAULT FALSE
);

-- =============================================================================
-- 2. DIMENSIONES ESPECÍFICAS
-- =============================================================================

-- Dimensión Cámara / Dispositivo (Específica para Data Mart 1: Seguridad y Visión)
CREATE TABLE IF NOT EXISTS dw.dim_camara (
    id_dim_camara INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_camara_oltp INT NOT NULL UNIQUE, -- 0 para Dispositivo No Especificado
    nombre_camara VARCHAR(100) NOT NULL,
    ip_camara VARCHAR(50) NOT NULL,
    ubicacion_zona VARCHAR(50) NOT NULL,
    funcion VARCHAR(30) NOT NULL, -- 'ACCESO_PUERTA', 'SUPERVISION_LABORATORIO'
    tipo_stream VARCHAR(20) NOT NULL DEFAULT 'stream2',
    activa BOOLEAN NOT NULL DEFAULT TRUE
);

-- Dimensión Insumo / Reactivo (Específica para Data Mart 2: Inventario Agronómico)
CREATE TABLE IF NOT EXISTS dw.dim_insumo (
    id_dim_insumo INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_insumo_oltp INT NOT NULL UNIQUE, -- 0 para Insumo No Especificado
    codigo_sku VARCHAR(50) NOT NULL,
    nombre_insumo VARCHAR(150) NOT NULL,
    tipo VARCHAR(50) NOT NULL, -- 'REACTIVO', 'INSTRUMENTO_DIGITAL', 'VIDRIERIA'
    unidad_medida VARCHAR(20) NOT NULL,
    costo_unitario NUMERIC(10, 2) NOT NULL DEFAULT 0.00,
    id_aruco_asociado INT,
    numero_lote VARCHAR(50),
    temperatura_almacen VARCHAR(50) DEFAULT 'Ambiente',
    estado_caducidad VARCHAR(20) DEFAULT 'VIGENTE', -- 'VIGENTE', 'POR_VENCER', 'CADUCADO'
    protocolo_iso17025 TEXT NULL -- Recomendación normativa ISO/IEC 17025 y bioseguridad
);

-- =============================================================================
-- 3. TABLAS DE HECHOS (FACT TABLES)
-- =============================================================================

-- TABLA DE HECHOS 1: BIOSEGURIDAD, ACCESOS Y ALERTAS (Data Mart 1)
CREATE TABLE IF NOT EXISTS dw.fact_accesos_seguridad (
    id_hecho_acceso BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_tiempo INT NOT NULL REFERENCES dw.dim_tiempo(id_tiempo),
    id_dim_usuario INT NOT NULL REFERENCES dw.dim_usuario(id_dim_usuario),
    id_dim_zona INT NOT NULL REFERENCES dw.dim_zona(id_dim_zona),
    id_dim_camara INT NOT NULL REFERENCES dw.dim_camara(id_dim_camara),
    
    -- Tipo de registro de auditoría
    origen_evento VARCHAR(30) NOT NULL, -- 'BITACORA_ACCESO', 'ALERTA_SEGURIDAD'
    id_evento_origen BIGINT NOT NULL,
    
    -- Métricas Numéricas / Medidas Cuantitativas Aditivas
    duracion_minutos NUMERIC(8, 2) NOT NULL DEFAULT 0.00,
    nivel_confianza_ia_pct NUMERIC(5, 2) NOT NULL DEFAULT 0.00,
    es_acceso_permitido INT NOT NULL DEFAULT 0,
    es_acceso_denegado INT NOT NULL DEFAULT 0,
    es_alerta_intrusion INT NOT NULL DEFAULT 0,
    es_sabotaje_aruco INT NOT NULL DEFAULT 0,
    es_aforo_excedido INT NOT NULL DEFAULT 0,
    alerta_resuelta INT NOT NULL DEFAULT 0,
    
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_fact_accesos_origen UNIQUE (origen_evento, id_evento_origen)
);

-- TABLA DE HECHOS 2: GESTIÓN DE INSUMOS, REACTIVOS Y MERMAS (Data Mart 2)
CREATE TABLE IF NOT EXISTS dw.fact_inventario_insumos (
    id_hecho_inventario BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_tiempo INT NOT NULL REFERENCES dw.dim_tiempo(id_tiempo),
    id_dim_usuario INT NOT NULL REFERENCES dw.dim_usuario(id_dim_usuario),
    id_dim_zona INT NOT NULL REFERENCES dw.dim_zona(id_dim_zona),
    id_dim_insumo INT NOT NULL REFERENCES dw.dim_insumo(id_dim_insumo),
    
    id_movimiento_origen INT NOT NULL UNIQUE,
    tipo_movimiento VARCHAR(30) NOT NULL, -- 'ENTRADA', 'SALIDA', 'USO_PRACTICA', 'MERMA'
    
    -- Métricas Numéricas / Medidas Cuantitativas Aditivas
    cantidad_movimiento NUMERIC(10, 2) NOT NULL DEFAULT 0.00,
    costo_total_movimiento NUMERIC(10, 2) NOT NULL DEFAULT 0.00,
    es_entrada_stock INT NOT NULL DEFAULT 0,
    es_consumo_practica INT NOT NULL DEFAULT 0,
    es_merma_desperdicio INT NOT NULL DEFAULT 0,
    es_reactivo_caducado INT NOT NULL DEFAULT 0,
    
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- =============================================================================
-- 4. ÍNDICES DE RENDIMIENTO ANALÍTICO (ROLAP)
-- =============================================================================
CREATE INDEX IF NOT EXISTS idx_fact_acc_tiempo ON dw.fact_accesos_seguridad(id_tiempo);
CREATE INDEX IF NOT EXISTS idx_fact_acc_usuario ON dw.fact_accesos_seguridad(id_dim_usuario);
CREATE INDEX IF NOT EXISTS idx_fact_acc_zona ON dw.fact_accesos_seguridad(id_dim_zona);
CREATE INDEX IF NOT EXISTS idx_fact_acc_camara ON dw.fact_accesos_seguridad(id_dim_camara);

CREATE INDEX IF NOT EXISTS idx_fact_inv_tiempo ON dw.fact_inventario_insumos(id_tiempo);
CREATE INDEX IF NOT EXISTS idx_fact_inv_usuario ON dw.fact_inventario_insumos(id_dim_usuario);
CREATE INDEX IF NOT EXISTS idx_fact_inv_zona ON dw.fact_inventario_insumos(id_dim_zona);
CREATE INDEX IF NOT EXISTS idx_fact_inv_insumo ON dw.fact_inventario_insumos(id_dim_insumo);

-- =============================================================================
-- 5. REGISTROS COMODÍN POR DEFECTO (Para Integridad Referencial sin Nulos)
-- =============================================================================

INSERT INTO dw.dim_tiempo (id_tiempo, fecha, anio, semestre_academico, trimestre, mes, nombre_mes, dia, dia_semana, es_fin_de_semana, hora, turno)
VALUES (0, '1970-01-01', 1970, 'N/A', 0, 0, 'No Definido', 0, 'No Definido', FALSE, 0, 'No Definido')
ON CONFLICT (id_tiempo) DO NOTHING;

INSERT INTO dw.dim_usuario (id_usuario_oltp, matricula, nombre_completo, correo, rol, semestre_cursado, estado_acreditacion, activo)
VALUES (0, 'DESCONOCIDO', 'Persona No Identificada / Desconocido', 'sin_correo@lab.local', 'Desconocido', NULL, 'Sin Acreditación', TRUE)
ON CONFLICT (id_usuario_oltp) DO NOTHING;

INSERT INTO dw.dim_zona (id_zona_oltp, nombre_zona, codigo_color, id_aruco_ancla, nivel_riesgo, aforo_maximo, requiere_acreditacion)
VALUES (0, 'Zona General / No Asignada', 'General', 0, 'Bajo', 50, FALSE)
ON CONFLICT (id_zona_oltp) DO NOTHING;

INSERT INTO dw.dim_camara (id_camara_oltp, nombre_camara, ip_camara, ubicacion_zona, funcion, tipo_stream, activa)
VALUES (0, 'Cámara Virtual / No Asignada', '127.0.0.1', 'Verde_Teoria', 'SISTEMA', 'local', TRUE)
ON CONFLICT (id_camara_oltp) DO NOTHING;

INSERT INTO dw.dim_insumo (id_insumo_oltp, codigo_sku, nombre_insumo, tipo, unidad_medida, costo_unitario, id_aruco_asociado, numero_lote, temperatura_almacen, estado_caducidad)
VALUES (0, 'SIN-SKU', 'Insumo No Especificado / General', 'GENERAL', 'unidad', 0.00, NULL, 'S/L', 'Ambiente', 'VIGENTE')
ON CONFLICT (id_insumo_oltp) DO NOTHING;
