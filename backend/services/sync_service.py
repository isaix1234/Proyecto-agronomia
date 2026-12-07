"""
=============================================================================
SERVICIO DE SINCRONIZACIÓN HÍBRIDA (EDGE LOCAL <-> SUPABASE NUBE)
Proyecto E9: Laboratorio de Agronomía
=============================================================================
Permite operar en modo offline/red local con SQLite y sincronizar automáticamente
los datos hacia PostgreSQL (Supabase) cuando se detecte conexión exterior libre.
"""

import time
import threading
from datetime import datetime
from typing import Dict, Any

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from backend.database import (
    DATABASE_URL_NUBE,
    DATABASE_URL_LOCAL,
    ESTADO_HIBRIDO,
    probar_puerto_tcp,
    DB_HOST,
    DB_PORT
)
from backend.models.oltp_models import (
    Rol,
    Usuario,
    Camara,
    Zona,
    Insumo,
    MovimientoInsumo,
    BitacoraAcceso,
    AlertaSeguridad
)


def verificar_acceso_nube(timeout: float = 2.0) -> bool:
    """Verifica si Supabase en la nube es accesible en este instante."""
    puerto_int = int(DB_PORT) if str(DB_PORT).isdigit() else 5432
    if not probar_puerto_tcp(DB_HOST, puerto_int, timeout=timeout):
        return False
    engine_test = None
    try:
        engine_test = create_engine(DATABASE_URL_NUBE, connect_args={"connect_timeout": int(timeout) + 1})
        with engine_test.connect() as conn:
            conn.execute(text("SELECT 1;"))
        return True
    except Exception:
        return False
    finally:
        if engine_test is not None:
            try:
                engine_test.dispose()
            except Exception:
                pass


def sincronizar_local_hacia_nube() -> Dict[str, Any]:
    """
    Lee datos del almacenamiento local (SQLite) e inserta o actualiza
    los registros en Supabase (PostgreSQL en la nube).
    """
    ESTADO_HIBRIDO["ultimo_chequeo"] = datetime.now().isoformat()

    if not verificar_acceso_nube():
        ESTADO_HIBRIDO["nube_disponible"] = False
        ESTADO_HIBRIDO["detalle"] = f"Puerto {DB_PORT} no accesible. La sincronización se ejecutará cuando haya conexión."
        return {
            "success": False,
            "error": "Nube no disponible en esta red",
            "detalle": ESTADO_HIBRIDO["detalle"]
        }

    ESTADO_HIBRIDO["nube_disponible"] = True
    resultado = {
        "roles": 0,
        "usuarios": 0,
        "zonas": 0,
        "insumos": 0,
        "movimientos": 0,
        "alertas": 0,
        "accesos": 0
    }

    engine_local = None
    engine_nube = None
    try:
        engine_local = create_engine(DATABASE_URL_LOCAL, connect_args={"check_same_thread": False})
        engine_nube = create_engine(DATABASE_URL_NUBE, pool_pre_ping=True, connect_args={"connect_timeout": 4})

        SessionLocalSQLite = sessionmaker(bind=engine_local)
        SessionNubePG = sessionmaker(bind=engine_nube)

        with SessionLocalSQLite() as db_loc, SessionNubePG() as db_rem:
            # 1. Sincronizar Insumos
            insumos_loc = db_loc.query(Insumo).all()
            for ins in insumos_loc:
                existente = db_rem.query(Insumo).filter(Insumo.codigo_sku == ins.codigo_sku).first()
                if existente:
                    existente.nombre = ins.nombre
                    existente.stock_actual = ins.stock_actual
                    existente.tipo = ins.tipo
                    existente.unidad_medida = ins.unidad_medida
                    existente.numero_lote = ins.numero_lote
                    existente.fecha_caducidad = ins.fecha_caducidad
                    existente.temperatura_almacen = ins.temperatura_almacen
                else:
                    nuevo = Insumo(
                        codigo_sku=ins.codigo_sku,
                        nombre=ins.nombre,
                        tipo=ins.tipo,
                        stock_actual=ins.stock_actual,
                        unidad_medida=ins.unidad_medida,
                        id_zona_origen=ins.id_zona_origen,
                        id_aruco_asociado=ins.id_aruco_asociado,
                        numero_lote=ins.numero_lote,
                        fecha_ingreso=ins.fecha_ingreso,
                        fecha_caducidad=ins.fecha_caducidad,
                        temperatura_almacen=ins.temperatura_almacen,
                        activo=ins.activo
                    )
                    db_rem.add(nuevo)
                resultado["insumos"] += 1

            # 2. Sincronizar Alertas de Seguridad
            alertas_loc = db_loc.query(AlertaSeguridad).all()
            for al in alertas_loc:
                existe_al = db_rem.query(AlertaSeguridad).filter(
                    AlertaSeguridad.tipo_alerta == al.tipo_alerta,
                    AlertaSeguridad.timestamp_alerta == al.timestamp_alerta
                ).first()
                if not existe_al:
                    nueva_al = AlertaSeguridad(
                        tipo_alerta=al.tipo_alerta,
                        nivel_severidad=al.nivel_severidad,
                        id_zona=al.id_zona,
                        id_camara=al.id_camara,
                        timestamp_alerta=al.timestamp_alerta,
                        descripcion=al.descripcion,
                        evidencia_foto_path=al.evidencia_foto_path,
                        resuelta=al.resuelta
                    )
                    db_rem.add(nueva_al)
                    resultado["alertas"] += 1

            # 3. Sincronizar Movimientos de Inventario
            movs_loc = db_loc.query(MovimientoInsumo).all()
            for mv in movs_loc:
                existe_mv = db_rem.query(MovimientoInsumo).filter(
                    MovimientoInsumo.id_insumo == mv.id_insumo,
                    MovimientoInsumo.fecha_hora == mv.fecha_hora
                ).first()
                if not existe_mv:
                    nuevo_mv = MovimientoInsumo(
                        id_insumo=mv.id_insumo,
                        tipo_movimiento=mv.tipo_movimiento,
                        cantidad=mv.cantidad,
                        fecha_hora=mv.fecha_hora,
                        motivo=mv.motivo
                    )
                    db_rem.add(nuevo_mv)
                    resultado["movimientos"] += 1

            # 4. Sincronizar Bitácora de Accesos y Logins
            accesos_loc = db_loc.query(BitacoraAcceso).all()
            for acc in accesos_loc:
                fecha = acc.fecha_hora
                if isinstance(fecha, str):
                    try:
                        fecha = datetime.fromisoformat(fecha)
                    except Exception:
                        pass
                existe_acc = db_rem.query(BitacoraAcceso).filter(
                    BitacoraAcceso.id_usuario == acc.id_usuario,
                    BitacoraAcceso.tipo_evento == acc.tipo_evento,
                    BitacoraAcceso.fecha_hora == fecha
                ).first()
                if not existe_acc:
                    nuevo_acc = BitacoraAcceso(
                        id_usuario=acc.id_usuario,
                        id_camara=acc.id_camara if acc.id_camara else 1,
                        tipo_evento=acc.tipo_evento,
                        fecha_hora=fecha,
                        nivel_confianza=acc.nivel_confianza
                    )
                    db_rem.add(nuevo_acc)
                    resultado["accesos"] += 1

            db_rem.commit()

        ESTADO_HIBRIDO["ultimo_sync"] = datetime.now().isoformat()
        ESTADO_HIBRIDO["detalle"] = "Sincronización completada exitosamente con la nube Supabase."
        print(f"[OK] [SINCRONIZACIÓN HÍBRIDA] Datos subidos a Supabase con éxito: {resultado}")
        return {
            "success": True,
            "mensaje": "Sincronización híbrida exitosa",
            "sincronizados": resultado,
            "timestamp": ESTADO_HIBRIDO["ultimo_sync"]
        }

    except Exception as e:
        ESTADO_HIBRIDO["detalle"] = f"Error durante la sincronización: {e}"
        print(f"[ERROR] [SINCRONIZACIÓN HÍBRIDA] Fallo: {e}")
        return {
            "success": False,
            "error": str(e)
        }
    finally:
        for _eng in (engine_local, engine_nube):
            if _eng is not None:
                try:
                    _eng.dispose()
                except Exception:
                    pass


def _bucle_monitoreo():
    """Hilo demonio que sondea la nube cada 60 segundos para sincronizar."""
    while True:
        try:
            time.sleep(60)
            puerto_int = int(DB_PORT) if str(DB_PORT).isdigit() else 5432
            disponible = probar_puerto_tcp(DB_HOST, puerto_int, timeout=2.0)
            ESTADO_HIBRIDO["ultimo_chequeo"] = datetime.now().isoformat()
            if disponible:
                if not ESTADO_HIBRIDO["nube_disponible"]:
                    print("[*] [MODO HÍBRIDO] Red con acceso a Supabase detectada. Ejecutando sincronización automática...")
                    sincronizar_local_hacia_nube()
                ESTADO_HIBRIDO["nube_disponible"] = True
            else:
                ESTADO_HIBRIDO["nube_disponible"] = False
        except Exception:
            pass


_hilo_demonio = None

def iniciar_demonio_hibrido():
    """Inicia el hilo en segundo plano si aún no está corriendo."""
    global _hilo_demonio
    if _hilo_demonio is None or not _hilo_demonio.is_alive():
        _hilo_demonio = threading.Thread(target=_bucle_monitoreo, daemon=True, name="HybridSyncDaemon")
        _hilo_demonio.start()
        print("[*] [MODO HÍBRIDO] Demonio de monitoreo de red y sincronización en segundo plano iniciado.")

