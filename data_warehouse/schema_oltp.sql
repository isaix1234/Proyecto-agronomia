-- =============================================================================
-- PROYECTO: Plataforma Centralizada para el Control Biométrico de Acceso,
--           Monitoreo de Video en Vivo, Colorimetría y Gestión Analítica (Equipo E9)
-- BASE DE DATOS TRANSACCIONAL (OLTP): laboratorio_agronomia
-- MOTOR: PostgreSQL 18.x
-- ARCHIVO: data_warehouse/schema_oltp.sql
-- =============================================================================

-- Habilitar extensiones necesarias si no existen
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- =============================================================================
-- 1. TABLA: usuarios
-- Descripción: Almacena estudiantes, docentes, laboratoristas e investigadores
--              con sus credenciales, rol y estado de acreditación en bioseguridad.
-- =============================================================================
CREATE TABLE IF NOT EXISTS usuarios (
    id_usuario INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    matricula VARCHAR(50) NOT NULL UNIQUE,
    nombre VARCHAR(150) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    rol VARCHAR(50) NOT NULL CHECK (
        rol IN ('Alumno', 'Docente', 'Laboratorista', 'Investigador', 'Administrador')
    ),
    semestre_cursado INT NULL CHECK (semestre_cursado >= 1 AND semestre_cursado <= 12),
    estado_acreditacion VARCHAR(50) NOT NULL DEFAULT 'Pendiente' CHECK (
        estado_acreditacion IN ('Acreditado', 'Pendiente', 'Suspendido', 'Revocado')
    ),
    rostro_registrado BOOLEAN NOT NULL DEFAULT FALSE,
    embedding_facial BYTEA NULL, -- Vector descriptor facial generado por OpenCV/YuNet
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

COMMENT ON TABLE usuarios IS 'Registro maestro de usuarios, perfiles de acceso y biometría facial';
COMMENT ON COLUMN usuarios.estado_acreditacion IS 'Estado de acreditación en protocolos de bioseguridad del laboratorio';
COMMENT ON COLUMN usuarios.embedding_facial IS 'Vector binario de características biométricas para reconocimiento facial en puerta';

-- =============================================================================
-- 2. TABLA: zonas
-- Descripción: Espacios físicos delimitados en el laboratorio mediante marcadores
--              fiduciarios ArUco (DICT_4X4_50) y políticas de bioseguridad.
-- =============================================================================
CREATE TABLE IF NOT EXISTS zonas (
    id_zona INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre_zona VARCHAR(100) NOT NULL,
    codigo_color VARCHAR(50) NOT NULL CHECK (
        codigo_color IN ('Verde_Teoria', 'Amarilla_Suelos', 'Roja_Microbiologia')
    ),
    id_aruco_ancla INT NOT NULL UNIQUE CHECK (id_aruco_ancla >= 0 AND id_aruco_ancla <= 49),
    nivel_riesgo VARCHAR(20) NOT NULL CHECK (
        nivel_riesgo IN ('Bajo', 'Medio', 'Alto', 'Critico')
    ),
    aforo_maximo INT NOT NULL DEFAULT 10 CHECK (aforo_maximo > 0),
    requiere_acreditacion BOOLEAN NOT NULL DEFAULT FALSE,
    descripcion TEXT NULL,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

COMMENT ON TABLE zonas IS 'Delimitación física de áreas de laboratorio y anclaje con marcadores ArUco';
COMMENT ON COLUMN zonas.id_aruco_ancla IS 'ID del marcador ArUco que define el ancla perimetral de la zona (1-10 Verde, 11-20 Amarilla, 21-30 Roja)';

-- =============================================================================
-- 3. TABLA: insumos
-- Descripción: Catálogo e inventario de reactivos químicos, material de vidriería
--              e instrumental digital sensible con mini-marcadores ArUco (IDs 40-41).
-- =============================================================================
CREATE TABLE IF NOT EXISTS insumos (
    id_insumo INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    codigo_sku VARCHAR(50) NOT NULL UNIQUE,
    nombre VARCHAR(150) NOT NULL,
    categoria VARCHAR(50) NOT NULL CHECK (
        categoria IN ('Reactivo_Quimico', 'Instrumental_Digital', 'Vidrieria', 'Material_Biologico')
    ),
    unidad_medida VARCHAR(20) NOT NULL CHECK (
        unidad_medida IN ('ml', 'L', 'g', 'kg', 'mg', 'unidades', 'piezas', 'frascos')
    ),
    stock_actual NUMERIC(10, 2) NOT NULL DEFAULT 0.00 CHECK (stock_actual >= 0),
    stock_minimo NUMERIC(10, 2) NOT NULL DEFAULT 0.00 CHECK (stock_minimo >= 0),
    costo_unitario NUMERIC(10, 2) NOT NULL DEFAULT 0.00 CHECK (costo_unitario >= 0),
    id_aruco_adherido INT NULL UNIQUE CHECK (id_aruco_adherido >= 0 AND id_aruco_adherido <= 49),
    id_zona_almacen INT NULL REFERENCES zonas(id_zona) ON DELETE SET NULL,
    estado VARCHAR(30) NOT NULL DEFAULT 'Disponible' CHECK (
        estado IN ('Disponible', 'En_Uso', 'Agotado', 'Merma', 'En_Mantenimiento')
    ),
    descripcion TEXT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

COMMENT ON TABLE insumos IS 'Control de inventario, instrumental de precisión y reactivos agrícolas';
COMMENT ON COLUMN insumos.id_aruco_adherido IS 'Identificador fiduciario ArUco adherido al instrumental (ej. 40 para pH-metro, 41 para balanza)';

-- =============================================================================
-- 4. TABLA: bitacora_accesos
-- Descripción: Registro continuo de eventos de entrada y salida procesados por
--              el motor de visión (Cámara Tapo C200 en puerta) o credencial digital.
-- =============================================================================
CREATE TABLE IF NOT EXISTS bitacora_accesos (
    id_acceso BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_usuario INT NOT NULL REFERENCES usuarios(id_usuario) ON DELETE CASCADE,
    id_zona INT NOT NULL REFERENCES zonas(id_zona) ON DELETE RESTRICT,
    id_camara VARCHAR(50) NOT NULL DEFAULT 'CAM_01_ACCESO',
    fecha_hora_ingreso TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    fecha_hora_salida TIMESTAMPTZ NULL,
    metodo_acceso VARCHAR(50) NOT NULL CHECK (
        metodo_acceso IN ('Reconocimiento_Facial', 'QR_App', 'Credencial_NFC', 'Manual_Laboratorista')
    ),
    nivel_confianza_ia_pct NUMERIC(5, 2) NULL CHECK (
        nivel_confianza_ia_pct >= 0 AND nivel_confianza_ia_pct <= 100
    ),
    resultado VARCHAR(20) NOT NULL CHECK (
        resultado IN ('Permitido', 'Denegado')
    ),
    motivo_denegacion VARCHAR(255) NULL,
    temperatura_corporal NUMERIC(4, 1) NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

COMMENT ON TABLE bitacora_accesos IS 'Bitácora transaccional de cruces perimetrales y control biométrico en tiempo real';
COMMENT ON COLUMN bitacora_accesos.nivel_confianza_ia_pct IS 'Porcentaje de certidumbre reportado por el modelo de reconocimiento facial';

-- =============================================================================
-- 5. TABLA: alertas_seguridad
-- Descripción: Incidentes en tiempo real detonados por algoritmos de visión:
--              intrusiones a Zona Roja, sabotaje/oclusión de ArUco y aforo excedido.
-- =============================================================================
CREATE TABLE IF NOT EXISTS alertas_seguridad (
    id_alerta BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tipo_alerta VARCHAR(50) NOT NULL CHECK (
        tipo_alerta IN (
            'Intrusion_Zona_Roja',
            'Sabotaje_Marcador_Aruco',
            'Aforo_Excedido',
            'Desgaste_Anomalo',
            'Movimiento_Sospechoso',
            'Acceso_No_Autorizado'
        )
    ),
    nivel_severidad VARCHAR(20) NOT NULL CHECK (
        nivel_severidad IN ('Informativa', 'Advertencia', 'Critica')
    ),
    id_zona INT NULL REFERENCES zonas(id_zona) ON DELETE SET NULL,
    id_usuario INT NULL REFERENCES usuarios(id_usuario) ON DELETE SET NULL,
    id_camara VARCHAR(50) NOT NULL DEFAULT 'CAM_02_AREAS',
    timestamp_alerta TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    descripcion TEXT NOT NULL,
    evidencia_foto_path VARCHAR(255) NULL,
    resuelta BOOLEAN NOT NULL DEFAULT FALSE,
    atendida_por INT NULL REFERENCES usuarios(id_usuario) ON DELETE SET NULL,
    fecha_resolucion TIMESTAMPTZ NULL,
    notas_resolucion TEXT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

COMMENT ON TABLE alertas_seguridad IS 'Registro de incidentes de seguridad física, sabotaje y eventos perimetrales';
COMMENT ON COLUMN alertas_seguridad.evidencia_foto_path IS 'Ruta o URL al fotograma capturado durante el disparo de la alerta';

-- =============================================================================
-- 6. ÍNDICES DE RENDIMIENTO (Optimización OLTP y consultas recurrentes)
-- =============================================================================
CREATE INDEX IF NOT EXISTS idx_usuarios_matricula ON usuarios(matricula);
CREATE INDEX IF NOT EXISTS idx_usuarios_rol ON usuarios(rol);
CREATE INDEX IF NOT EXISTS idx_usuarios_estado_acreditacion ON usuarios(estado_acreditacion);

CREATE INDEX IF NOT EXISTS idx_zonas_aruco_ancla ON zonas(id_aruco_ancla);
CREATE INDEX IF NOT EXISTS idx_zonas_codigo_color ON zonas(codigo_color);

CREATE INDEX IF NOT EXISTS idx_insumos_sku ON insumos(codigo_sku);
CREATE INDEX IF NOT EXISTS idx_insumos_aruco ON insumos(id_aruco_adherido) WHERE id_aruco_adherido IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_insumos_categoria ON insumos(categoria);
CREATE INDEX IF NOT EXISTS idx_insumos_zona ON insumos(id_zona_almacen);

CREATE INDEX IF NOT EXISTS idx_bitacora_usuario ON bitacora_accesos(id_usuario);
CREATE INDEX IF NOT EXISTS idx_bitacora_zona ON bitacora_accesos(id_zona);
CREATE INDEX IF NOT EXISTS idx_bitacora_fecha_ingreso ON bitacora_accesos(fecha_hora_ingreso DESC);
CREATE INDEX IF NOT EXISTS idx_bitacora_resultado ON bitacora_accesos(resultado);

CREATE INDEX IF NOT EXISTS idx_alertas_severidad_resuelta ON alertas_seguridad(nivel_severidad, resuelta);
CREATE INDEX IF NOT EXISTS idx_alertas_timestamp ON alertas_seguridad(timestamp_alerta DESC);
CREATE INDEX IF NOT EXISTS idx_alertas_zona ON alertas_seguridad(id_zona);
CREATE INDEX IF NOT EXISTS idx_alertas_tipo ON alertas_seguridad(tipo_alerta);

-- =============================================================================
-- 7. PROCEDIMIENTOS / TRIGGERS: Actualización automática de updated_at
-- =============================================================================
CREATE OR REPLACE FUNCTION actualizar_timestamp_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_usuarios_updated_at ON usuarios;
CREATE TRIGGER trg_usuarios_updated_at
BEFORE UPDATE ON usuarios
FOR EACH ROW EXECUTE FUNCTION actualizar_timestamp_updated_at();

DROP TRIGGER IF EXISTS trg_zonas_updated_at ON zonas;
CREATE TRIGGER trg_zonas_updated_at
BEFORE UPDATE ON zonas
FOR EACH ROW EXECUTE FUNCTION actualizar_timestamp_updated_at();

DROP TRIGGER IF EXISTS trg_insumos_updated_at ON insumos;
CREATE TRIGGER trg_insumos_updated_at
BEFORE UPDATE ON insumos
FOR EACH ROW EXECUTE FUNCTION actualizar_timestamp_updated_at();

-- =============================================================================
-- 8. DATOS SEMILLA INICIALES (Datos de referencia según PROJECT_CONTEXT.md)
-- =============================================================================

-- Zonas codificadas por colorimetría ArUco
INSERT INTO zonas (nombre_zona, codigo_color, id_aruco_ancla, nivel_riesgo, aforo_maximo, requiere_acreditacion, descripcion)
VALUES
    ('Área Teórica y Casilleros', 'Verde_Teoria', 1, 'Bajo', 25, FALSE, 'Zona de libre tránsito para exposiciones teóricas y preparación de material'),
    ('Mesa Técnica de Análisis de Suelos y pH', 'Amarilla_Suelos', 11, 'Medio', 12, FALSE, 'Área equipada con sensores electroquímicos y reactivos de acidez'),
    ('Cabina de Bioseguridad y Microbiología', 'Roja_Microbiologia', 21, 'Critico', 4, TRUE, 'Zona de alta contención para cultivos patógenos y reactivos controlados')
ON CONFLICT (id_aruco_ancla) DO NOTHING;

-- Usuarios de prueba iniciales (Password hash demo: 'pbkdf2:sha256:...' o bcrypt compatible)
INSERT INTO usuarios (matricula, nombre, email, password_hash, rol, semestre_cursado, estado_acreditacion, rostro_registrado)
VALUES
    ('ADM-001', 'Dr. Roberto Mendoza', 'rmendoza@agronomia.edu.mx', '$2b$12$eXampLeHashAdmInPassw0rdSecureKey1234567890123456789012', 'Laboratorista', NULL, 'Acreditado', TRUE),
    ('DOC-102', 'Dra. Elena Villalobos', 'evillalobos@agronomia.edu.mx', '$2b$12$eXampLeHashDocPassw0rdSecureKey1234567890123456789012', 'Docente', NULL, 'Acreditado', TRUE),
    ('ALU-401', 'Carlos Alberto Morales', 'cmorales@alumno.edu.mx', '$2b$12$eXampLeHashAluPassw0rdSecureKey1234567890123456789012', 'Alumno', 4, 'Pendiente', TRUE),
    ('ALU-702', 'Mariana Solís Estrada', 'msolis@alumno.edu.mx', '$2b$12$eXampLeHashAluPassw0rdSecureKey1234567890123456789012', 'Alumno', 7, 'Acreditado', TRUE),
    ('INV-205', 'M.C. Jorge Ramos Peña', 'jramos@investigacion.edu.mx', '$2b$12$eXampLeHashInvPassw0rdSecureKey1234567890123456789012', 'Investigador', NULL, 'Acreditado', TRUE)
ON CONFLICT (matricula) DO NOTHING;

-- Insumos e instrumental de precisión con marcadores fiduciarios ArUco
INSERT INTO insumos (codigo_sku, nombre, categoria, unidad_medida, stock_actual, stock_minimo, costo_unitario, id_aruco_adherido, id_zona_almacen, estado, descripcion)
VALUES
    ('INST-PH-040', 'Potenciómetro Digital de Precisión (pH-metro Hanna HI98103)', 'Instrumental_Digital', 'unidades', 3.00, 1.00, 3200.00, 40, 2, 'Disponible', 'Instrumental sensible monitoreado con marcador ArUco 40'),
    ('INST-BAL-041', 'Balanza Analítica de Humedad Radwag MA 50/1', 'Instrumental_Digital', 'unidades', 2.00, 1.00, 18500.00, 41, 2, 'Disponible', 'Balanza de precisión monitoreada con marcador ArUco 41'),
    ('REACT-AC-01', 'Ácido Sulfúrico Concentrado 98% P.A.', 'Reactivo_Quimico', 'L', 4.50, 2.00, 680.00, NULL, 3, 'Disponible', 'Reactivo controlado para digestión Kjeldahl en Zona Roja'),
    ('REACT-AG-02', 'Agar Dextrosa Sabouraud Grado Microbiológico', 'Reactivo_Quimico', 'g', 1200.00, 300.00, 1.45, NULL, 3, 'Disponible', 'Medio de cultivo para aislamiento fúngico'),
    ('VID-PIP-10', 'Pipeta Graduada de Vidrio Clase A 10 mL', 'Vidrieria', 'piezas', 25.00, 10.00, 120.00, NULL, 1, 'Disponible', 'Vidriería de uso general en prácticas teóricas')
ON CONFLICT (codigo_sku) DO NOTHING;
