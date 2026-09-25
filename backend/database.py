"""
=============================================================================
MÓDULO DE BASE DE DATOS Y CONEXIÓN CON SQLALCHEMY 2.x
Proyecto E9: Laboratorio de Agronomía
=============================================================================
Provee el Engine, la fábrica de sesiones (SessionLocal), el modelo base (Base),
generadores de contexto de sesión (get_db) y la función de prueba de conexión.
"""

import os
import sys
from pathlib import Path
from contextlib import contextmanager
from typing import Generator
from urllib.parse import quote_plus

# Configurar stdout/stderr con soporte utf-8 o reemplazo para consolas Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from sqlalchemy import create_engine, text, inspect
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from sqlalchemy.exc import OperationalError, SQLAlchemyError

# =============================================================================
# 0. Carga de Variables de Entorno desde .env (sin dependencias externas)
# =============================================================================
def _cargar_env() -> None:
    """Busca y carga variables desde el archivo .env si existe."""
    rutas_candidatas = [
        Path.cwd() / ".env",
        Path(__file__).resolve().parent.parent / ".env",
        Path(__file__).resolve().parent / ".env",
    ]
    for ruta in rutas_candidatas:
        if ruta.exists():
            with open(ruta, "r", encoding="utf-8") as f:
                for linea in f:
                    linea = linea.strip()
                    if linea and not linea.startswith("#") and "=" in linea:
                        clave, valor = linea.split("=", 1)
                        clave = clave.strip()
                        valor = valor.strip().strip("\"'")
                        if clave not in os.environ:
                            os.environ[clave] = valor
            break

_cargar_env()

# =============================================================================
# 1. Configuración de Parámetros de Conexión
# =============================================================================
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "56t78.89H")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "laboratorio_agronomia")

# Soporte para URL directa o construcción estandarizada
_raw_url = os.getenv(
    "DATABASE_URL",
    f"postgresql+psycopg2://{quote_plus(DB_USER)}:{quote_plus(DB_PASSWORD)}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)

# Garantizar dialecto postgresql+psycopg2
if _raw_url.startswith("postgres://"):
    DATABASE_URL = _raw_url.replace("postgres://", "postgresql+psycopg2://", 1)
elif _raw_url.startswith("postgresql://") and not _raw_url.startswith("postgresql+psycopg2://"):
    DATABASE_URL = _raw_url.replace("postgresql://", "postgresql+psycopg2://", 1)
else:
    DATABASE_URL = _raw_url

# =============================================================================
# 2. Inicialización de Engine y Sesión (SQLAlchemy 2.x)
# =============================================================================
engine = create_engine(
    DATABASE_URL,
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True,  # Verifica validez de conexiones recicladas
    echo=False
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

# Clase base para definición de modelos ORM
Base = declarative_base()


# =============================================================================
# 3. Context Managers y Dependencias de Sesión para Endpoints
# =============================================================================
@contextmanager
def get_db_context() -> Generator[Session, None, None]:
    """
    Context manager seguro para scripts o tareas en segundo plano.
    Maneja commit automático y rollback en caso de error.
    """
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_db() -> Generator[Session, None, None]:
    """
    Generador de sesión para inyección de dependencias en Flask/FastAPI.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# =============================================================================
# 4. Inicializador DDL del Esquema SQL
# =============================================================================
def init_db(sql_filepath: str = None) -> bool:
    """
    Ejecuta el script SQL DDL para crear las tablas relacionales del esquema OLTP.
    """
    if sql_filepath is None:
        raiz_proyecto = Path(__file__).resolve().parent.parent
        sql_filepath = str(raiz_proyecto / "data_warehouse" / "schema_oltp.sql")

    ruta = Path(sql_filepath)
    if not ruta.exists():
        print(f"[ERROR] No se localizó el archivo DDL en: {ruta}")
        return False

    print(f"[*] Aplicando esquema DDL desde: {ruta.name}...")
    try:
        with open(ruta, "r", encoding="utf-8") as f:
            script_sql = f.read()

        # Separar comandos en bloques o ejecutar directamente con conexión nativa/raw
        with engine.begin() as conn:
            # En PostgreSQL podemos ejecutar el script completo con raw_connection o text
            conn.connection.cursor().execute(script_sql)

        print("[OK] Esquema OLTP inicializado con éxito.")
        return True
    except Exception as e:
        print(f"[ERROR] Fallo al inicializar el esquema: {e}")
        return False


# =============================================================================
# 5. Función de Diagnóstico y Prueba de Conexión
# =============================================================================
def test_connection(verbose: bool = True) -> bool:
    """
    Prueba la conexión a PostgreSQL con SQLAlchemy 2.x.
    Inspecciona versión, base de datos, usuario y tablas del esquema public.
    """
    tablas_esperadas = [
        "usuarios",
        "zonas",
        "insumos",
        "bitacora_accesos",
        "alertas_seguridad"
    ]

    if verbose:
        print("\n" + "=" * 70)
        print("   PRUEBA DE CONEXIÓN A POSTGRESQL — SQLALCHEMY 2.x")
        print("   Proyecto E9: Laboratorio de Agronomía")
        print("=" * 70)
        print(f" Host / Puerto:  {DB_HOST}:{DB_PORT}")
        print(f" Base de Datos:  {DB_NAME}")
        print(f" Usuario:        {DB_USER}")
        print("-" * 70)

    try:
        with engine.connect() as conn:
            # 1. Información del servidor y versión
            res_version = conn.execute(text("SELECT version();")).scalar()
            
            # 2. Información de sesión actual
            info_query = text("SELECT current_database(), current_user, inet_server_addr(), inet_server_port();")
            res_info = conn.execute(info_query).fetchone()

            db_activa = res_info[0] if res_info else DB_NAME
            usr_activo = res_info[1] if res_info else DB_USER
            srv_ip = res_info[2] if res_info and res_info[2] else "localhost"
            srv_port = res_info[3] if res_info and res_info[3] else DB_PORT

            # 3. Inspección de tablas en el esquema 'public'
            inspector = inspect(engine)
            tablas_existentes = inspector.get_table_names(schema="public")

            if verbose:
                print("[OK] Conexión establecida exitosamente con PostgreSQL!")
                print(f" [+] Versión:    {res_version.split(',')[0] if res_version else 'N/A'}")
                print(f" [+] Base:       {db_activa}")
                print(f" [+] Usuario:    {usr_activo}")
                print(f" [+] Conectado:  {srv_ip}:{srv_port}")
                print("-" * 70)
                print(f" [i] Tablas encontradas en 'public' ({len(tablas_existentes)}):")

                # Conteo de registros por cada tabla
                for tabla in tablas_existentes:
                    try:
                        conteo = conn.execute(text(f"SELECT COUNT(*) FROM {tabla};")).scalar()
                        print(f"     * {tabla:<22} -> {conteo} registros")
                    except Exception:
                        print(f"     * {tabla:<22}")

                print("-" * 70)
                # Validar tablas requeridas por el proyecto
                faltantes = [t for t in tablas_esperadas if t not in tablas_existentes]
                if not faltantes:
                    print("[OK] Estado: Todas las tablas del esquema OLTP están presentes y operativas.")
                else:
                    print(f"[!] Tablas del esquema pendientes por crear: {faltantes}")
                    print("    Sugerencia: Ejecute 'python backend/database.py --init' para crearlas.")

                print("=" * 70 + "\n")
            return True

    except UnicodeDecodeError as ue:
        if verbose:
            # Manejo especial para mensajes localizados de libpq en Windows
            msg = ue.object.decode("latin-1", errors="replace") if hasattr(ue, "object") else str(ue)
            print("[ERROR DE CONEXIÓN / AUTENTICACIÓN]")
            print(f" Detalle: {msg.strip()}")
            print("-" * 70)
            print(" Verifique que la contraseña configurada en .env o DB_PASSWORD sea correcta.")
            print("=" * 70 + "\n")
        return False

    except OperationalError as oe:
        if verbose:
            print("[ERROR OPERACIONAL DE BASE DE DATOS]")
            print(f" Detalle: {oe.orig if hasattr(oe, 'orig') else str(oe)}")
            print("-" * 70)
            print(" Guía de resolución:")
            print(" 1. Verifique que el servicio de PostgreSQL esté activo en el puerto 5432.")
            print(" 2. Revise las credenciales en el archivo .env.")
            print(f" 3. Si la base '{DB_NAME}' no existe, créela con:")
            print(f"    CREATE DATABASE {DB_NAME};")
            print("=" * 70 + "\n")
        return False

    except SQLAlchemyError as se:
        if verbose:
            print(f"[ERROR SQLALCHEMY] {str(se)}")
            print("=" * 70 + "\n")
        return False

    except Exception as e:
        if verbose:
            print(f"[ERROR INESPERADO] {type(e).__name__}: {str(e)}")
            print("=" * 70 + "\n")
        return False


# =============================================================================
# 6. Punto de Entrada para Pruebas e Inicialización
# =============================================================================
if __name__ == "__main__":
    # Soporte para bandera --init o --setup
    if len(sys.argv) > 1 and sys.argv[1] in ("--init", "-i", "--setup"):
        init_db()

    exito = test_connection(verbose=True)
    sys.exit(0 if exito else 1)
