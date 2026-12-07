"""
Script de sincronización e inicialización de esquemas y datos semilla.
"""

import sys
from pathlib import Path

raiz = Path(__file__).resolve().parent.parent
if str(raiz) not in sys.path:
    sys.path.insert(0, str(raiz))

from sqlalchemy import inspect, text
from backend.database import engine, Base, SessionLocal
from backend.models.oltp_models import Rol, Usuario, Camara, BitacoraAcceso, Zona, AlertaSeguridad, Insumo, MovimientoInsumo, ConfigAruco



def sync_database():
    print("[*] Sincronizando esquema de base de datos con modelos ORM...")

    if engine.dialect.name == "sqlite":
        Base.metadata.create_all(bind=engine)
        with engine.begin() as conn:
            insp = inspect(conn)
            if "usuarios" in insp.get_table_names():
                cols_sqlite = [c["name"] for c in insp.get_columns("usuarios")]
                if "password_hash" not in cols_sqlite:
                    conn.execute(text("ALTER TABLE usuarios ADD COLUMN password_hash VARCHAR(255) NULL;"))
                    print(" -> Columna password_hash agregada a usuarios (SQLite)")
            if "bitacora_accesos" in insp.get_table_names():
                cols_bit_sq = [c["name"] for c in insp.get_columns("bitacora_accesos")]
                if "track_id" not in cols_bit_sq:
                    conn.execute(text("ALTER TABLE bitacora_accesos ADD COLUMN track_id INTEGER NULL;"))
                if "captura_path" not in cols_bit_sq:
                    conn.execute(text("ALTER TABLE bitacora_accesos ADD COLUMN captura_path VARCHAR(255) NULL;"))
        seed_roles_and_defaults()
        print("[OK] Base de datos local SQLite sincronizada correctamente.")
        return

    with engine.begin() as conn:
        # 1. Crear tabla roles si no existe
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS roles (
                id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                nombre VARCHAR(50) NOT NULL UNIQUE,
                permiso_zona_verde BOOLEAN NOT NULL DEFAULT TRUE,
                permiso_zona_amarilla BOOLEAN NOT NULL DEFAULT FALSE,
                permiso_zona_roja BOOLEAN NOT NULL DEFAULT FALSE,
                created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
        """))

        insp = inspect(conn)
        tablas = insp.get_table_names()

        # 2. Ajustar columnas en tabla usuarios
        if "usuarios" in tablas:
            cols = [c["name"] for c in insp.get_columns("usuarios")]
            if "id_usuario" in cols and "id" not in cols:
                conn.execute(text("ALTER TABLE usuarios RENAME COLUMN id_usuario TO id;"))
                print(" -> Columna id_usuario renombrada a id")
            if "nombre" in cols and "nombre_completo" not in cols:
                conn.execute(text("ALTER TABLE usuarios RENAME COLUMN nombre TO nombre_completo;"))
                print(" -> Columna nombre renombrada a nombre_completo")
            if "email" in cols and "correo" not in cols:
                conn.execute(text("ALTER TABLE usuarios RENAME COLUMN email TO correo;"))
                print(" -> Columna email renombrada a correo")
            if "id_rol" not in cols:
                conn.execute(text("ALTER TABLE usuarios ADD COLUMN id_rol INT REFERENCES roles(id) ON DELETE SET NULL;"))
                print(" -> Columna id_rol agregada a usuarios")
            if "foto_referencia_url" not in cols:
                conn.execute(text("ALTER TABLE usuarios ADD COLUMN foto_referencia_url VARCHAR(255) NULL;"))
                print(" -> Columna foto_referencia_url agregada a usuarios")
            if "foto_path" not in cols:
                conn.execute(text("ALTER TABLE usuarios ADD COLUMN foto_path VARCHAR(255) NULL;"))
                print(" -> Columna foto_path agregada a usuarios")
            if "vector_facial" not in cols:
                conn.execute(text("ALTER TABLE usuarios ADD COLUMN vector_facial TEXT NULL;"))
                print(" -> Columna vector_facial agregada a usuarios")
            if "password_hash" not in cols:
                conn.execute(text("ALTER TABLE usuarios ADD COLUMN password_hash VARCHAR(255) NULL;"))
                print(" -> Columna password_hash agregada a usuarios")
            else:
                conn.execute(text("ALTER TABLE usuarios ALTER COLUMN password_hash DROP NOT NULL;"))
            if "rol" in cols:
                conn.execute(text("ALTER TABLE usuarios ALTER COLUMN rol DROP NOT NULL;"))

        # 3. Crear o ajustar tabla camaras
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS camaras (
                id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                nombre VARCHAR(100) NOT NULL,
                ip_camara VARCHAR(50) NOT NULL,
                puerto INT NOT NULL DEFAULT 554,
                usuario_rtsp VARCHAR(100) NOT NULL,
                password_rtsp VARCHAR(100) NOT NULL,
                tipo_stream VARCHAR(20) NOT NULL DEFAULT 'stream2',
                ubicacion_zona VARCHAR(50) NOT NULL DEFAULT 'Verde_Teoria',
                funcion VARCHAR(30) NOT NULL DEFAULT 'ACCESO_PUERTA',
                activa BOOLEAN NOT NULL DEFAULT TRUE,
                created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
        """))

        if "camaras" in tablas:
            cols_cam = [c["name"] for c in insp.get_columns("camaras")]
            if "funcion" not in cols_cam:
                conn.execute(text("ALTER TABLE camaras ADD COLUMN funcion VARCHAR(30) NOT NULL DEFAULT 'ACCESO_PUERTA';"))
                print(" -> Columna funcion agregada a camaras")

        # 4. Asegurar tabla bitacora_accesos
        if "bitacora_accesos" in tablas:
            cols_bit = [c["name"] for c in insp.get_columns("bitacora_accesos")]
            # Si tiene el esquema viejo (id_acceso en vez de id, o falta tipo_evento)
            if "tipo_evento" not in cols_bit or "id_acceso" in cols_bit:
                conn.execute(text("DROP TABLE IF EXISTS bitacora_accesos CASCADE;"))
                conn.execute(text("""
                    CREATE TABLE bitacora_accesos (
                        id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                        id_usuario INT REFERENCES usuarios(id) ON DELETE SET NULL,
                        id_camara INT REFERENCES camaras(id) ON DELETE CASCADE,
                        tipo_evento VARCHAR(30) NOT NULL,
                        fecha_hora TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        nivel_confianza NUMERIC(5, 2) NULL,
                        track_id INT NULL,
                        captura_path VARCHAR(255) NULL
                    );
                """))
                print(" -> Tabla bitacora_accesos actualizada con el nuevo modelo.")
            else:
                if "track_id" not in cols_bit:
                    conn.execute(text("ALTER TABLE bitacora_accesos ADD COLUMN track_id INT NULL;"))
                if "captura_path" not in cols_bit:
                    conn.execute(text("ALTER TABLE bitacora_accesos ADD COLUMN captura_path VARCHAR(255) NULL;"))
        else:
            conn.execute(text("""
                CREATE TABLE bitacora_accesos (
                    id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                    id_usuario INT REFERENCES usuarios(id) ON DELETE SET NULL,
                    id_camara INT REFERENCES camaras(id) ON DELETE CASCADE,
                    tipo_evento VARCHAR(30) NOT NULL,
                    fecha_hora TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    nivel_confianza NUMERIC(5, 2) NULL,
                    track_id INT NULL,
                    captura_path VARCHAR(255) NULL
                );
            """))

        # 5. Asegurar tabla alertas_seguridad y relajar constraints para soportar INTRUSION_ZONA_ROJA y ALTA
        if "alertas_seguridad" in tablas:
            try:
                conn.execute(text("ALTER TABLE alertas_seguridad DROP CONSTRAINT IF EXISTS alertas_seguridad_tipo_alerta_check;"))
                conn.execute(text("ALTER TABLE alertas_seguridad DROP CONSTRAINT IF EXISTS alertas_seguridad_nivel_severidad_check;"))
            except Exception as ce:
                print(f" [!] Nota sobre constraints de alertas: {ce}")

        # 6. Asegurar y sincronizar tabla insumos
        if "insumos" in tablas:
            cols_ins = [c["name"] for c in insp.get_columns("insumos")]
            if "id_insumo" in cols_ins and "id" not in cols_ins:
                conn.execute(text("ALTER TABLE insumos RENAME COLUMN id_insumo TO id;"))
                print(" -> Columna id_insumo renombrada a id en insumos")
            if "categoria" in cols_ins and "tipo" not in cols_ins:
                conn.execute(text("ALTER TABLE insumos ADD COLUMN tipo VARCHAR(50);"))
                conn.execute(text("""
                    UPDATE insumos SET tipo = CASE 
                        WHEN UPPER(categoria) LIKE '%REACTIV%' THEN 'REACTIVO'
                        WHEN UPPER(categoria) LIKE '%INSTRUMENT%' THEN 'INSTRUMENTO_DIGITAL'
                        WHEN UPPER(categoria) LIKE '%VIDRI%' THEN 'VIDRIERIA'
                        ELSE 'REACTIVO'
                    END;
                """))
                conn.execute(text("ALTER TABLE insumos ALTER COLUMN tipo SET NOT NULL;"))
                print(" -> Columna tipo agregada y mapeada en insumos")
            if "categoria" in cols_ins:
                conn.execute(text("ALTER TABLE insumos ALTER COLUMN categoria DROP NOT NULL;"))
            conn.execute(text("ALTER TABLE insumos DROP CONSTRAINT IF EXISTS insumos_categoria_check;"))
            conn.execute(text("ALTER TABLE insumos DROP CONSTRAINT IF EXISTS insumos_unidad_medida_check;"))
            if "id_aruco_adherido" in cols_ins and "id_aruco_asociado" not in cols_ins:
                conn.execute(text("ALTER TABLE insumos RENAME COLUMN id_aruco_adherido TO id_aruco_asociado;"))
                print(" -> Columna id_aruco_adherido renombrada a id_aruco_asociado")
            if "id_zona_almacen" in cols_ins and "id_zona_origen" not in cols_ins:
                conn.execute(text("ALTER TABLE insumos RENAME COLUMN id_zona_almacen TO id_zona_origen;"))
                print(" -> Columna id_zona_almacen renombrada a id_zona_origen")
            if "activo" not in cols_ins:
                conn.execute(text("ALTER TABLE insumos ADD COLUMN activo BOOLEAN NOT NULL DEFAULT TRUE;"))
                print(" -> Columna activo agregada a insumos")
            if "numero_lote" not in cols_ins:
                conn.execute(text("ALTER TABLE insumos ADD COLUMN numero_lote VARCHAR(50);"))
                print(" -> Columna numero_lote agregada a insumos")
            if "fecha_ingreso" not in cols_ins:
                conn.execute(text("ALTER TABLE insumos ADD COLUMN fecha_ingreso DATE DEFAULT CURRENT_DATE;"))
                print(" -> Columna fecha_ingreso agregada a insumos")
            if "fecha_caducidad" not in cols_ins:
                conn.execute(text("ALTER TABLE insumos ADD COLUMN fecha_caducidad DATE;"))
                print(" -> Columna fecha_caducidad agregada a insumos")
            if "fecha_apertura" not in cols_ins:
                conn.execute(text("ALTER TABLE insumos ADD COLUMN fecha_apertura DATE;"))
                print(" -> Columna fecha_apertura agregada a insumos")
            if "temperatura_almacen" not in cols_ins:
                conn.execute(text("ALTER TABLE insumos ADD COLUMN temperatura_almacen VARCHAR(50) DEFAULT 'Ambiente';"))
                print(" -> Columna temperatura_almacen agregada a insumos")
            if "hoja_seguridad_url" not in cols_ins:
                conn.execute(text("ALTER TABLE insumos ADD COLUMN hoja_seguridad_url VARCHAR(255);"))
                print(" -> Columna hoja_seguridad_url agregada a insumos")
        else:
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS insumos (
                    id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                    codigo_sku VARCHAR(50) NOT NULL UNIQUE,
                    nombre VARCHAR(150) NOT NULL,
                    tipo VARCHAR(50) NOT NULL,
                    stock_actual FLOAT NOT NULL DEFAULT 0.0,
                    unidad_medida VARCHAR(20) NOT NULL DEFAULT 'unidad',
                    id_zona_origen INT REFERENCES zonas(id_zona) ON DELETE SET NULL,
                    id_aruco_asociado INT UNIQUE,
                    activo BOOLEAN NOT NULL DEFAULT TRUE,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
            """))

        # 7. Asegurar tabla movimientos_insumo
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS movimientos_insumo (
                id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                id_insumo INT NOT NULL REFERENCES insumos(id) ON DELETE CASCADE,
                id_usuario INT REFERENCES usuarios(id) ON DELETE SET NULL,
                tipo_movimiento VARCHAR(30) NOT NULL,
                cantidad FLOAT NOT NULL,
                fecha_hora TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
                motivo TEXT
            );
        """))


    # Asegurar directorio de capturas de evidencia
    capturas_dir = Path(__file__).resolve().parent / "static" / "capturas"
    capturas_dir.mkdir(parents=True, exist_ok=True)

    # Crear todas las demás tablas declaradas en Base si no existen
    Base.metadata.create_all(bind=engine)
    print("[OK] Tablas aseguradas y sincronizadas.")

    # Sembrar roles iniciales y defaults
    seed_roles_and_defaults()


def seed_roles_and_defaults():
    session = SessionLocal()
    try:
        roles_defecto = [
            ("Administrador", True, True, True),
            ("Docente", True, True, True),
            ("Alumno Agronomía", True, True, False),
            ("Laboratorista", True, True, True),
        ]

        roles_creados = 0
        for nombre, v, a, r in roles_defecto:
            existente = session.query(Rol).filter_by(nombre=nombre).first()
            if not existente:
                rol = Rol(
                    nombre=nombre,
                    permiso_zona_verde=v,
                    permiso_zona_amarilla=a,
                    permiso_zona_roja=r
                )
                session.add(rol)
                roles_creados += 1

        session.commit()
        if roles_creados > 0:
            print(f"[+] Se sembraron {roles_creados} roles por defecto.")

        # Sembrar o actualizar cámara Tapo C200 inicial
        camara = session.query(Camara).filter_by(nombre="Tapo C200 - Acceso Laboratorio").first()
        if not camara:
            camara_default = Camara(
                nombre="Tapo C200 - Acceso Laboratorio",
                ip_camara="192.168.43.233",
                puerto=554,
                usuario_rtsp="isaix1234",
                password_rtsp="56t78.89H",
                tipo_stream="stream2",
                ubicacion_zona="Verde_Teoria",
                funcion="ACCESO_PUERTA",
                activa=True
            )
            session.add(camara_default)
            session.commit()
            print("[+] Cámara Tapo C200 sembrada por defecto (Función: ACCESO_PUERTA).")
        else:
            if not camara.funcion:
                camara.funcion = "ACCESO_PUERTA"
                session.commit()

        # Sembrar Cámara 2 Tapo C200 si no existe
        camara2 = session.query(Camara).filter(
            (Camara.id == 2) | (Camara.funcion == "SUPERVISION_LABORATORIO") | (Camara.ip_camara == "192.168.43.223")
        ).first()
        if not camara2:
            camara2_default = Camara(
                id=2,
                nombre="Tapo C200 - Supervisión Mesas",
                ip_camara="192.168.43.223",
                puerto=554,
                usuario_rtsp="laboratorio",
                password_rtsp="56t78.89H",
                tipo_stream="stream2",
                ubicacion_zona="Amarilla_Suelos",
                funcion="SUPERVISION_LABORATORIO",
                activa=True
            )
            session.add(camara2_default)
            session.commit()
            print("[+] Cámara 2 Tapo C200 sembrada por defecto (Función: SUPERVISION_LABORATORIO).")
        else:
            # Asegurar que tenga las credenciales y nombre correctos
            camara2.usuario_rtsp = "laboratorio"
            camara2.password_rtsp = "56t78.89H"
            camara2.activa = True
            session.commit()

        # Sembrar usuarios iniciales para demo y acceso móvil
        seed_usuarios(session)

        # Sembrar Zonas delimitadas por ArUco si no existen
        seed_zonas(session)

        # Sembrar Insumos e Instrumentos iniciales si la tabla está vacía
        seed_insumos(session)

        # Sembrar configuraciones iniciales de marcadores ArUco (IDs 1, 11, 21, 40)
        seed_config_aruco(session)

    except Exception as e:
        session.rollback()
        print(f"[!] Error al sembrar datos: {e}")
    finally:
        session.close()


def seed_config_aruco(session):
    if session.query(ConfigAruco).count() > 0:
        return
    defaults = [
        (1, "Mesa Teórica (Verde)", "Verde_Teoria", "#10b981", False, 10.0, 4.8, 1.15, 1.10),
        (11, "Mesa Técnica Suelos / pH", "Amarilla_Suelos", "#f59e0b", False, 10.0, 4.8, 1.15, 1.10),
        (21, "Cabina Bioseguridad (Roja)", "Roja_Microbiologia", "#ef4444", True, 10.0, 4.8, 1.15, 1.10),
        (40, "Instrumental de Mesa", "Instrumental_Sensible", "#06b6d4", False, 3.5, 2.2, 1.0, 1.0),
    ]
    for mid, etiq, zcod, col, crit, med, esc, fw, fh in defaults:
        session.add(ConfigAruco(
            marker_id=mid,
            etiqueta=etiq,
            zona_codigo=zcod,
            color_hex=col,
            es_critica=crit,
            medida_cm=med,
            escala_zona=esc,
            factor_ancho=fw,
            factor_alto=fh,
            activo=True,
        ))
    session.commit()
    print("[+] Configuraciones iniciales de marcadores ArUco sembradas.")


def seed_usuarios(session):
    usuarios_base = [
        ("ADMIN-001", "Administrador E9", "isaix1234@gmail.com", 1),
        ("DOC-0107", "Dr. Docente Fitopatología", "docente@agronomia.e9", 2),
        ("AGRO-2022-0101", "Alumno Agronomía E9", "alumno@agronomia.e9", 3),
    ]
    for mat, nom, cor, rol_id in usuarios_base:
        u_exist = session.query(Usuario).filter((Usuario.matricula == mat) | (Usuario.correo == cor)).first()
        if not u_exist:
            nuevo_u = Usuario(
                matricula=mat,
                nombre_completo=nom,
                correo=cor,
                id_rol=rol_id,
                activo=True
            )
            session.add(nuevo_u)
    session.commit()


def seed_zonas(session):
    zonas_base = [
        {
            "id_zona": 1,
            "nombre_zona": "Zona Verde — Área Teórica y Casilleros",
            "codigo_color": "Verde_Teoria",
            "id_aruco_ancla": 1,
            "nivel_riesgo": "Bajo",
            "aforo_maximo": 25,
            "requiere_acreditacion": False,
            "descripcion": "Zona de libre tránsito, casilleros y trabajo teórico. ArUco IDs 1-10."
        },
        {
            "id_zona": 2,
            "nombre_zona": "Zona Amarilla — Mesa de Suelos y pH",
            "codigo_color": "Amarilla_Suelos",
            "id_aruco_ancla": 11,
            "nivel_riesgo": "Medio",
            "aforo_maximo": 10,
            "requiere_acreditacion": True,
            "descripcion": "Área técnica de análisis de suelos, potenciómetros y humedad. ArUco IDs 11-20."
        },
        {
            "id_zona": 3,
            "nombre_zona": "Zona Roja — Microbiología y Cabina de Bioseguridad",
            "codigo_color": "Roja_Microbiologia",
            "id_aruco_ancla": 21,
            "nivel_riesgo": "Critico",
            "aforo_maximo": 4,
            "requiere_acreditacion": True,
            "descripcion": "Área de riesgo biológico y manipulación de reactivos controlados. ArUco IDs 21-30."
        }
    ]

    for z_data in zonas_base:
        z_exist = session.query(Zona).filter_by(id_aruco_ancla=z_data["id_aruco_ancla"]).first()
        if not z_exist:
            nueva_zona = Zona(**z_data)
            session.add(nueva_zona)
    session.commit()


def seed_insumos(session):
    total_insumos = session.query(Insumo).count()
    if total_insumos > 0:
        return

    # Buscar zonas para asociar
    zv = session.query(Zona).filter_by(id_aruco_ancla=1).first()
    za = session.query(Zona).filter_by(id_aruco_ancla=11).first()
    zr = session.query(Zona).filter_by(id_aruco_ancla=21).first()

    id_zv = zv.id_zona if zv else None
    id_za = za.id_zona if za else None
    id_zr = zr.id_zona if zr else None

    insumos_semilla = [
        # Instrumentos con ArUco (>= 40)
        {
            "codigo_sku": "INS-PH-040",
            "nombre": "Medidor de pH Digital Multiparámetro",
            "tipo": "INSTRUMENTO_DIGITAL",
            "stock_actual": 3.0,
            "unidad_medida": "unidad",
            "id_zona_origen": id_za,
            "id_aruco_asociado": 40,
            "activo": True
        },
        {
            "codigo_sku": "INS-BAL-041",
            "nombre": "Balanza Analítica de Humedad de Suelos",
            "tipo": "INSTRUMENTO_DIGITAL",
            "stock_actual": 2.0,
            "unidad_medida": "unidad",
            "id_zona_origen": id_za,
            "id_aruco_asociado": 41,
            "activo": True
        },
        {
            "codigo_sku": "INS-AGI-042",
            "nombre": "Agitador Magnético con Calefacción",
            "tipo": "INSTRUMENTO_DIGITAL",
            "stock_actual": 4.0,
            "unidad_medida": "unidad",
            "id_zona_origen": id_zv,
            "id_aruco_asociado": 42,
            "activo": True
        },
        # Reactivos (botellas / frascos detectables por YOLO)
        {
            "codigo_sku": "REA-H2SO4-01",
            "nombre": "Ácido Sulfúrico Concentrado 98% (Frasco)",
            "tipo": "REACTIVO",
            "stock_actual": 2500.0,
            "unidad_medida": "ml",
            "id_zona_origen": id_zr,
            "id_aruco_asociado": None,
            "activo": True
        },
        {
            "codigo_sku": "REA-NAOH-02",
            "nombre": "Hidróxido de Sodio en Lentejas",
            "tipo": "REACTIVO",
            "stock_actual": 1200.0,
            "unidad_medida": "g",
            "id_zona_origen": id_za,
            "id_aruco_asociado": None,
            "activo": True
        },
        {
            "codigo_sku": "REA-ETOH-03",
            "nombre": "Alcohol Etílico al 96% Desnaturalizado",
            "tipo": "REACTIVO",
            "stock_actual": 5000.0,
            "unidad_medida": "ml",
            "id_zona_origen": id_zv,
            "id_aruco_asociado": None,
            "activo": True
        },
        # Vidriería
        {
            "codigo_sku": "VID-MAT-250",
            "nombre": "Matraz Erlenmeyer Pyrex 250 ml",
            "tipo": "VIDRIERIA",
            "stock_actual": 18.0,
            "unidad_medida": "unidad",
            "id_zona_origen": id_zv,
            "id_aruco_asociado": None,
            "activo": True
        },
        {
            "codigo_sku": "VID-PROB-100",
            "nombre": "Probeta Graduada de Vidrio 100 ml",
            "tipo": "VIDRIERIA",
            "stock_actual": 12.0,
            "unidad_medida": "unidad",
            "id_zona_origen": id_zv,
            "id_aruco_asociado": None,
            "activo": True
        }
    ]

    for item_data in insumos_semilla:
        ins = Insumo(**item_data)
        session.add(ins)
        session.flush()

        # Registrar movimiento inicial de apertura de inventario
        mov = MovimientoInsumo(
            id_insumo=ins.id,
            id_usuario=None,
            tipo_movimiento="ENTRADA",
            cantidad=ins.stock_actual,
            motivo="Carga inicial de inventario de laboratorio"
        )
        session.add(mov)

    session.commit()
    print(f"[+] Se sembraron {len(insumos_semilla)} insumos con sus movimientos iniciales.")


if __name__ == "__main__":
    sync_database()

