"""
Rutas API RESTful para la plataforma de monitoreo del Laboratorio de Agronomía (E9)
Incluye reconocimiento facial biométrico, streaming con inferencia y control PTZ.
"""

import os
import csv
import io
import json
import time
import base64
import threading
from datetime import datetime, date, timedelta
from pathlib import Path
from typing import Dict, Optional, Union, List, Any
from flask import Blueprint, request, jsonify, Response, current_app, render_template
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
import cv2
import numpy as np
from sqlalchemy import func, or_

from backend.database import get_db_context
from backend.models.oltp_models import Rol, Usuario, Camara, BitacoraAcceso, Zona, AlertaSeguridad, Insumo, MovimientoInsumo, ConfigAruco
from vision.rtsp_stream import RTSPStreamReader
from vision.face_engine import face_engine
from vision.aruco_zones import aruco_zones_engine
from vision.detector_insumos import detector_insumos
from vision.tapo_ptz import tapo_ptz
from vision.ptz_tracker import PTZFaceTracker
from vision.speaker_engine import speaker_engine
from vision.camera_discovery import camera_discovery


api_bp = Blueprint("api", __name__, url_prefix="/api")

# Instancia del motor de seguimiento facial activo con motores PTZ
ptz_tracker = PTZFaceTracker(tapo_ptz, face_engine)

# Directorio de subida de fotos para biometría
UPLOAD_FOLDER = Path(__file__).resolve().parent.parent / "static" / "uploads"
UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

# Registro global de lectores de video compartidos por cámara
active_streams: Dict[int, RTSPStreamReader] = {}
stream_lock = threading.Lock()

# Caché en memoria de cámaras para evitar saturación de conexiones a Supabase en streaming rápido
_camaras_cache: Dict[int, Camara] = {}
_camaras_cache_time: float = 0.0
_camaras_db_backoff_until: float = 0.0
_camaras_cache_lock = threading.Lock()


def _cargar_camaras_sqlite_fallback() -> List[Camara]:
    """Lee las cámaras desde el SQLite local si la BD principal falla y no hay caché."""
    try:
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        from backend.database import DATABASE_URL_LOCAL
        eng = create_engine(DATABASE_URL_LOCAL, connect_args={"check_same_thread": False})
        try:
            Sess = sessionmaker(bind=eng)
            with Sess() as s_loc:
                cams = s_loc.query(Camara).order_by(Camara.id.asc()).all()
                for c in cams:
                    s_loc.expunge(c)
                return cams
        finally:
            eng.dispose()
    except Exception:
        return []


def obtener_todas_camaras_cacheadas(forzar_refresco: bool = False) -> List[Camara]:
    """Obtiene la lista completa de cámaras usando BD principal con caché y fallback local."""
    global _camaras_cache, _camaras_cache_time, _camaras_db_backoff_until
    now = time.time()

    with _camaras_cache_lock:
        cache_vigente = bool(_camaras_cache) and (now - _camaras_cache_time) <= 60.0
        en_backoff = bool(_camaras_cache) and (now < _camaras_db_backoff_until)
        if not forzar_refresco and (cache_vigente or en_backoff):
            return sorted(_camaras_cache.values(), key=lambda c: c.id)

    try:
        with get_db_context() as session:
            cams = session.query(Camara).order_by(Camara.id.asc()).all()
            nuevo_cache: Dict[int, Camara] = {}
            for c in cams:
                session.expunge(c)
                nuevo_cache[c.id] = c
            with _camaras_cache_lock:
                _camaras_cache = nuevo_cache
                _camaras_cache_time = time.time()
                _camaras_db_backoff_until = 0.0
            return sorted(nuevo_cache.values(), key=lambda c: c.id)
    except Exception as e:
        print(f"[!] [CamarasCache] Error consultando BD principal, usando caché/respaldo: {e}")
        with _camaras_cache_lock:
            _camaras_db_backoff_until = time.time() + 15.0
            if _camaras_cache:
                return sorted(_camaras_cache.values(), key=lambda c: c.id)

        cams_loc = _cargar_camaras_sqlite_fallback()
        if cams_loc:
            with _camaras_cache_lock:
                _camaras_cache = {c.id: c for c in cams_loc}
                _camaras_cache_time = time.time()
            return cams_loc
        return []


def obtener_camara_cacheada(camara_id: int) -> Optional[Camara]:
    now = time.time()
    with _camaras_cache_lock:
        cached = _camaras_cache.get(camara_id)
        if cached is not None and ((now - _camaras_cache_time) <= 60.0 or now < _camaras_db_backoff_until):
            return cached

    cams = obtener_todas_camaras_cacheadas(forzar_refresco=False)
    for c in cams:
        if c.id == camara_id:
            return c
    return _camaras_cache.get(camara_id)


def invalidar_cache_camaras(camara_id: Optional[int] = None) -> None:
    """Invalida la caché en memoria de cámaras tras cambios de IP, estado o credenciales."""
    global _camaras_cache, _camaras_cache_time, _camaras_db_backoff_until
    with _camaras_cache_lock:
        if camara_id is None:
            _camaras_cache.clear()
            _camaras_cache_time = 0.0
        else:
            _camaras_cache.pop(camara_id, None)
            _camaras_cache_time = 0.0
        _camaras_db_backoff_until = 0.0


def _reiniciar_stream_camara(camara_id: int, detener_solamente: bool = False) -> Optional[RTSPStreamReader]:
    """Detiene cualquier lector RTSP previo y, si la cámara está activa, abre uno con la BD vigente."""
    invalidar_cache_camaras(camara_id)
    with stream_lock:
        old_stream = active_streams.pop(camara_id, None)
        if old_stream is not None:
            try:
                old_stream.stop()
            except Exception:
                pass

    if detener_solamente:
        return None

    with get_db_context() as session:
        cam = session.get(Camara, camara_id)
        if not cam or not cam.activa:
            return None
        session.expunge(cam)
    return get_or_create_stream(cam)

# Estado en memoria del último evento de reconocimiento en puerta
ultimo_reconocimiento: Optional[Dict] = None
ultimo_reconocimiento_lock = threading.Lock()
registro_acceso_cooldown: Dict[Union[int, str], float] = {}

# Estado global en memoria para aforo dinámico en tiempo real (HU2)
_aforo_lock = threading.Lock()
_usuarios_presentes: Dict[Union[int, str], Dict] = {}
_aforo_dinamico = {
    "ocupacion_actual": 0,
    "capacidad_nominal": 25,
    "entradas_hoy": 0,
    "salidas_hoy": 0
}


def procesar_paso_biometrico(uid: Optional[int], nombre: str, rol: str, cam_id: int, conf: float, es_autorizado: bool):
    """
    Rastrea inteligentemente el aforo con asignación de ID y prevención de reconteo:
    - Asigna un identificador único (uid de la base de datos o tag anónimo).
    - Mantiene el registro de personas actualmente dentro del laboratorio.
    - Si no está presente: registra ENTRADA (+1 aforo).
    - Si ya está presente y vuelve a cruzar tras permanecer dentro (>12s): registra SALIDA (-1 aforo).
    - Si permanece en el umbral: el cooldown evita duplicar el conteo.
    """
    now = time.time()
    user_key = uid if (uid is not None and es_autorizado) else f"ANON_{nombre}"

    last_action_time = registro_acceso_cooldown.get(user_key, 0.0)
    if (now - last_action_time) < 10.0:
        return

    registro_acceso_cooldown[user_key] = now

    if not es_autorizado:
        speaker_engine.hablar("Atención, persona no identificada. Acceso denegado.", cooldown_sec=8.0)
        threading.Thread(
            target=registrar_evento_bitacora,
            args=(uid, cam_id, "ACCESO_DENEGADO", conf),
            daemon=True
        ).start()
        return

    with _aforo_lock:
        if user_key not in _usuarios_presentes:
            tipo_ev = "ENTRADA"
            _usuarios_presentes[user_key] = {"id_usuario": uid, "nombre": nombre, "rol": rol, "time": now}
            _aforo_dinamico["ocupacion_actual"] += 1
            _aforo_dinamico["entradas_hoy"] += 1
            aforo_act = _aforo_dinamico["ocupacion_actual"]
            maximo = _aforo_dinamico["capacidad_nominal"]
            speaker_engine.hablar(f"Acceso autorizado. Bienvenido {nombre}. Aforo: {aforo_act} de {maximo}.", cooldown_sec=6.0)
        else:
            ingreso_time = _usuarios_presentes[user_key].get("time", now)
            if (now - ingreso_time) > 12.0:
                tipo_ev = "SALIDA"
                del _usuarios_presentes[user_key]
                if _aforo_dinamico["ocupacion_actual"] > 0:
                    _aforo_dinamico["ocupacion_actual"] -= 1
                _aforo_dinamico["salidas_hoy"] += 1
                aforo_act = _aforo_dinamico["ocupacion_actual"]
                speaker_engine.hablar(f"Hasta luego {nombre}. Registro de salida completado. Aforo: {aforo_act}.", cooldown_sec=6.0)
            else:
                return

    threading.Thread(
        target=registrar_evento_bitacora,
        args=(uid, cam_id, tipo_ev, conf),
        daemon=True
    ).start()


def obtener_aforo_actual() -> dict:
    from vision.aforo_tracker import aforo_manager
    return aforo_manager.obtener_estado_aforo()



def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def sincronizar_rostros_en_memoria():
    """Carga los vectores faciales de todos los usuarios activos en el FaceBiometricEngine."""
    try:
        with get_db_context() as session:
            usuarios = session.query(Usuario).filter(Usuario.activo == True).all()
            data = []
            for u in usuarios:
                if u.vector_facial:
                    d = u.to_dict()
                    d["vector_facial"] = u.vector_facial
                    data.append(d)
            count = face_engine.cargar_usuarios_activos(data)
            print(f"[FaceEngine] Sincronizados {count} rostros activos en memoria.")
    except Exception as e:
        print(f"[!] Error sincronizando rostros con FaceEngine: {e}")


def sincronizar_config_aruco_en_memoria():
    """Carga las configuraciones personalizadas de marcadores ArUco en ArucoZonesEngine."""
    try:
        with get_db_context() as session:
            configs = session.query(ConfigAruco).order_by(ConfigAruco.marker_id.asc()).all()
            data = [c.to_dict() for c in configs]
            count = aruco_zones_engine.cargar_configuraciones_aruco(data)
            print(f"[ArucoEngine] Sincronizadas {count} configuraciones de marcadores en memoria.")
    except Exception as e:
        print(f"[!] Error sincronizando configuraciones ArUco: {e}")


def get_or_create_stream(camara: Camara) -> RTSPStreamReader:
    """Obtiene el lector multihilo en caché o inicia uno nuevo para la cámara."""
    with stream_lock:
        if camara.id in active_streams:
            stream = active_streams[camara.id]
            if stream.is_running:
                return stream

        # Construir RTSPStreamReader con la URL de la cámara
        rtsp_url = camara.get_rtsp_url()
        # Si la cámara tiene una IP de red real (ej: 192.168.x.x), auto_fallback=False
        # para que nunca sea secuestrada por la webcam local oscura de la laptop
        is_local_ip = str(camara.ip_camara).strip().lower() in ("127.0.0.1", "localhost", "")
        stream = RTSPStreamReader(
            rtsp_url=rtsp_url,
            fallback_index=0,
            timeout_sec=8.0,
            auto_fallback=is_local_ip
        )
        stream.start()
        active_streams[camara.id] = stream
        return stream


def registrar_evento_bitacora(
    user_id: Optional[int],
    cam_id: int,
    tipo: str,
    confianza: float,
    track_id: Optional[int] = None,
    captura_path: Optional[str] = None
):
    """Guarda evento en la tabla bitacora_accesos de forma desacoplada."""
    try:
        with get_db_context() as s:
            bitacora = BitacoraAcceso(
                id_usuario=user_id,
                id_camara=cam_id,
                tipo_evento=tipo,
                nivel_confianza=confianza,
                track_id=track_id,
                captura_path=captura_path
            )
            s.add(bitacora)
    except Exception as e:
        print(f"[!] Error guardando en bitacora_accesos: {e}")


def _on_aforo_identificacion(payload: Dict[str, Any]) -> None:
    """Callback disparado por AforoManager para actualizar puerta en vivo y persistir bitácora."""
    global ultimo_reconocimiento
    es_conocido = bool(payload.get("es_conocido"))
    with ultimo_reconocimiento_lock:
        ultimo_reconocimiento = {
            "estado": "AUTORIZADO" if es_conocido else "DENEGADO",
            "id_usuario": payload.get("id_usuario"),
            "track_id": payload.get("track_id"),
            "matricula": payload.get("matricula"),
            "nombre": payload.get("nombre") or "Persona No Identificada",
            "rol": payload.get("rol") or "Visitante",
            "correo": payload.get("correo"),
            "confianza": payload.get("confianza", 0.0),
            "camara_id": payload.get("camara_id", 1),
            "camara_nombre": payload.get("camara_nombre") or f"Cámara {payload.get('camara_id', 1)}",
            "foto_referencia_url": payload.get("foto_referencia_url"),
            "captura_url": payload.get("captura_url"),
            "timestamp": payload.get("timestamp") or datetime.now().strftime("%H:%M:%S"),
            "epoch": payload.get("epoch") or time.time()
        }

    if payload.get("persistir_db"):
        tipo_ev = "ENTRADA" if es_conocido else "ACCESO_DENEGADO"
        registrar_evento_bitacora(
            user_id=payload.get("id_usuario"),
            cam_id=int(payload.get("camara_id", 1)),
            tipo=tipo_ev,
            confianza=float(payload.get("confianza", 0.0)),
            track_id=payload.get("track_id"),
            captura_path=payload.get("captura_url")
        )


try:
    from vision.aforo_tracker import aforo_manager as _aforo_mgr_hook
    _aforo_mgr_hook.set_identificacion_callback(_on_aforo_identificacion)
except Exception as _e_hook:
    print(f"[!] No se pudo registrar callback en aforo_manager: {_e_hook}")


def generate_mjpeg_stream(stream: RTSPStreamReader, cam_id: int, cam_nombre: str, cam_funcion: str, force_mode: Optional[str] = None):
    """
    Generador multipart JPEG con:
    - Reconocimiento facial si la cámara es 'ACCESO_PUERTA'.
    - Supervisión perimetral ArUco, colorimetría y tolerancia a sabotaje si es
      'SUPERVISION_LABORATORIO' (o force_mode == 'aruco').
    """
    global ultimo_reconocimiento
    
    modo_req = (force_mode or "").lower().strip()
    es_encuadre = (modo_req in ("encuadre", "face_crop", "auto_encuadre"))

    if modo_req == "aruco":
        es_supervision = True
        es_acceso = False
    elif modo_req == "acceso":
        es_supervision = False
        es_acceso = True
    elif modo_req == "dual":
        es_supervision = True
        es_acceso = True
    else:
        # Modo por defecto inteligente:
        if cam_funcion == "SUPERVISION_LABORATORIO":
            es_supervision = True
            es_acceso = False
        else:
            # En cámaras de acceso o pruebas (Tapo C200 escritorio):
            # Activar MODO DUAL (Reconocimiento Facial + Detección ArUco simultánea)
            # para que cualquier etiqueta ArUco mostrada a la cámara sea detectada y proyectada
            es_supervision = True
            es_acceso = True

    frame_counter = 0
    cached_recognition = None

    while True:
        try:
            # Si el stream fue reemplazado tras reescaneo/cambio de IP, reenganchar al nuevo
            if not stream.is_running:
                nuevo_stream = active_streams.get(cam_id)
                if nuevo_stream is None:
                    cam_fresh = obtener_camara_cacheada(cam_id)
                    if cam_fresh and cam_fresh.activa:
                        nuevo_stream = get_or_create_stream(cam_fresh)
                if nuevo_stream is not None and nuevo_stream is not stream:
                    stream = nuevo_stream

            ret, frame = stream.read()
            now = time.time()

            if ret and frame is not None and frame.size > 0:
                frame_counter += 1
                display_frame = frame.copy()

                # Modo Auto-Encuadre: Recorta y enfoca exclusivamente el rostro
                if es_encuadre:
                    ok_enc, crop_face, info_enc = face_engine.encuadrar_rostro(
                        display_frame,
                        margen=0.55,
                        target_size=(540, 540),
                        min_conf=0.35,
                        dibujar_reticula=True
                    )
                    if ok_enc:
                        display_frame = crop_face
                    else:
                        h_d, w_d = display_frame.shape[:2]
                        cv2.rectangle(display_frame, (0, h_d - 40), (w_d, h_d), (15, 20, 25), -1)
                        cv2.putText(
                            display_frame,
                            "[AUTO-ENCUADRE ACTIVO] BUSCANDO ROSTRO... MIRE A LA CAMARA",
                            (15, h_d - 14),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.50,
                            (0, 220, 115),
                            1,
                            cv2.LINE_AA
                        )

                # Procesar detección y tracking de personas con IDs persistentes y aforo
                from vision.aforo_tracker import aforo_manager
                display_frame, personas_activas = aforo_manager.procesar_fotograma_camara(
                    camara_id=cam_id,
                    frame=display_frame,
                    dibujar_hud=True,
                    camara_nombre=cam_nombre
                )

                # Procesar supervisión perimetral ArUco y detección de instrumental/reactivos
                if es_supervision:
                    display_frame, _ = aruco_zones_engine.procesar_cuadro(display_frame, cam_id=cam_id)
                    if (frame_counter % 3 == 0) or modo_req in ("aruco", "insumos"):
                        try:
                            display_frame, _ = detector_insumos.procesar_frame(display_frame)
                        except Exception as e_ins:
                            pass


                # Codificar a JPEG
                success, buffer = cv2.imencode(".jpg", display_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 75])
                if success:
                    yield (
                        b"--frame\r\n"
                        b"Content-Type: image/jpeg\r\n\r\n" + buffer.tobytes() + b"\r\n"
                    )
                time.sleep(0.033)
            else:
                # Placeholder de sincronización
                placeholder = np.zeros((360, 640, 3), dtype=np.uint8)
                placeholder[:] = (20, 24, 28)
                status = stream.get_status()
                cv2.putText(placeholder, f"{cam_nombre}", (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (255, 255, 255), 2, cv2.LINE_AA)
                cv2.putText(placeholder, f"Conectando a {status['source_status']}...", (20, 190), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 215, 115), 2, cv2.LINE_AA)
                success, buffer = cv2.imencode(".jpg", placeholder, [int(cv2.IMWRITE_JPEG_QUALITY), 60])
                if success:
                    yield (b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + buffer.tobytes() + b"\r\n")
                time.sleep(0.1)
        except Exception as e:
            print(f"[!] Error en generate_mjpeg_stream ({cam_id}): {e}")
            time.sleep(0.2)


# =============================================================================
# 1. ENDPOINTS DE CÁMARAS Y CONTROL PTZ
# =============================================================================

@api_bp.route("/camaras", methods=["GET"])
def get_camaras():
    """Listar todas las cámaras registradas (con caché y respaldo local ante saturación de nube)."""
    camaras = obtener_todas_camaras_cacheadas()
    data = []
    for cam in camaras:
        c_dict = cam.to_dict()
        stream = active_streams.get(cam.id)
        if stream and stream.is_running:
            st = stream.get_status()
            c_dict["stream_status"] = st["source_status"]
            c_dict["fps"] = st["fps"]
            c_dict["is_connected"] = st["is_connected"]
        else:
            c_dict["stream_status"] = "Inactivo"
            c_dict["fps"] = 0.0
            c_dict["is_connected"] = False
        data.append(c_dict)

    return jsonify({"success": True, "data": data}), 200


@api_bp.route("/camaras", methods=["POST"])
def create_camara():
    """Registrar una nueva cámara Tapo / RTSP con su función designada."""
    body = request.get_json(silent=True) or request.form.to_dict()
    if not body:
        return jsonify({"success": False, "error": "Datos inválidos o faltantes"}), 400

    nombre = body.get("nombre", "").strip()
    ip_camara = body.get("ip_camara", "").strip()
    puerto = int(body.get("puerto", 554))
    usuario_rtsp = body.get("usuario_rtsp", "").strip()
    password_rtsp = body.get("password_rtsp", "").strip()
    tipo_stream = body.get("tipo_stream", "stream2").strip()
    ubicacion_zona = body.get("ubicacion_zona", "Verde_Teoria").strip()
    funcion = body.get("funcion", "ACCESO_PUERTA").strip()
    activa = bool(body.get("activa", True))

    if not nombre or not ip_camara or not usuario_rtsp or not password_rtsp:
        return jsonify({
            "success": False,
            "error": "Nombre, IP, usuario RTSP y contraseña son obligatorios"
        }), 400

    with get_db_context() as session:
        nueva_camara = Camara(
            nombre=nombre,
            ip_camara=ip_camara,
            puerto=puerto,
            usuario_rtsp=usuario_rtsp,
            password_rtsp=password_rtsp,
            tipo_stream=tipo_stream,
            ubicacion_zona=ubicacion_zona,
            funcion=funcion,
            activa=activa
        )
        session.add(nueva_camara)
        session.flush()
        cam_dict = nueva_camara.to_dict()
        cam_new_id = nueva_camara.id

    invalidar_cache_camaras(cam_new_id)
    return jsonify({"success": True, "data": cam_dict, "message": "Cámara registrada exitosamente"}), 201


@api_bp.route("/camaras/<int:camara_id>", methods=["PUT"])
def update_camara(camara_id: int):
    """Actualiza IP, credenciales RTSP, nombre, stream o función de una cámara y reinicia su flujo."""
    body = request.get_json(silent=True) or request.form.to_dict() or {}
    with get_db_context() as session:
        cam = session.get(Camara, camara_id)
        if not cam:
            return jsonify({"success": False, "error": "Cámara no encontrada"}), 404

        for campo in ("nombre", "ip_camara", "usuario_rtsp", "password_rtsp", "tipo_stream", "ubicacion_zona", "funcion"):
            if campo in body and body[campo] is not None and str(body[campo]).strip():
                setattr(cam, campo, str(body[campo]).strip())
        if "puerto" in body and body["puerto"] is not None and str(body["puerto"]).strip():
            cam.puerto = int(body["puerto"])
        if "activa" in body:
            cam.activa = bool(body["activa"])

        session.flush()
        cam_dict = cam.to_dict()

    st = _reiniciar_stream_camara(camara_id)
    if st is not None:
        st.wait_until_ready(timeout=4.0)
    return jsonify({"success": True, "data": cam_dict, "message": "Cámara actualizada y flujo reiniciado"}), 200


@api_bp.route("/camaras/stream/<int:camara_id>", methods=["GET"])
def stream_camara(camara_id: int):
    """Transmite el flujo de video en vivo (Multipart JPEG) con reconocimiento facial."""
    camara = obtener_camara_cacheada(camara_id)
    if not camara:
        return jsonify({"success": False, "error": "Cámara no encontrada"}), 404

    if not camara.activa:
        return jsonify({"success": False, "error": "La cámara está desactivada"}), 400

    cam_id = camara.id
    cam_nombre = str(camara.nombre)
    cam_funcion = str(camara.funcion)
    stream = get_or_create_stream(camara)

    mode = request.args.get("mode", "").lower().strip() or None

    return Response(
        generate_mjpeg_stream(stream, cam_id, cam_nombre, cam_funcion, force_mode=mode),
        mimetype="multipart/x-mixed-replace; boundary=frame"
    )


_snapshot_cache: Dict[tuple, tuple] = {}
_snapshot_cache_lock = threading.Lock()


@api_bp.route("/camaras/<int:camara_id>/snapshot", methods=["GET"])
def snapshot_camara(camara_id: int):
    """Obtiene un fotograma JPEG congelado de la cámara especificada."""
    camara = obtener_camara_cacheada(camara_id)
    if not camara:
        return jsonify({"success": False, "error": "Cámara no encontrada"}), 404

    encuadre_solicitado = request.args.get("encuadre", "").lower() in ("true", "1", "yes") or \
                          request.args.get("crop_face", "").lower() in ("true", "1", "yes")
    raw_solicitado = request.args.get("raw", "").lower() in ("true", "1", "yes")
    want_b64 = request.args.get("format") == "base64"

    cache_key = (camara_id, encuadre_solicitado, raw_solicitado)
    if not encuadre_solicitado:
        with _snapshot_cache_lock:
            cached = _snapshot_cache.get(cache_key)
            if cached and (time.time() - cached[0]) < 0.25:
                jpg_bytes = cached[1]
                if want_b64:
                    b64_str = base64.b64encode(jpg_bytes).decode("utf-8")
                    return jsonify({"success": True, "base64": f"data:image/jpeg;base64,{b64_str}"}), 200
                return Response(jpg_bytes, mimetype="image/jpeg")

    stream = get_or_create_stream(camara)
    if not stream.is_connected:
        stream.wait_until_ready(timeout=6.0)

    ret, frame = stream.read()
    if not ret or frame is None:
        for _ in range(5):
            time.sleep(0.3)
            ret, frame = stream.read()
            if ret and frame is not None:
                break

    if not ret or frame is None:
        return jsonify({"success": False, "error": "No se pudo capturar fotograma de la cámara"}), 503

    if encuadre_solicitado:
        ok_enc, crop_face, info_enc = face_engine.encuadrar_rostro(
            frame,
            margen=0.55,
            target_size=(480, 480),
            min_conf=0.32,
            dibujar_reticula=False
        )
        if ok_enc and crop_face is not None:
            frame = crop_face
    else:
        if not raw_solicitado:
            display_frame = frame.copy()
            from vision.aforo_tracker import aforo_manager
            display_frame, personas_activas = aforo_manager.procesar_fotograma_camara(
                camara_id=camara.id,
                frame=display_frame,
                dibujar_hud=True,
                camara_nombre=camara.nombre
            )
            if str(camara.funcion).strip().upper() == "SUPERVISION_LABORATORIO":
                display_frame, _ = aruco_zones_engine.procesar_cuadro(display_frame, cam_id=camara.id)
            frame = display_frame

    success, buffer = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
    if not success:
        return jsonify({"success": False, "error": "Error codificando imagen"}), 500

    jpg_bytes = buffer.tobytes()
    if not encuadre_solicitado:
        with _snapshot_cache_lock:
            _snapshot_cache[cache_key] = (time.time(), jpg_bytes)

    if want_b64:
        b64_str = base64.b64encode(jpg_bytes).decode("utf-8")
        return jsonify({
            "success": True,
            "base64": f"data:image/jpeg;base64,{b64_str}"
        }), 200

    return Response(jpg_bytes, mimetype="image/jpeg")


@api_bp.route("/camaras/<int:camara_id>/auto_centrar_ptz", methods=["POST"])
def auto_centrar_ptz(camara_id: int):
    """
    Control de lazo cerrado para búsqueda, seguimiento y centrado facial activo con los motores PTZ.
    Si la cámara está orientada hacia abajo (mesa/suelo), la eleva autónomamente
    hasta encontrar el rostro y lo centra en el encuadre.
    """
    camara = obtener_camara_cacheada(camara_id)
    if not camara:
        return jsonify({"success": False, "error": "Cámara no encontrada"}), 404

    ip = str(camara.ip_camara)
    user = str(camara.usuario_rtsp)
    pwd = str(camara.password_rtsp)
    cam_nombre = str(camara.nombre)
    stream = get_or_create_stream(camara)

    def _read_frame():
        return stream.read()

    resultado = ptz_tracker.buscar_y_encuadrar_rostro(
        ip=ip,
        port=2020,
        user=user,
        pwd=pwd,
        get_frame_fn=_read_frame,
        max_pasos=6
    )

    return jsonify({
        "success": resultado.get("success", False),
        "centrado": resultado.get("centrado", False),
        "pasos": resultado.get("pasos", 0),
        "movimientos": resultado.get("movimientos", []),
        "message": f"{resultado.get('message', '')}",
        "coords": resultado.get("coords")
    }), (200 if resultado.get("success") else 422)


@api_bp.route("/camaras/<int:camara_id>/reconnect", methods=["POST"])
def reconnect_camara(camara_id: int):
    """Fuerza la reconexión inmediata del flujo RTSP de la cámara."""
    camara = obtener_camara_cacheada(camara_id)
    if not camara:
        return jsonify({"success": False, "error": "Cámara no encontrada"}), 404
    cam_nombre = str(camara.nombre)

    stream = _reiniciar_stream_camara(camara_id)
    status = {}
    if stream is not None:
        stream.wait_until_ready(timeout=6.0)
        status = stream.get_status()

    return jsonify({
        "success": True,
        "message": f"Flujo reconectado exitosamente para {cam_nombre}",
        "status": status
    }), 200


@api_bp.route("/camaras/<int:camara_id>/control_ptz", methods=["POST"])
def control_ptz(camara_id: int):
    """Envía comandos de movimiento PTZ reales (izquierda, derecha, arriba, abajo, reset) a la cámara Tapo."""
    body = request.get_json(silent=True) or request.form.to_dict()
    accion = body.get("action", "").lower().strip() if body else ""

    if accion not in ["left", "right", "up", "down", "reset", "izquierda", "derecha", "arriba", "abajo", "centrar", "home"]:
        return jsonify({"success": False, "error": "Acción PTZ no soportada. Use left, right, up, down o reset."}), 400

    camara = obtener_camara_cacheada(camara_id)
    if not camara:
        return jsonify({"success": False, "error": "Cámara no encontrada"}), 404

    ip = str(camara.ip_camara)
    user = str(camara.usuario_rtsp)
    pwd = str(camara.password_rtsp)
    cam_nombre = str(camara.nombre)

    # Ejecutar movimiento real sobre el protocolo ONVIF Profile S (puerto 2020)
    ok, mensaje = tapo_ptz.execute_ptz(ip=ip, port=2020, username=user, password=pwd, action=accion)

    return jsonify({
        "success": ok,
        "message": f"PTZ {accion} ({cam_nombre}): {mensaje}",
        "action": accion
    }), (200 if ok else 500)


@api_bp.route("/camaras/<int:camara_id>/toggle", methods=["PUT"])
def toggle_camara(camara_id: int):
    """Activa o desactiva una cámara."""
    with get_db_context() as session:
        camara = session.get(Camara, camara_id)
        if not camara:
            return jsonify({"success": False, "error": "Cámara no encontrada"}), 404

        camara.activa = not camara.activa
        session.flush()
        activa_ahora = bool(camara.activa)
        cam_dict = camara.to_dict()

    _reiniciar_stream_camara(camara_id, detener_solamente=not activa_ahora)

    return jsonify({
        "success": True,
        "data": cam_dict,
        "message": f"Cámara {'activada' if activa_ahora else 'desactivada'}"
    }), 200


@api_bp.route("/camaras/<int:camara_id>", methods=["DELETE"])
def delete_camara(camara_id: int):
    """Elimina una cámara registrada."""
    with get_db_context() as session:
        camara = session.get(Camara, camara_id)
        if not camara:
            return jsonify({"success": False, "error": "Cámara no encontrada"}), 404

        session.delete(camara)

    _reiniciar_stream_camara(camara_id, detener_solamente=True)
    return jsonify({"success": True, "message": "Cámara eliminada"}), 200


@api_bp.route("/camaras/red_info", methods=["GET"])
def get_camaras_red_info():
    """
    Retorna la información de red del host: IP local activa,
    subredes detectadas y resultados del último escaneo.
    """
    subredes = camera_discovery.obtener_subredes_candidatas()
    ips = camera_discovery.obtener_ips_locales()
    return jsonify({
        "success": True,
        "ips_locales": ips,
        "subredes": subredes,
        "ultima_deteccion": camera_discovery.ultima_deteccion,
        "ultimo_escaneo_ts": camera_discovery.ultimo_escaneo_ts
    }), 200


@api_bp.route("/camaras/escanear_red", methods=["POST"])
def escanear_red_camaras():
    """
    Ejecuta el escaneo de red en demanda en la subred local actual
    (vía WS-Discovery ONVIF multicast + barrido rápido TCP en puertos 554 y 2020).
    """
    resultado = camera_discovery.escanear_red_completa()
    return jsonify(resultado), 200


@api_bp.route("/camaras/auto_sincronizar", methods=["POST"])
def auto_sincronizar_camaras():
    """
    Comprueba si las cámaras registradas responden. Si alguna cambió de IP
    por cambio de subred Wi-Fi/Hotspot, escanea la nueva red y actualiza
    automáticamente su IP en la base de datos y reconecta los streams activos.
    """
    res = camera_discovery.auto_actualizar_camaras_bd()
    if res.get("success") and res.get("actualizaciones"):
        invalidar_cache_camaras()
        for act in res["actualizaciones"]:
            st = _reiniciar_stream_camara(act["id"])
            if st is not None:
                st.wait_until_ready(timeout=4.0)

    return jsonify(res), 200


@api_bp.route("/camaras/<int:camara_id>/asignar_ip", methods=["POST"])
def asignar_ip_camara(camara_id: int):
    """
    Actualiza manualmente la IP de una cámara específica con una IP descubierta
    y refresca inmediatamente el stream activo.
    """
    body = request.get_json(silent=True) or request.form.to_dict() or {}
    nueva_ip = body.get("ip_camara", "").strip()
    if not nueva_ip:
        return jsonify({"success": False, "error": "Debe proporcionar una dirección IP válida"}), 400

    with get_db_context() as session:
        cam = session.get(Camara, camara_id)
        if not cam:
            return jsonify({"success": False, "error": "Cámara no encontrada"}), 404

        ip_anterior = cam.ip_camara
        cam.ip_camara = nueva_ip
        session.flush()
        cam_dict = cam.to_dict()

    st = _reiniciar_stream_camara(camara_id)
    if st is not None:
        st.wait_until_ready(timeout=4.0)

    return jsonify({
        "success": True,
        "message": f"IP de la cámara #{camara_id} actualizada de {ip_anterior} a {nueva_ip}",
        "data": cam_dict
    }), 200


# =============================================================================
# 2. ENDPOINTS DE AUTENTICACIÓN, BIOMETRÍA Y USUARIOS
# =============================================================================

@api_bp.route("/auth/login", methods=["POST"])
def auth_login():
    """
    Autenticación institucional de personal, docentes y alumnos de Agronomía.
    Permite ingreso mediante matrícula institucional o correo electrónico.
    Distingue el nivel de acceso (acceso total para Docente/Admin vs. acceso a laboratorio y credencial para Alumno).
    """
    body = request.get_json(silent=True) or request.form.to_dict() or {}
    identificador = (body.get("identificador") or body.get("matricula") or body.get("correo") or "").strip()
    password = (body.get("password") or "").strip()

    if not identificador:
        return jsonify({
            "success": False,
            "error": "Debe proporcionar una matrícula o correo electrónico institucional."
        }), 400

    with get_db_context() as session:
        usuario = session.query(Usuario).filter(
            or_(
                func.lower(Usuario.matricula) == identificador.lower(),
                func.lower(Usuario.correo) == identificador.lower()
            )
        ).first()

        if not usuario:
            return jsonify({
                "success": False,
                "error": f"Credenciales no válidas. No se encontró el usuario '{identificador}'."
            }), 404

        if not usuario.activo:
            return jsonify({
                "success": False,
                "error": "La cuenta del usuario se encuentra inactiva o suspendida en el sistema."
            }), 403

        if usuario.password_hash:
            if not password:
                return jsonify({
                    "success": False,
                    "error": "Debe ingresar su contraseña o PIN de acceso."
                }), 401
            if not check_password_hash(usuario.password_hash, password):
                return jsonify({
                    "success": False,
                    "error": "Contraseña incorrecta. Verifique sus credenciales."
                }), 401

        rol_nombre = usuario.rol.nombre if usuario.rol else "Alumno Agronomía"
        rol_lower = rol_nombre.lower()
        es_alumno = (usuario.id_rol == 3 or "alumno" in rol_lower)
        es_docente = (usuario.id_rol == 2 or "docente" in rol_lower)
        es_admin = (usuario.id_rol == 1 or "admin" in rol_lower or "developer" in rol_lower)
        tiene_acceso_total = not es_alumno

        user_data = usuario.to_dict()
        user_data["es_alumno"] = es_alumno
        user_data["es_docente"] = es_docente
        user_data["es_admin"] = es_admin
        user_data["tiene_acceso_total"] = tiene_acceso_total

        # Registrar ingreso exitoso en bitácora de auditoría
        try:
            registrar_evento_bitacora(
                user_id=usuario.id,
                cam_id=1,
                tipo=f"LOGIN_APP_{'ALUMNO' if es_alumno else 'ADMIN'}",
                confianza=1.0
            )
        except Exception as e:
            print(f"[!] Error registrando bitácora de login: {e}")

        return jsonify({
            "success": True,
            "message": f"Acceso concedido. Bienvenido {usuario.nombre_completo}",
            "data": user_data
        }), 200


@api_bp.route("/usuarios", methods=["GET"])
def get_usuarios():
    """Listar personal del laboratorio con su rol y estado biométrico."""
    with get_db_context() as session:
        usuarios = session.query(Usuario).order_by(Usuario.id.asc()).all()
        data = [u.to_dict() for u in usuarios]
        return jsonify({"success": True, "data": data}), 200


def _decodificar_lista_base64(fotos_b64: list):
    """Decodifica una lista de imágenes Base64 a (frames_bgr, primary_bytes)."""
    frames = []
    primary = None
    for b64 in fotos_b64:
        if isinstance(b64, str):
            try:
                encoded = b64.split(",", 1)[1] if "," in b64 else b64
                buf = base64.b64decode(encoded)
                nparr = np.frombuffer(buf, np.uint8)
                fr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
                if fr is not None and fr.size > 0:
                    frames.append(fr)
                    if primary is None:
                        primary = buf
            except Exception as ex:
                print(f"[!] Error decodificando fotograma de ráfaga: {ex}")
    return frames, primary


@api_bp.route("/auth/registro-alumno", methods=["POST"])
def auth_registro_alumno():
    """
    Auto-registro exclusivo para Alumnos de Agronomía desde la pantalla de Login.
    Fuerza id_rol = 3 (Alumno) y extrae sus vectores biométricos faciales para acceso al laboratorio.
    """
    return registrar_usuario(forzar_rol_alumno=True)


@api_bp.route("/usuarios/registrar", methods=["POST"])
@api_bp.route("/usuarios", methods=["POST"])
def registrar_usuario(forzar_rol_alumno: bool = False):
    """
    Registra una persona procesando su biometría facial multi-ángulo con FaceBiometricEngine.
    Acepta:
    1. Lista de fotos en Base64 ('fotos_base64': ['data:image...', ...]) para ráfaga guiada.
    2. Base64 capturado individual ('foto_base64').
    3. Archivo subido ('foto' en multipart).
    4. Captura directa desde stream de cámara activa ('capturar_de_camara_id').
    """
    # 1. Extracción de metadatos básicos
    if request.is_json:
        data = request.get_json() or {}
        matricula = data.get("matricula", "").strip().upper()
        nombre_completo = data.get("nombre_completo", "").strip()
        correo = data.get("correo", "").strip().lower()
        password = (data.get("password") or "").strip()
        id_rol = data.get("id_rol")
        foto_base64 = data.get("foto_base64")
        fotos_base64 = data.get("fotos_base64")
        capturar_cam_id = data.get("capturar_de_camara_id")
        file_obj = None
    else:
        matricula = request.form.get("matricula", "").strip().upper()
        nombre_completo = request.form.get("nombre_completo", "").strip()
        correo = request.form.get("correo", "").strip().lower()
        password = (request.form.get("password") or "").strip()
        id_rol = request.form.get("id_rol")
        foto_base64 = request.form.get("foto_base64")
        fotos_base64_raw = request.form.get("fotos_base64")
        fotos_base64 = None
        if fotos_base64_raw:
            try:
                fotos_base64 = json.loads(fotos_base64_raw)
            except Exception:
                fotos_base64 = [fotos_base64_raw]
        capturar_cam_id = request.form.get("capturar_de_camara_id")
        file_obj = request.files.get("foto")

    if not matricula or not nombre_completo or not correo:
        return jsonify({
            "success": False,
            "error": "Matrícula, nombre completo y correo son requeridos."
        }), 400

    if forzar_rol_alumno:
        if not password or len(password) < 6:
            return jsonify({
                "success": False,
                "error": "Debe crear una contraseña de al menos 6 caracteres para su cuenta."
            }), 400
    elif password and len(password) < 6:
        return jsonify({
            "success": False,
            "error": "La contraseña debe tener al menos 6 caracteres."
        }), 400

    password_hash = generate_password_hash(password) if password else None

    if forzar_rol_alumno:
        with get_db_context() as s_rol:
            r_alumno = s_rol.query(Rol).filter(func.lower(Rol.nombre).like("%alumno%")).first()
            id_rol = r_alumno.id if r_alumno else 3
    else:
        if not id_rol:
            return jsonify({"success": False, "error": "El rol es requerido para el registro."}), 400
        try:
            id_rol = int(id_rol)
        except ValueError:
            return jsonify({"success": False, "error": "ID de rol inválido"}), 400

    # 2. Adquisición de fotogramas para procesamiento biométrico multi-vectorial
    frames_list = []
    primary_bytes = None

    # Opción A: Lista de fotos Base64 (Ráfaga guiada multi-ángulo)
    if fotos_base64 and isinstance(fotos_base64, list):
        frames_list, primary_bytes = _decodificar_lista_base64(fotos_base64)

    # Opción B: Foto individual Base64
    elif foto_base64 and "," in foto_base64:
        try:
            _, encoded = foto_base64.split(",", 1)
            primary_bytes = base64.b64decode(encoded)
            nparr = np.frombuffer(primary_bytes, np.uint8)
            fr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            if fr is not None:
                frames_list.append(fr)
        except Exception as e:
            return jsonify({"success": False, "error": f"Error decodificando foto base64: {e}"}), 400

    # Opción C: Captura directa desde stream RTSP activo
    elif capturar_cam_id:
        try:
            cam_id_int = int(capturar_cam_id)
            with get_db_context() as s:
                cam = s.get(Camara, cam_id_int)
                if cam:
                    st = get_or_create_stream(cam)
                    if not st.is_connected:
                        st.wait_until_ready(timeout=3.5)
                    ret, fr = st.read()
                    if ret and fr is not None:
                        frames_list.append(fr)
                        ok_enc, buf = cv2.imencode(".jpg", fr, [int(cv2.IMWRITE_JPEG_QUALITY), 92])
                        if ok_enc:
                            primary_bytes = buf.tobytes()
        except Exception as ex:
            print(f"[!] Fallo capturando fotograma de cámara {capturar_cam_id}: {ex}")

    # Opción D: Archivo subido por formulario
    elif file_obj and file_obj.filename and allowed_file(file_obj.filename):
        primary_bytes = file_obj.read()
        nparr = np.frombuffer(primary_bytes, np.uint8)
        fr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if fr is not None:
            frames_list.append(fr)

    if not frames_list:
        return jsonify({
            "success": False,
            "error": "No se recibió ninguna fotografía válida para el registro biométrico."
        }), 400

    # 3. Procesamiento Biométrico Multi-Vectorial con FaceBiometricEngine
    if len(frames_list) > 1:
        ok_rostro, vectores_lista, recortes, err_rostro = face_engine.registrar_rostros_multiples(frames_list)
    else:
        ok_rostro, vec_1, crop_1, err_1 = face_engine.registrar_rostro(frames_list[0])
        if ok_rostro and vec_1:
            vectores_lista = [vec_1]
            recortes = [crop_1]
            err_rostro = []
        else:
            ok_rostro = False
            vectores_lista = []
            recortes = []
            err_rostro = [err_1 or "Rostro no detectado"]

    if not ok_rostro or len(vectores_lista) == 0:
        return jsonify({
            "success": False,
            "requiere_reescaneo": True,
            "error": f"Fallo en la biometría: {err_rostro[0] if err_rostro else 'Rostro no detectado por YuNet.'}"
        }), 422

    # Guardar imagen representativa en disco (priorizando el encuadre centrado del rostro)
    safe_mat = secure_filename(matricula)
    filename = f"user_{safe_mat}_{int(time.time())}.jpg"
    file_path = UPLOAD_FOLDER / filename
    if recortes and len(recortes) > 0 and recortes[0] is not None:
        cv2.imwrite(str(file_path), recortes[0])
    elif primary_bytes:
        with open(file_path, "wb") as f:
            f.write(primary_bytes)

    foto_path_guardado = str(file_path.resolve())
    foto_referencia_url = f"/static/uploads/{filename}"
    vector_json = json.dumps(vectores_lista)

    # 4. Guardar en Base de Datos PostgreSQL
    with get_db_context() as session:
        rol = session.get(Rol, id_rol)
        if not rol:
            return jsonify({"success": False, "error": "El rol especificado no existe."}), 404

        if session.query(Usuario).filter_by(matricula=matricula).first():
            return jsonify({"success": False, "error": f"La matrícula '{matricula}' ya está registrada."}), 409

        if session.query(Usuario).filter_by(correo=correo).first():
            return jsonify({"success": False, "error": f"El correo '{correo}' ya está registrado."}), 409

        nuevo_usuario = Usuario(
            matricula=matricula,
            nombre_completo=nombre_completo,
            correo=correo,
            id_rol=id_rol,
            foto_referencia_url=foto_referencia_url,
            foto_path=foto_path_guardado,
            vector_facial=vector_json,
            password_hash=password_hash,
            activo=True
        )
        session.add(nuevo_usuario)
        session.flush()
        if nuevo_usuario.id_rol and not nuevo_usuario.rol:
            nuevo_usuario.rol = rol
        u_dict = nuevo_usuario.to_dict()

    # 5. Sincronizar en memoria para reconocimiento inmediato
    sincronizar_rostros_en_memoria()

    # 6. Emisión de audio de confirmación en la estación
    speaker_engine.hablar(f"Registro completado. Bienvenido {nombre_completo}")

    return jsonify({
        "success": True,
        "data": u_dict,
        "total_vectores": len(vectores_lista),
        "message": f"Usuario registrado exitosamente con {len(vectores_lista)} ángulos biométricos."
    }), 201


@api_bp.route("/biometria/validar_rafaga", methods=["POST"])
def validar_rafaga_biometrica():
    """
    Valida en tiempo real una ráfaga de captura por posición usando YuNet.
    Si YuNet rechaza o pierde la detección, indica a la app móvil que repita el escaneo.
    """
    data = request.get_json(silent=True) or {}
    fotos_b64 = data.get("fotos_base64") or []
    paso = int(data.get("paso", 1))
    min_req = data.get("min_detectadas")

    if not isinstance(fotos_b64, list) or len(fotos_b64) == 0:
        return jsonify({
            "success": True,
            "valido": False,
            "detectadas": 0,
            "total": 0,
            "requeridas": 1,
            "requiere_reescaneo": True,
            "mensaje": "No se recibieron imágenes en la ráfaga. Repite el escaneo."
        }), 200

    frames, _ = _decodificar_lista_base64(fotos_b64)
    res = face_engine.validar_rafaga_yunet(
        frames,
        paso=paso,
        min_detectadas=int(min_req) if min_req is not None else None
    )
    return jsonify({"success": True, **res}), 200


@api_bp.route("/biometria/analizar_posicion", methods=["POST"])
def analizar_posicion():
    """
    Analiza en tiempo real si el rostro está bien encuadrado, muy lejos o muy cerca,
    proveyendo retroalimentación visual y de audio para guiar el registro.
    """
    data = request.get_json(silent=True) or request.form.to_dict() or {}
    foto_b64 = data.get("foto_base64")
    cam_id = data.get("camara_id")

    frame = None
    if foto_b64 and "," in foto_b64:
        try:
            _, encoded = foto_b64.split(",", 1)
            buf = base64.b64decode(encoded)
            nparr = np.frombuffer(buf, np.uint8)
            frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        except Exception:
            pass
    elif cam_id:
        try:
            cam_id_int = int(cam_id)
            with get_db_context() as s:
                cam = s.get(Camara, cam_id_int)
                if cam:
                    st = get_or_create_stream(cam)
                    ret, fr = st.read()
                    if ret and fr is not None:
                        frame = fr
        except Exception:
            pass

    if frame is None:
        return jsonify({
            "success": True,
            "data": {"detectado": False, "calidad": "sin_rostro", "mensaje": "Colócate frente a la cámara"}
        }), 200

    analisis = face_engine.analizar_posicion_rostro(frame)
    return jsonify({"success": True, "data": analisis}), 200


@api_bp.route("/acceso/emitir_voz", methods=["POST"])
def emitir_voz():
    """Emite un mensaje de voz en el altavoz del laboratorio / estación."""
    data = request.get_json(silent=True) or request.form.to_dict() or {}
    mensaje = data.get("mensaje", "").strip()
    if not mensaje:
        return jsonify({"success": False, "error": "Mensaje requerido"}), 400

    hablado = speaker_engine.hablar(mensaje, cooldown_sec=1.5)
    return jsonify({"success": True, "hablado": hablado, "mensaje": mensaje}), 200


@api_bp.route("/usuarios/<int:usuario_id>/toggle", methods=["PUT"])
def toggle_usuario(usuario_id: int):
    """Activa o suspende el acceso a un usuario."""
    from sqlalchemy.orm import joinedload
    with get_db_context() as session:
        usuario = session.query(Usuario).options(joinedload(Usuario.rol)).filter(Usuario.id == usuario_id).first()
        if not usuario:
            return jsonify({"success": False, "error": "Usuario no encontrado"}), 404

        usuario.activo = not usuario.activo
        session.flush()
        u_dict = usuario.to_dict()
        nuevo_estado = usuario.activo

    sincronizar_rostros_en_memoria()
    return jsonify({
        "success": True,
        "data": u_dict,
        "message": f"Usuario {'activado' if nuevo_estado else 'suspendido'}"
    }), 200


@api_bp.route("/usuarios/<int:usuario_id>", methods=["GET"])
def get_usuario(usuario_id: int):
    """Obtiene los detalles de un usuario específico para su visualización o edición."""
    from sqlalchemy.orm import joinedload
    with get_db_context() as session:
        usuario = session.query(Usuario).options(joinedload(Usuario.rol)).filter(Usuario.id == usuario_id).first()
        if not usuario:
            return jsonify({"success": False, "error": "Usuario no encontrado"}), 404
        u_dict = usuario.to_dict()
    return jsonify({"success": True, "data": u_dict}), 200


@api_bp.route("/usuarios/<int:usuario_id>", methods=["PUT"])
def update_usuario(usuario_id: int):
    """Actualiza datos de un usuario y opcionalmente su biometría facial."""
    from sqlalchemy.orm import joinedload
    if request.is_json:
        data = request.get_json(silent=True) or {}
        nombre_completo = data.get("nombre_completo", "").strip()
        matricula = data.get("matricula", "").strip().upper()
        correo = data.get("correo", "").strip().lower()
        password = (data.get("password") or "").strip()
        id_rol = data.get("id_rol")
        activo = data.get("activo")
        foto_base64 = data.get("foto_base64")
        fotos_base64 = data.get("fotos_base64")
    else:
        nombre_completo = request.form.get("nombre_completo", "").strip()
        matricula = request.form.get("matricula", "").strip().upper()
        correo = request.form.get("correo", "").strip().lower()
        password = (request.form.get("password") or "").strip()
        id_rol = request.form.get("id_rol")
        activo = request.form.get("activo")
        foto_base64 = request.form.get("foto_base64")
        fotos_base64 = request.form.get("fotos_base64")

    with get_db_context() as session:
        usuario = session.query(Usuario).options(joinedload(Usuario.rol)).filter(Usuario.id == usuario_id).first()
        if not usuario:
            return jsonify({"success": False, "error": "Usuario no encontrado"}), 404

        if matricula and matricula != usuario.matricula:
            if session.query(Usuario).filter(Usuario.matricula == matricula, Usuario.id != usuario_id).first():
                return jsonify({"success": False, "error": f"La matrícula '{matricula}' ya está asignada a otro usuario."}), 409
            usuario.matricula = matricula

        if correo and correo != usuario.correo:
            if session.query(Usuario).filter(Usuario.correo == correo, Usuario.id != usuario_id).first():
                return jsonify({"success": False, "error": f"El correo '{correo}' ya está registrado con otro usuario."}), 409
            usuario.correo = correo

        if nombre_completo:
            usuario.nombre_completo = nombre_completo

        if password:
            if len(password) < 6:
                return jsonify({
                    "success": False,
                    "error": "La nueva contraseña debe tener al menos 6 caracteres."
                }), 400
            usuario.password_hash = generate_password_hash(password)

        if id_rol:
            try:
                id_rol_int = int(id_rol)
                rol = session.get(Rol, id_rol_int)
                if rol:
                    usuario.id_rol = id_rol_int
            except ValueError:
                pass

        if activo is not None:
            if isinstance(activo, str):
                usuario.activo = activo.lower() in ["true", "1", "t", "si"]
            else:
                usuario.activo = bool(activo)

        # Si se suministraron nuevas imágenes para re-entrenar el vector biométrico
        nuevas_fotos = []
        if fotos_base64 and isinstance(fotos_base64, list):
            nuevas_fotos, _ = _decodificar_lista_base64(fotos_base64)
        elif foto_base64 and isinstance(foto_base64, str):
            nuevas_fotos, _ = _decodificar_lista_base64([foto_base64])

        if nuevas_fotos:
            if len(nuevas_fotos) > 1:
                ok, vecs, crops, err_list = face_engine.registrar_rostros_multiples(nuevas_fotos)
            else:
                ok, v1, c1, err_1 = face_engine.registrar_rostro(nuevas_fotos[0])
                ok, vecs, crops = ok, [v1] if ok and v1 else [], [c1] if ok and c1 else []
                err_list = [err_1] if err_1 else []

            if not ok or not vecs:
                session.rollback()
                return jsonify({
                    "success": False,
                    "requiere_reescaneo": True,
                    "error": err_list[0] if err_list else "YuNet perdió la detección facial. Repite el escaneo."
                }), 422

            usuario.vector_facial = json.dumps(vecs)
            filename = f"user_{secure_filename(usuario.matricula)}_{int(time.time())}.jpg"
            file_path = UPLOAD_FOLDER / filename
            if crops and len(crops) > 0:
                cv2.imwrite(str(file_path), crops[0])
                usuario.foto_path = str(file_path.resolve())
                usuario.foto_referencia_url = f"/static/uploads/{filename}"

        session.flush()
        u_dict = usuario.to_dict()

    sincronizar_rostros_en_memoria()
    return jsonify({
        "success": True,
        "data": u_dict,
        "message": f"Datos de '{u_dict['nombre_completo']}' actualizados correctamente."
    }), 200


@api_bp.route("/usuarios/<int:usuario_id>", methods=["DELETE"])
def delete_usuario(usuario_id: int):
    """Eliminar un usuario del sistema y desvincular sus registros en bitácora."""
    with get_db_context() as session:
        usuario = session.get(Usuario, usuario_id)
        if not usuario:
            return jsonify({"success": False, "error": "Usuario no encontrado"}), 404

        nombre = usuario.nombre_completo
        
        # Desvincular de bitácora para respetar integridad relacional
        session.query(BitacoraAcceso).filter_by(id_usuario=usuario_id).update({"id_usuario": None})

        # Eliminar archivo físico de foto si existe
        if usuario.foto_path and os.path.exists(usuario.foto_path):
            try:
                os.remove(usuario.foto_path)
            except Exception:
                pass

        session.delete(usuario)

    sincronizar_rostros_en_memoria()
    return jsonify({"success": True, "message": f"Usuario '{nombre}' eliminado correctamente."}), 200


# =============================================================================
# 3. ENDPOINTS DE ACCESO BIOMÉTRICO Y BITÁCORA
# =============================================================================

@api_bp.route("/acceso/ultimo_reconocimiento", methods=["GET"])
def get_ultimo_reconocimiento():
    """
    Endpoint consultado por polling o eventos para saber si una cámara de ACCESO_PUERTA
    acaba de validar o rechazar a una persona.
    """
    with ultimo_reconocimiento_lock:
        if ultimo_reconocimiento is None:
            return jsonify({"success": True, "reconocimiento": None}), 200

        # Expiración tras 6 segundos para evitar repetir el mismo saludo
        ahora = time.time()
        if ahora - ultimo_reconocimiento.get("epoch", 0.0) > 6.0:
            return jsonify({"success": True, "reconocimiento": None}), 200

        return jsonify({"success": True, "reconocimiento": ultimo_reconocimiento}), 200


@api_bp.route("/acceso/bitacora", methods=["GET"])
def get_bitacora():
    """Retorna los últimos 20 eventos de la bitácora de accesos."""
    with get_db_context() as session:
        logs = session.query(BitacoraAcceso).order_by(BitacoraAcceso.id.desc()).limit(20).all()
        data = [l.to_dict() for l in logs]
        return jsonify({"success": True, "data": data}), 200


def obtener_docente_responsable_actual() -> Optional[Dict[str, Any]]:
    """
    Retorna el docente o laboratorista responsable activo en el laboratorio:
    1. Si hubo un reconocimiento biométrico reciente (< 20 min) de un Docente/Laboratorista.
    2. Si no, busca en la BitacoraAcceso el último evento 'ENTRADA' donde el usuario tenga rol Docente o Laboratorista.
    3. Si no hay registros hoy, retorna el primer Docente activo del sistema como fallback sugerido.
    """
    now = time.time()
    global ultimo_reconocimiento
    with ultimo_reconocimiento_lock:
        if ultimo_reconocimiento:
            u_rol = (ultimo_reconocimiento.get("rol") or "").lower()
            if any(r in u_rol for r in ("docente", "profesor", "laboratorista", "investigador", "admin")):
                if (now - ultimo_reconocimiento.get("epoch", 0.0)) < 1200:
                    return {
                        "id": ultimo_reconocimiento.get("id_usuario"),
                        "nombre_completo": ultimo_reconocimiento.get("nombre"),
                        "rol": ultimo_reconocimiento.get("rol"),
                        "origen": "RECONOCIMIENTO_BIOMETRICO_ACTIVO",
                        "confianza": ultimo_reconocimiento.get("confianza"),
                        "hora_deteccion": ultimo_reconocimiento.get("timestamp")
                    }

    with get_db_context() as session:
        log = (
            session.query(BitacoraAcceso)
            .join(Usuario, BitacoraAcceso.id_usuario == Usuario.id)
            .join(Rol, Usuario.id_rol == Rol.id)
            .filter(
                BitacoraAcceso.tipo_evento == "ENTRADA",
                or_(
                    func.lower(Rol.nombre).like("%docente%"),
                    func.lower(Rol.nombre).like("%laboratorista%"),
                    func.lower(Rol.nombre).like("%profesor%"),
                    func.lower(Rol.nombre).like("%investigador%"),
                    func.lower(Rol.nombre).like("%admin%")
                )
            )
            .order_by(BitacoraAcceso.fecha_hora.desc())
            .first()
        )
        if log and log.usuario:
            return {
                "id": log.usuario.id,
                "nombre_completo": log.usuario.nombre_completo,
                "matricula": log.usuario.matricula,
                "rol": log.usuario.rol.nombre if log.usuario.rol else "Docente",
                "origen": "BITACORA_ACCESO_RECIENTE",
                "hora_deteccion": log.fecha_hora.strftime("%H:%M:%S") if log.fecha_hora else None
            }

        primer_docente = (
            session.query(Usuario)
            .join(Rol, Usuario.id_rol == Rol.id)
            .filter(
                Usuario.activo == True,
                or_(
                    func.lower(Rol.nombre).like("%docente%"),
                    func.lower(Rol.nombre).like("%laboratorista%"),
                    func.lower(Rol.nombre).like("%profesor%")
                )
            )
            .first()
        )
        if primer_docente:
            return {
                "id": primer_docente.id,
                "nombre_completo": primer_docente.nombre_completo,
                "matricula": primer_docente.matricula,
                "rol": primer_docente.rol.nombre if primer_docente.rol else "Docente",
                "origen": "CATALOGO_DOCENTES_ACTIVOS",
                "hora_deteccion": None
            }

    return None


@api_bp.route("/acceso/docente_activo", methods=["GET"])
def get_docente_activo():
    """
    Retorna el docente o laboratorista responsable activo detectado en el laboratorio
    para asociarlo automáticamente al uso de insumos en prácticas.
    """
    docente = obtener_docente_responsable_actual()
    if docente:
        return jsonify({"success": True, "docente": docente}), 200
    return jsonify({
        "success": False,
        "message": "No se detectó ningún docente activo en el laboratorio",
        "docente": None
    }), 200



# =============================================================================
# 4. ENDPOINTS DE ROLES Y PERMISOS
# =============================================================================

@api_bp.route("/roles", methods=["GET"])
def get_roles():
    """Listar roles y permisos configurados por zona."""
    with get_db_context() as session:
        roles = session.query(Rol).order_by(Rol.id.asc()).all()
        data = [r.to_dict() for r in roles]
        return jsonify({"success": True, "data": data}), 200


@api_bp.route("/roles", methods=["POST"])
def create_rol():
    """Crear un nuevo rol con sus permisos por zona."""
    body = request.get_json(silent=True) or request.form.to_dict()
    if not body:
        return jsonify({"success": False, "error": "Cuerpo de solicitud vacío"}), 400

    nombre = body.get("nombre", "").strip()
    if not nombre:
        return jsonify({"success": False, "error": "El nombre del rol es requerido"}), 400

    permiso_v = bool(body.get("permiso_zona_verde", True))
    permiso_a = bool(body.get("permiso_zona_amarilla", False))
    permiso_r = bool(body.get("permiso_zona_roja", False))

    with get_db_context() as session:
        existente = session.query(Rol).filter(Rol.nombre.ilike(nombre)).first()
        if existente:
            return jsonify({"success": False, "error": "Ya existe un rol con ese nombre"}), 409

        nuevo_rol = Rol(
            nombre=nombre,
            permiso_zona_verde=permiso_v,
            permiso_zona_amarilla=permiso_a,
            permiso_zona_roja=permiso_r
        )
        session.add(nuevo_rol)
        session.flush()
        rol_dict = nuevo_rol.to_dict()

    return jsonify({"success": True, "data": rol_dict, "message": "Rol creado exitosamente"}), 201


@api_bp.route("/roles/<int:rol_id>", methods=["PUT"])
def update_rol(rol_id: int):
    """Actualizar permisos por zona de un rol existente."""
    body = request.get_json(silent=True) or request.form.to_dict()
    if not body:
        return jsonify({"success": False, "error": "Datos inválidos"}), 400

    with get_db_context() as session:
        rol = session.get(Rol, rol_id)
        if not rol:
            return jsonify({"success": False, "error": "Rol no encontrado"}), 404

        if "nombre" in body and body["nombre"].strip():
            rol.nombre = body["nombre"].strip()
        if "permiso_zona_verde" in body:
            rol.permiso_zona_verde = bool(body["permiso_zona_verde"])
        if "permiso_zona_amarilla" in body:
            rol.permiso_zona_amarilla = bool(body["permiso_zona_amarilla"])
        if "permiso_zona_roja" in body:
            rol.permiso_zona_roja = bool(body["permiso_zona_roja"])

        session.flush()
        return jsonify({"success": True, "data": rol.to_dict(), "message": "Permisos actualizados"}), 200


# =============================================================================
# 5. ENDPOINTS DE SUPERVISIÓN ARUCO, ZONAS Y ALERTAS CRÍTICAS
# =============================================================================

@api_bp.route("/alertas/recientes", methods=["GET"])
def get_alertas_recientes():
    """
    Retorna las intrusiones e incidentes perimetrales en tiempo real
    para consumo de la interfaz web (vista Monitoreo en Vivo) y apps cliente.
    """
    limite = int(request.args.get("limite", 20))
    alertas = aruco_zones_engine.obtener_alertas_recientes(limite=limite)
    return jsonify({
        "success": True,
        "data": alertas,
        "total": len(alertas)
    }), 200


@api_bp.route("/alertas/simular", methods=["POST"])
def simular_alerta_intrusion():
    """
    Detona una alerta de intrusión en Zona Roja para demostración en vivo.
    Guarda evidencia forense JPG en backend/static/capturas/ y registra en PostgreSQL.
    """
    body = request.get_json(silent=True) or request.form.to_dict() or {}
    nombre_usuario = body.get("nombre_usuario", "Desconocido")
    cam_id = body.get("cam_id", "CAM_02_AREAS")

    alerta = aruco_zones_engine.simular_intrusion_zona_roja(
        id_usuario=None,
        nombre_usuario=nombre_usuario,
        cam_id=cam_id
    )

    return jsonify({
        "success": True,
        "message": "Intrusión crítica en Zona Roja registrada para demostración.",
        "data": alerta
    }), 201


@api_bp.route("/alertas/<int:alerta_id>/resolver", methods=["PUT", "POST"])
def resolver_alerta(alerta_id: int):
    """Marca un incidente de seguridad como atendido y resuelto."""
    with get_db_context() as session:
        alerta = session.get(AlertaSeguridad, alerta_id)
        if not alerta:
            return jsonify({"success": False, "error": "Alerta no encontrada"}), 404

        alerta.resuelta = True
        alerta.fecha_resolucion = datetime.now()
        session.flush()
        alerta_dict = alerta.to_dict()

    return jsonify({
        "success": True,
        "data": alerta_dict,
        "message": f"Alerta #{alerta_id} marcada como resuelta."
    }), 200


@api_bp.route("/zonas", methods=["GET"])
def get_zonas():
    """Listado del catálogo de zonas delimitadas por colorimetría ArUco."""
    with get_db_context() as session:
        zonas = session.query(Zona).order_by(Zona.id_zona.asc()).all()
        data = [z.to_dict() for z in zonas]
        return jsonify({"success": True, "data": data}), 200


@api_bp.route("/zonas/aruco_status", methods=["GET"])
def get_aruco_status():
    """Retorna el estado en vivo de las zonas activas y oclusiones en memoria."""
    zonas_activas = []
    with aruco_zones_engine._lock:
        now = time.time()
        for mid, z in aruco_zones_engine.zonas_cache.items():
            delta = now - z["last_seen"]
            zonas_activas.append({
                "marker_id": mid,
                "color": z["config"]["color_nombre"],
                "codigo_color": z["config"]["codigo_color"],
                "nombre_zona": z["config"]["nombre"],
                "es_critica": z["config"]["es_critica"],
                "last_seen_sec": round(delta, 1),
                "is_occluded": (delta > aruco_zones_engine.occlusion_timeout_sec)
            })

    return jsonify({
        "success": True,
        "zonas_en_memoria": zonas_activas,
        "total": len(zonas_activas)
    }), 200


@api_bp.route("/aruco/config", methods=["GET"])
def get_aruco_configs():
    """Lista todas las configuraciones personalizadas de marcadores ArUco (0..49)."""
    with get_db_context() as session:
        configs = session.query(ConfigAruco).order_by(ConfigAruco.marker_id.asc()).all()
        data = [c.to_dict() for c in configs]

    return jsonify({
        "success": True,
        "diccionario": "DICT_4X4_50",
        "data": data,
        "presets_zonas": [
            {"codigo": "Verde_Teoria", "nombre": "Zona Verde (Teoría)", "color_hex": "#10b981", "es_critica": False},
            {"codigo": "Amarilla_Suelos", "nombre": "Zona Amarilla (Suelos / pH)", "color_hex": "#f59e0b", "es_critica": False},
            {"codigo": "Roja_Microbiologia", "nombre": "Zona Roja (Microbiología Crítica)", "color_hex": "#ef4444", "es_critica": True},
            {"codigo": "Instrumental_Sensible", "nombre": "Instrumental / Reactivo", "color_hex": "#06b6d4", "es_critica": False},
            {"codigo": "Personalizada", "nombre": "Zona Personalizada", "color_hex": "#8b5cf6", "es_critica": False},
        ],
    }), 200


def _guardar_config_aruco_interna(marker_id: int, body: dict):
    """Helper compartido para crear o actualizar la configuración de un marcador ArUco."""
    if marker_id < 0 or marker_id >= 50:
        return jsonify({"success": False, "error": "marker_id debe estar entre 0 y 49 (DICT_4X4_50)"}), 400

    zona_codigo = str(body.get("zona_codigo") or "Verde_Teoria").strip()
    color_defaults = {
        "Verde_Teoria": "#10b981",
        "Amarilla_Suelos": "#f59e0b",
        "Roja_Microbiologia": "#ef4444",
        "Instrumental_Sensible": "#06b6d4",
        "Personalizada": "#8b5cf6",
    }
    color_hex = str(body.get("color_hex") or color_defaults.get(zona_codigo, "#10b981")).strip()
    if not color_hex.startswith("#"):
        color_hex = f"#{color_hex}"

    etiqueta = str(body.get("etiqueta") or f"Marcador #{marker_id}").strip()
    es_critica = bool(body.get("es_critica", zona_codigo == "Roja_Microbiologia"))
    medida_cm = max(1.5, min(40.0, float(body.get("medida_cm", 10.0))))
    escala_zona = max(1.2, min(12.0, float(body.get("escala_zona", 4.8))))
    factor_ancho = max(0.4, min(3.5, float(body.get("factor_ancho", 1.15))))
    factor_alto = max(0.4, min(3.5, float(body.get("factor_alto", 1.10))))
    activo = bool(body.get("activo", True))

    with get_db_context() as session:
        cfg = session.query(ConfigAruco).filter_by(marker_id=marker_id).first()
        creado = cfg is None
        if cfg is None:
            cfg = ConfigAruco(marker_id=marker_id)
            session.add(cfg)

        cfg.etiqueta = etiqueta
        cfg.zona_codigo = zona_codigo
        cfg.color_hex = color_hex
        cfg.es_critica = es_critica
        cfg.medida_cm = medida_cm
        cfg.escala_zona = escala_zona
        cfg.factor_ancho = factor_ancho
        cfg.factor_alto = factor_alto
        cfg.activo = activo
        session.flush()
        cfg_dict = cfg.to_dict()

    sincronizar_config_aruco_en_memoria()
    return jsonify({
        "success": True,
        "data": cfg_dict,
        "message": f"Configuración ArUco #{marker_id} {'creada' if creado else 'actualizada'} correctamente"
    }), (201 if creado else 200)


@api_bp.route("/aruco/config", methods=["POST"])
def create_or_update_aruco_config():
    """Crea o actualiza la configuración de un marcador ArUco."""
    body = request.get_json(silent=True) or request.form.to_dict() or {}
    try:
        marker_id = int(body.get("marker_id"))
    except (TypeError, ValueError):
        return jsonify({"success": False, "error": "Debe indicar un marker_id entero válido (0-49)"}), 400
    return _guardar_config_aruco_interna(marker_id, body)


@api_bp.route("/aruco/config/<int:marker_id>", methods=["PUT"])
def update_aruco_config(marker_id: int):
    """Actualiza la configuración de un marcador ArUco específico."""
    body = request.get_json(silent=True) or request.form.to_dict() or {}
    return _guardar_config_aruco_interna(marker_id, body)


@api_bp.route("/aruco/config/<int:marker_id>", methods=["DELETE"])
def delete_aruco_config(marker_id: int):
    """Elimina la configuración personalizada de un marcador ArUco (vuelve al rango por defecto)."""
    with get_db_context() as session:
        cfg = session.query(ConfigAruco).filter_by(marker_id=marker_id).first()
        if not cfg:
            return jsonify({"success": False, "error": f"No existe configuración personalizada para ID #{marker_id}"}), 404
        session.delete(cfg)

    sincronizar_config_aruco_en_memoria()
    return jsonify({"success": True, "message": f"Configuración de ArUco #{marker_id} eliminada"}), 200


# =============================================================================
# 6. INVENTARIO DEL LABORATORIO (REACTIVOS, CADUCIDADES, LOTES E INSTRUMENTOS)
# Delegado a backend/routes/insumos_routes.py (Regla 4.2 PROJECT_CONTEXT.md)
# =============================================================================


# =============================================================================
# 7. ENDPOINTS DE AUDITORÍA Y REGISTROS HISTÓRICOS
# =============================================================================

def _parse_fecha_inicio(fecha_str: Optional[str]) -> Optional[datetime]:
    if not fecha_str:
        return None
    val = fecha_str.strip()
    try:
        return datetime.fromisoformat(val)
    except ValueError:
        return None


def _parse_fecha_fin(fecha_str: Optional[str]) -> Optional[datetime]:
    if not fecha_str:
        return None
    val = fecha_str.strip()
    try:
        dt = datetime.fromisoformat(val)
        if len(val) == 10:  # YYYY-MM-DD -> incluir todo el día hasta 23:59:59
            dt = dt.replace(hour=23, minute=59, second=59, microsecond=999999)
        return dt
    except ValueError:
        return None


def _consultar_bitacora_accesos(
    fecha_ini_str: Optional[str] = None,
    fecha_fin_str: Optional[str] = None,
    id_usuario: Optional[int] = None,
    tipo_evento: str = "",
    q: str = "",
    limite: int = 200,
) -> List[Dict[str, Any]]:
    """Consulta parametrizada y compartida de bitacora_accesos."""
    dt_ini = _parse_fecha_inicio(fecha_ini_str)
    dt_fin = _parse_fecha_fin(fecha_fin_str)
    tipo_norm = (tipo_evento or "").strip().upper()
    q_norm = (q or "").strip().lower()

    with get_db_context() as session:
        query = session.query(BitacoraAcceso)
        if id_usuario:
            query = query.filter(BitacoraAcceso.id_usuario == id_usuario)
        if tipo_norm in ("ENTRADA", "SALIDA", "ACCESO_DENEGADO"):
            query = query.filter(BitacoraAcceso.tipo_evento == tipo_norm)
        if dt_ini:
            query = query.filter(BitacoraAcceso.fecha_hora >= dt_ini)
        if dt_fin:
            query = query.filter(BitacoraAcceso.fecha_hora <= dt_fin)

        fetch_limit = min(max(limite, 1), 1000)
        registros = query.order_by(BitacoraAcceso.fecha_hora.desc()).limit(fetch_limit).all()
        data = [r.to_dict() for r in registros]

    if q_norm:
        data = [
            r for r in data
            if q_norm in (r.get("nombre_usuario") or "").lower()
            or q_norm in (r.get("matricula") or "").lower()
            or q_norm in (r.get("rol_usuario") or "").lower()
            or q_norm in (r.get("nombre_camara") or "").lower()
            or q_norm in f"id #{r.get('track_id') or ''}"
            or q_norm == str(r.get("track_id") or "")
        ]
    return data[:limite]


def _construir_resumen_identificados(
    fecha_ini_str: Optional[str],
    fecha_fin_str: Optional[str],
    q: str = "",
) -> Dict[str, Any]:
    """Agrupa personas identificadas únicas en el período y cruza con presencia en vivo."""
    registros = _consultar_bitacora_accesos(
        fecha_ini_str=fecha_ini_str,
        fecha_fin_str=fecha_fin_str,
        q=q,
        limite=500,
    )

    from vision.aforo_tracker import aforo_manager
    aforo_info = aforo_manager.obtener_estado_aforo()
    presentes_list = aforo_info.get("personas_monitoreo") or aforo_info.get("personas_presentes") or []
    presentes_por_uid: Dict[int, Dict[str, Any]] = {}
    for p in presentes_list:
        uid = p.get("id_usuario")
        if p.get("es_conocido") and uid is not None:
            presentes_por_uid[int(uid)] = p

    identificados_map: Dict[int, Dict[str, Any]] = {}
    denegados_list: List[Dict[str, Any]] = []

    # Recorrer cronológicamente (más antiguo -> más reciente) para primera entrada y última vista
    for r in reversed(registros):
        uid = r.get("id_usuario")
        if r.get("tipo_evento") == "ACCESO_DENEGADO" or uid is None:
            denegados_list.append(r)
            continue

        uid_int = int(uid)
        if uid_int not in identificados_map:
            identificados_map[uid_int] = {
                "id_usuario": uid_int,
                "matricula": r.get("matricula") or "--",
                "nombre_usuario": r.get("nombre_usuario") or "Usuario",
                "rol_usuario": r.get("rol_usuario") or "Usuario",
                "correo_usuario": r.get("correo_usuario") or "--",
                "foto_referencia_url": r.get("foto_referencia_url"),
                "captura_url": r.get("captura_url"),
                "track_id": r.get("track_id"),
                "en_laboratorio": uid_int in presentes_por_uid,
                "camara_nombre": r.get("nombre_camara") or "Cámara Puerta",
                "primera_entrada": r.get("fecha_hora"),
                "ultima_deteccion": r.get("fecha_hora"),
                "total_detecciones": 1,
                "nivel_confianza": r.get("nivel_confianza") or 0.0,
            }
        else:
            item = identificados_map[uid_int]
            item["ultima_deteccion"] = r.get("fecha_hora")
            item["total_detecciones"] += 1
            if r.get("captura_url"):
                item["captura_url"] = r.get("captura_url")
            if r.get("track_id") is not None:
                item["track_id"] = r.get("track_id")
            if r.get("nombre_camara"):
                item["camara_nombre"] = r.get("nombre_camara")
            if (r.get("nivel_confianza") or 0.0) > (item.get("nivel_confianza") or 0.0):
                item["nivel_confianza"] = r.get("nivel_confianza")

    # Enriquecer con quienes están en vivo ahora mismo (por si aún no persiste o tiene track/foto más reciente)
    hoy_str = date.today().isoformat()
    incluir_vivo = (not fecha_ini_str and not fecha_fin_str) or (fecha_ini_str == hoy_str) or (fecha_fin_str == hoy_str)
    q_norm = (q or "").strip().lower()
    if incluir_vivo:
        for uid_int, p in presentes_por_uid.items():
            if q_norm and not (
                q_norm in (p.get("nombre") or "").lower()
                or q_norm in (p.get("matricula") or "").lower()
                or q_norm in (p.get("rol") or "").lower()
                or q_norm in f"id #{p.get('track_id') or ''}"
            ):
                continue
            if uid_int in identificados_map:
                item = identificados_map[uid_int]
                item["en_laboratorio"] = True
                item["track_id"] = p.get("track_id")
                if p.get("captura_url"):
                    item["captura_url"] = p.get("captura_url")
                if p.get("foto_referencia_url"):
                    item["foto_referencia_url"] = p.get("foto_referencia_url")
                if p.get("camara_nombre"):
                    item["camara_nombre"] = p.get("camara_nombre")
            else:
                ahora_iso = datetime.now().isoformat()
                identificados_map[uid_int] = {
                    "id_usuario": uid_int,
                    "matricula": p.get("matricula") or "--",
                    "nombre_usuario": p.get("nombre") or "Usuario",
                    "rol_usuario": p.get("rol") or "Usuario",
                    "correo_usuario": p.get("correo") or "--",
                    "foto_referencia_url": p.get("foto_referencia_url"),
                    "captura_url": p.get("captura_url"),
                    "track_id": p.get("track_id"),
                    "en_laboratorio": True,
                    "camara_nombre": p.get("camara_nombre") or "En vivo",
                    "primera_entrada": ahora_iso,
                    "ultima_deteccion": ahora_iso,
                    "total_detecciones": 1,
                    "nivel_confianza": p.get("confianza") or 0.0,
                }

    identificados = sorted(
        identificados_map.values(),
        key=lambda x: (not x["en_laboratorio"], x.get("ultima_deteccion") or ""),
        reverse=False,
    )
    # Ordenar presentes primero y dentro de cada grupo más reciente arriba
    identificados.sort(key=lambda x: (1 if x["en_laboratorio"] else 0, x.get("ultima_deteccion") or ""), reverse=True)

    return {
        "identificados": identificados,
        "registros": registros,
        "denegados": list(reversed(denegados_list)),
        "aforo": aforo_info,
    }


@api_bp.route("/auditoria/accesos", methods=["GET"])
def get_auditoria_accesos():
    """
    Bitácora histórica de accesos físicos por reconocimiento facial.
    Filtros soportados:
    - fecha_inicio (YYYY-MM-DD)
    - fecha_fin (YYYY-MM-DD)
    - id_usuario
    - tipo_evento ('ENTRADA', 'SALIDA', 'ACCESO_DENEGADO')
    - q (búsqueda por nombre, matrícula, rol, cámara o ID #track)
    - limite (default 100)
    """
    fecha_ini_str = request.args.get("fecha_inicio")
    fecha_fin_str = request.args.get("fecha_fin")
    id_usuario = request.args.get("id_usuario", type=int)
    tipo_evento = request.args.get("tipo_evento", "")
    q = request.args.get("q", "")
    limite = min(int(request.args.get("limite", 100)), 500)

    data = _consultar_bitacora_accesos(
        fecha_ini_str=fecha_ini_str,
        fecha_fin_str=fecha_fin_str,
        id_usuario=id_usuario,
        tipo_evento=tipo_evento,
        q=q,
        limite=limite,
    )

    return jsonify({
        "success": True,
        "data": data,
        "total": len(data)
    }), 200


@api_bp.route("/auditoria/identificados_hoy", methods=["GET"])
def get_identificados_hoy():
    """Retorna la lista deduplicada de personas identificadas hoy (o en la fecha indicada) y su estado en laboratorio."""
    fecha = request.args.get("fecha") or date.today().isoformat()
    q = request.args.get("q", "")
    resumen = _construir_resumen_identificados(fecha_ini_str=fecha, fecha_fin_str=fecha, q=q)
    identificados = resumen["identificados"]
    registros = resumen["registros"]
    denegados = resumen["denegados"]

    return jsonify({
        "success": True,
        "fecha": fecha,
        "data": identificados,
        "denegados": denegados[:30],
        "resumen": {
            "total_identificados": len(identificados),
            "presentes_ahora": sum(1 for i in identificados if i["en_laboratorio"]),
            "total_eventos": len(registros),
            "accesos_denegados": len(denegados),
        }
    }), 200


@api_bp.route("/auditoria/reporte_accesos_impresion", methods=["GET"])
def get_reporte_accesos_impresion():
    """Vista HTML optimizada con CSS @media print / PDF para el Reporte de Acceso del Día o por rango."""
    hoy = date.today().isoformat()
    fecha_ini = request.args.get("fecha_inicio") or hoy
    fecha_fin = request.args.get("fecha_fin") or hoy
    tipo_evento = request.args.get("tipo_evento", "")
    q = request.args.get("q", "")

    resumen = _construir_resumen_identificados(fecha_ini_str=fecha_ini, fecha_fin_str=fecha_fin, q=q)
    registros = resumen["registros"]
    if tipo_evento and tipo_evento.upper() in ("ENTRADA", "SALIDA", "ACCESO_DENEGADO"):
        registros = [r for r in registros if r.get("tipo_evento") == tipo_evento.upper()]

    return render_template(
        "reporte_accesos.html",
        fecha_inicio=fecha_ini,
        fecha_fin=fecha_fin,
        tipo_evento=tipo_evento or "TODOS",
        busqueda=q,
        fecha_emision=datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
        identificados=resumen["identificados"],
        registros=registros,
        aforo=resumen["aforo"],
        total_entradas=sum(1 for r in registros if r.get("tipo_evento") == "ENTRADA"),
        total_denegados=sum(1 for r in registros if r.get("tipo_evento") == "ACCESO_DENEGADO"),
        total_identificados_unicos=len(resumen["identificados"]),
    )


@api_bp.route("/auditoria/reporte_accesos_csv", methods=["GET"])
def get_reporte_accesos_csv():
    """Descarga la bitácora de accesos filtrada en formato CSV (UTF-8 con BOM para Excel)."""
    hoy = date.today().isoformat()
    fecha_ini = request.args.get("fecha_inicio") or hoy
    fecha_fin = request.args.get("fecha_fin") or hoy
    tipo_evento = request.args.get("tipo_evento", "")
    q = request.args.get("q", "")

    registros = _consultar_bitacora_accesos(
        fecha_ini_str=fecha_ini,
        fecha_fin_str=fecha_fin,
        tipo_evento=tipo_evento,
        q=q,
        limite=1000,
    )

    output = io.StringIO()
    output.write("\ufeff")  # BOM UTF-8 para Excel en español
    writer = csv.writer(output)
    writer.writerow([
        "Fecha y Hora",
        "ID Track",
        "Matricula",
        "Nombre Completo",
        "Rol / Permiso",
        "Correo",
        "Camara",
        "Tipo Evento",
        "Confianza (%)",
    ])
    for r in registros:
        writer.writerow([
            (r.get("fecha_hora") or "").replace("T", " ")[:19],
            f"#{r['track_id']}" if r.get("track_id") is not None else "--",
            r.get("matricula") or "--",
            r.get("nombre_usuario") or "Desconocido",
            r.get("rol_usuario") or "--",
            r.get("correo_usuario") or "--",
            r.get("nombre_camara") or "--",
            r.get("tipo_evento") or "--",
            r.get("nivel_confianza") if r.get("nivel_confianza") is not None else 0,
        ])

    filename = f"reporte_accesos_{fecha_ini}.csv"
    return Response(
        output.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@api_bp.route("/auditoria/alertas", methods=["GET"])
def get_auditoria_alertas():
    """
    Historial completo de alertas perimetrales e intrusiones con captura de evidencia.
    Filtros soportados:
    - fecha_inicio
    - fecha_fin
    - severidad ('BAJA', 'MEDIA', 'ALTA', 'CRITICA')
    - resuelta ('true', 'false')
    - limite (default 100)
    """
    fecha_ini_str = request.args.get("fecha_inicio")
    fecha_fin_str = request.args.get("fecha_fin")
    severidad = request.args.get("severidad", "").strip().upper()
    resuelta_param = request.args.get("resuelta")
    limite = min(int(request.args.get("limite", 100)), 500)

    with get_db_context() as session:
        query = session.query(AlertaSeguridad)

        if severidad in ("BAJA", "MEDIA", "ALTA", "CRITICA"):
            query = query.filter(AlertaSeguridad.nivel_severidad == severidad)
        if resuelta_param in ("true", "false"):
            query = query.filter(AlertaSeguridad.resuelta == (resuelta_param == "true"))
        if fecha_ini_str:
            try:
                dt_ini = datetime.fromisoformat(fecha_ini_str)
                query = query.filter(AlertaSeguridad.timestamp_alerta >= dt_ini)
            except ValueError:
                pass
        if fecha_fin_str:
            try:
                dt_fin = datetime.fromisoformat(fecha_fin_str)
                query = query.filter(AlertaSeguridad.timestamp_alerta <= dt_fin)
            except ValueError:
                pass

        registros = query.order_by(AlertaSeguridad.timestamp_alerta.desc()).limit(limite).all()
        data = [r.to_dict() for r in registros]

        return jsonify({
            "success": True,
            "data": data,
            "total": len(data)
        }), 200


@api_bp.route("/auditoria/movimientos", methods=["GET"])
def get_auditoria_movimientos():
    """
    Histórico consolidado de movimientos de inventario para auditoría administrativa.
    """
    id_insumo = request.args.get("id_insumo", type=int)
    id_usuario = request.args.get("id_usuario", type=int)
    tipo_mov = request.args.get("tipo", "").strip().upper()
    fecha_ini_str = request.args.get("fecha_inicio")
    fecha_fin_str = request.args.get("fecha_fin")
    limite = min(int(request.args.get("limite", 100)), 500)

    with get_db_context() as session:
        query = session.query(MovimientoInsumo)

        if id_insumo:
            query = query.filter(MovimientoInsumo.id_insumo == id_insumo)
        if id_usuario:
            query = query.filter(MovimientoInsumo.id_usuario == id_usuario)
        if tipo_mov in ("ENTRADA", "SALIDA", "USO_PRACTICA", "MERMA"):
            query = query.filter(MovimientoInsumo.tipo_movimiento == tipo_mov)
        if fecha_ini_str:
            try:
                dt_ini = datetime.fromisoformat(fecha_ini_str)
                query = query.filter(MovimientoInsumo.fecha_hora >= dt_ini)
            except ValueError:
                pass
        if fecha_fin_str:
            try:
                dt_fin = datetime.fromisoformat(fecha_fin_str)
                query = query.filter(MovimientoInsumo.fecha_hora <= dt_fin)
            except ValueError:
                pass

        registros = query.order_by(MovimientoInsumo.fecha_hora.desc()).limit(limite).all()
        data = [m.to_dict() for m in registros]

        return jsonify({
            "success": True,
            "data": data,
            "total": len(data)
        }), 200


@api_bp.route("/auditoria/resumen", methods=["GET"])
def get_auditoria_resumen():
    """Retorna contadores y KPIs ejecutivos de auditoría para el panel administrativo."""
    with get_db_context() as session:
        total_accesos = session.query(BitacoraAcceso).count()
        accesos_denegados = session.query(BitacoraAcceso).filter_by(tipo_evento="ACCESO_DENEGADO").count()
        total_alertas = session.query(AlertaSeguridad).count()
        alertas_pendientes = session.query(AlertaSeguridad).filter_by(resuelta=False).count()
        total_movimientos = session.query(MovimientoInsumo).count()
        total_insumos = session.query(Insumo).filter_by(activo=True).count()
        instrumentos_marcados = session.query(Insumo).filter(Insumo.id_aruco_asociado != None).count()
        aforo_info = obtener_aforo_actual()

        return jsonify({
            "success": True,
            "data": {
                "total_accesos": total_accesos,
                "accesos_denegados": accesos_denegados,
                "total_alertas": total_alertas,
                "alertas_pendientes": alertas_pendientes,
                "total_movimientos_inventario": total_movimientos,
                "total_insumos_catalogo": total_insumos,
                "instrumentos_con_aruco": instrumentos_marcados,
                "aforo_actual": aforo_info["aforo_actual"],
                "aforo_maximo": aforo_info["aforo_maximo"],
                "porcentaje_ocupacion": aforo_info["porcentaje_ocupacion"],
                "estado_aforo": aforo_info["estado"],
                "alerta_aforo_critica": aforo_info["alerta_critica"]
            }
        }), 200


@api_bp.route("/aforo/actual", methods=["GET"])
def get_aforo_actual_endpoint():
    """Retorna el estado dinámico y métricas en tiempo real de aforo (HU2)."""
    return jsonify({
        "success": True,
        "data": obtener_aforo_actual()
    }), 200


@api_bp.route("/aforo/registrar_evento", methods=["POST"])
def post_aforo_registrar_evento():
    """Registra una entrada o salida de laboratorio en tiempo real e impacta la bitácora."""
    data = request.get_json(silent=True) or {}
    tipo = str(data.get("tipo", "ENTRADA")).upper()
    id_usuario = data.get("id_usuario")

    with _aforo_lock:
        if tipo == "ENTRADA":
            _aforo_dinamico["ocupacion_actual"] += 1
            _aforo_dinamico["entradas_hoy"] += 1
        elif tipo == "SALIDA":
            if _aforo_dinamico["ocupacion_actual"] > 0:
                _aforo_dinamico["ocupacion_actual"] -= 1
            _aforo_dinamico["salidas_hoy"] += 1

        actual = _aforo_dinamico["ocupacion_actual"]
        maximo = _aforo_dinamico["capacidad_nominal"]

    # Persistir en la bitácora relacional de accesos
    try:
        with get_db_context() as session:
            cam = session.query(Camara).first()
            cam_id = cam.id if cam else 1
            nuevo_acc = BitacoraAcceso(
                id_usuario=id_usuario,
                id_camara=cam_id,
                tipo_evento=tipo,
                nivel_confianza=1.0
            )
            session.add(nuevo_acc)
    except Exception as e:
        print(f"[!] Error al registrar paso de aforo en bitácora: {e}")

    # Emitir advertencia por altavoz si supera el 80%
    if actual >= (maximo * 0.8):
        speaker_engine.hablar("Atención, aforo de bioseguridad en nivel crítico", cooldown_sec=10.0)

    return jsonify({
        "success": True,
        "mensaje": f"Paso {tipo} registrado correctamente",
        "data": obtener_aforo_actual()
    }), 200


@api_bp.route("/aforo/configuracion", methods=["GET", "POST"])
def aforo_configuracion_endpoint():
    """Permite consultar o configurar la cámara de conteo (Laboratorio, Acceso, Fusión) y el Aforo Máximo."""
    from vision.aforo_tracker import aforo_manager
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        modo = data.get("modo_camara")
        cam_id = data.get("camara_id")
        aforo_max = data.get("aforo_maximo")
        estado = aforo_manager.actualizar_configuracion(
            modo_camara=modo,
            camara_id=cam_id,
            aforo_maximo=aforo_max
        )
        return jsonify({
            "success": True,
            "message": "Configuración de aforo actualizada exitosamente",
            "data": estado
        }), 200
    else:
        return jsonify({
            "success": True,
            "data": aforo_manager.obtener_estado_aforo()
        }), 200


_hilo_aforo_iniciado = False

def _bucle_aforo_segundo_plano():
    from vision.aforo_tracker import aforo_manager
    print("[AforoWorker] Iniciando hilo continuo de actualización de aforo...")
    while True:
        try:
            cam_id = aforo_manager.camara_id_especifica
            cam_obj = obtener_camara_cacheada(cam_id)

            if cam_obj and cam_obj.activa:
                stream = get_or_create_stream(cam_obj)
                if stream and stream.is_connected:
                    ret, frame = stream.read()
                    if ret and frame is not None and frame.size > 0:
                        aforo_manager.procesar_fotograma_camara(
                            camara_id=cam_id,
                            frame=frame,
                            dibujar_hud=False,
                            camara_nombre=cam_obj.nombre
                        )

            if aforo_manager.modo_camara == "FUSION":
                otra_id = 1 if cam_id == 2 else 2
                cam_otra = obtener_camara_cacheada(otra_id)
                if cam_otra and cam_otra.activa:
                    stream_o = get_or_create_stream(cam_otra)
                    if stream_o and stream_o.is_connected:
                        ret_o, frame_o = stream_o.read()
                        if ret_o and frame_o is not None and frame_o.size > 0:
                            aforo_manager.procesar_fotograma_camara(
                                camara_id=otra_id,
                                frame=frame_o,
                                dibujar_hud=False,
                                camara_nombre=cam_otra.nombre
                            )
        except Exception:
            pass
        time.sleep(0.40)


def iniciar_aforo_background_worker():
    global _hilo_aforo_iniciado
    if not _hilo_aforo_iniciado:
        _hilo_aforo_iniciado = True
        t = threading.Thread(target=_bucle_aforo_segundo_plano, daemon=True, name="AforoWorkerThread")
        t.start()
        print("[AforoWorker] Worker de aforo en tiempo real activo.")


iniciar_aforo_background_worker()



@api_bp.route("/analytics/dw-status", methods=["GET"])
def get_dw_status():
    """Retorna el conteo y estado de salud de las tablas dimensionales y hechos del esquema dw."""
    try:
        from sqlalchemy import text
        from backend.database import engine
        
        tablas_dw = [
            "dw.dim_tiempo",
            "dw.dim_usuario",
            "dw.dim_zona",
            "dw.dim_camara",
            "dw.dim_insumo",
            "dw.fact_accesos_seguridad",
            "dw.fact_inventario_insumos"
        ]
        conteo_tablas = {}
        with engine.connect() as conn:
            for t in tablas_dw:
                try:
                    c = conn.execute(text(f"SELECT COUNT(*) FROM {t};")).scalar()
                    conteo_tablas[t] = c
                except Exception:
                    conteo_tablas[t] = 0

        return jsonify({
            "success": True,
            "esquema": "dw",
            "modelo": "Esquema de Constelacion (Fact Constellation)",
            "tablas": conteo_tablas
        }), 200
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@api_bp.route("/analytics/sync-dw", methods=["POST"])
def post_sync_dw():
    """Dispara la sincronización y actualización del proceso ETL hacia el Data Warehouse."""
    try:
        from data_warehouse.etl_constelacion import (
            aplicar_ddl_constelacion,
            poblar_dimension_tiempo,
            sincronizar_dimensiones,
            sincronizar_hechos_accesos_seguridad,
            sincronizar_hechos_inventario_insumos
        )
        aplicar_ddl_constelacion()
        poblar_dimension_tiempo(2026)
        sincronizar_dimensiones()
        sincronizar_hechos_accesos_seguridad()
        sincronizar_hechos_inventario_insumos()
        
        return jsonify({
            "success": True,
            "message": "Sincronización ETL del Data Warehouse completada con éxito."
        }), 200
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# =============================================================================
# RUTAS DE MODO HÍBRIDO (EDGE LOCAL <-> SUPABASE NUBE)
# =============================================================================
@api_bp.route("/hibrido/estado", methods=["GET"])
def get_hibrido_estado():
    """Devuelve el estado en tiempo real de la arquitectura híbrida."""
    from backend.database import obtener_estado_hibrido
    estado = obtener_estado_hibrido()
    return jsonify({
        "success": True,
        "hibrido": estado
    }), 200


@api_bp.route("/hibrido/sincronizar", methods=["POST"])
def post_hibrido_sincronizar():
    """Dispara sincronización manual entre SQLite local y Supabase."""
    from backend.services.sync_service import sincronizar_local_hacia_nube
    res = sincronizar_local_hacia_nube()
    return jsonify(res), (200 if res.get("success") else 503)



