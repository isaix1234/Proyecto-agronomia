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
from backend.models.oltp_models import Rol, Usuario, Camara, BitacoraAcceso


def sync_database():
    print("[*] Sincronizando esquema de base de datos con modelos ORM...")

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
            if "password_hash" in cols:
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
                        nivel_confianza NUMERIC(5, 2) NULL
                    );
                """))
                print(" -> Tabla bitacora_accesos actualizada con el nuevo modelo.")
        else:
            conn.execute(text("""
                CREATE TABLE bitacora_accesos (
                    id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                    id_usuario INT REFERENCES usuarios(id) ON DELETE SET NULL,
                    id_camara INT REFERENCES camaras(id) ON DELETE CASCADE,
                    tipo_evento VARCHAR(30) NOT NULL,
                    fecha_hora TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    nivel_confianza NUMERIC(5, 2) NULL
                );
            """))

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

    except Exception as e:
        session.rollback()
        print(f"[!] Error al sembrar datos: {e}")
    finally:
        session.close()


if __name__ == "__main__":
    sync_database()
