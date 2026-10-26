"""
Rutas API RESTful para la plataforma de monitoreo del Laboratorio de Agronomía (E9)
Incluye reconocimiento facial biométrico, streaming con inferencia y control PTZ.
"""

import os
import json
import time
import base64
import threading
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional, Union
from flask import Blueprint, request, jsonify, Response, current_app
from werkzeug.utils import secure_filename
import cv2
import numpy as np
from sqlalchemy import func, or_

from backend.database import get_db_context
from backend.models.oltp_models import Rol, Usuario, Camara, BitacoraAcceso, Zona, AlertaSeguridad, Insumo, MovimientoInsumo
from vision.rtsp_stream import RTSPStreamReader
from vision.face_engine import face_engine
from vision.aruco_zones import aruco_zones_engine
from vision.detector_insumos import detector_insumos
from vision.tapo_ptz import tapo_ptz
from vision.ptz_tracker import PTZFaceTracker
from vision.speaker_engine import speaker_engine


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

# Estado en memoria del último evento de reconocimiento en puerta
ultimo_reconocimiento: Optional[Dict] = None
ultimo_reconocimiento_lock = threading.Lock()
registro_acceso_cooldown: Dict[Union[int, str], float] = {}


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


def registrar_evento_bitacora(user_id: Optional[int], cam_id: int, tipo: str, confianza: float):
    """Guarda evento en la tabla bitacora_accesos de forma desacoplada."""
    try:
        with get_db_context() as s:
            bitacora = BitacoraAcceso(
                id_usuario=user_id,
                id_camara=cam_id,
                tipo_evento=tipo,
                nivel_confianza=confianza
            )
            s.add(bitacora)
    except Exception as e:
        print(f"[!] Error guardando en bitacora_accesos: {e}")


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

                # Realizar inferencia facial cada 3 fotogramas en cámaras de acceso
                if es_acceso:
                    if frame_counter % 3 == 0:
                        uid, nombre, rol, conf, bbox = face_engine.identificar_rostro(frame)
                        if nombre != "SIN_ROSTRO":
                            cached_recognition = (uid, nombre, rol, conf, bbox)
                            
                            # Actualizar estado global para polling / TTS
                            es_autorizado = (uid is not None and nombre != "DESCONOCIDO")
                            estado_str = "AUTORIZADO" if es_autorizado else "DESCONOCIDO"

                            with ultimo_reconocimiento_lock:
                                ultimo_reconocimiento = {
                                    "id_usuario": uid,
                                    "nombre": nombre if es_autorizado else "Persona No Identificada",
                                    "rol": rol if es_autorizado else "Intruso",
                                    "estado": estado_str,
                                    "confianza": conf,
                                    "camara_id": cam_id,
                                    "camara_nombre": cam_nombre,
                                    "timestamp": datetime.now().strftime("%H:%M:%S"),
                                    "epoch": now
                                }

                            # Emitir voz por altavoces de la estación / laboratorio
                            if es_autorizado:
                                speaker_engine.hablar(f"Acceso autorizado. Bienvenido {nombre}, {rol}", cooldown_sec=7.0)
                            else:
                                speaker_engine.hablar("Atención, persona no identificada", cooldown_sec=7.0)

                            # Debounce de bitácora (cada 8 segundos por persona para evitar spam)
                            debounce_key = uid if uid is not None else "DESCONOCIDO"
                            last_log = registro_acceso_cooldown.get(debounce_key, 0.0)
                            if (now - last_log) > 8.0:
                                registro_acceso_cooldown[debounce_key] = now
                                tipo_ev = "ENTRADA" if es_autorizado else "ACCESO_DENEGADO"
                                threading.Thread(
                                    target=registrar_evento_bitacora,
                                    args=(uid, cam_id, tipo_ev, conf),
                                    daemon=True
                                ).start()
                        else:
                            cached_recognition = None

                    # Si hay un rostro activo, dibujar cuadro delimitador y etiqueta en el video
                    if cached_recognition:
                        c_uid, c_nom, c_rol, c_conf, c_bbox = cached_recognition
                        if c_bbox:
                            x, y, w, h = c_bbox["x"], c_bbox["y"], c_bbox["w"], c_bbox["h"]
                            es_ok = (c_uid is not None and c_nom != "DESCONOCIDO")
                            color = (0, 220, 115) if es_ok else (0, 50, 235)  # Verde esmeralda o Rojo alerta

                            # Bounding box
                            cv2.rectangle(display_frame, (x, y), (x + w, y + h), color, 2)

                            # Banner sobre el rostro
                            tag_text = f"{c_nom} ({c_conf:.0f}%)" if es_ok else f"INTRUSO / NO IDENTIFICADO"
                            (tw, th), _ = cv2.getTextSize(tag_text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
                            cv2.rectangle(display_frame, (x, max(0, y - th - 12)), (x + tw + 14, y), color, -1)
                            cv2.putText(
                                display_frame,
                                tag_text,
                                (x + 7, y - 6),
                                cv2.FONT_HERSHEY_SIMPLEX,
                                0.55,
                                (15, 20, 25) if es_ok else (255, 255, 255),
                                2,
                                cv2.LINE_AA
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
    """Listar todas las cámaras registradas."""
    with get_db_context() as session:
        camaras = session.query(Camara).order_by(Camara.id.asc()).all()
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

    return jsonify({"success": True, "data": cam_dict, "message": "Cámara registrada exitosamente"}), 201


@api_bp.route("/camaras/stream/<int:camara_id>", methods=["GET"])
def stream_camara(camara_id: int):
    """Transmite el flujo de video en vivo (Multipart JPEG) con reconocimiento facial."""
    with get_db_context() as session:
        camara = session.get(Camara, camara_id)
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


@api_bp.route("/camaras/<int:camara_id>/snapshot", methods=["GET"])
def snapshot_camara(camara_id: int):
    """Obtiene un fotograma JPEG congelado de la cámara especificada."""
    with get_db_context() as session:
        camara = session.get(Camara, camara_id)
        if not camara:
            return jsonify({"success": False, "error": "Cámara no encontrada"}), 404

        stream = get_or_create_stream(camara)
        if not stream.is_connected:
            stream.wait_until_ready(timeout=3.5)

        ret, frame = stream.read()
        if not ret or frame is None:
            for _ in range(5):
                time.sleep(0.3)
                ret, frame = stream.read()
                if ret and frame is not None:
                    break

        if not ret or frame is None:
            return jsonify({"success": False, "error": "No se pudo capturar fotograma de la cámara"}), 503

        # Si se solicita auto-encuadre exclusivo del rostro (para registro / credencial)
        encuadre_solicitado = request.args.get("encuadre", "").lower() in ("true", "1", "yes") or \
                              request.args.get("crop_face", "").lower() in ("true", "1", "yes")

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
            # Superposición visual de IA para visualización en tiempo real en la app móvil
            raw_solicitado = request.args.get("raw", "").lower() in ("true", "1", "yes")
            if not raw_solicitado:
                display_frame = frame.copy()
                if str(camara.funcion).strip().upper() == "ACCESO_PUERTA":
                    uid, nombre, rol, conf, bbox = face_engine.identificar_rostro(display_frame)
                    if bbox and nombre != "SIN_ROSTRO":
                        x, y, w, h = bbox["x"], bbox["y"], bbox["w"], bbox["h"]
                        es_ok = (uid is not None and nombre != "DESCONOCIDO")
                        color = (0, 220, 115) if es_ok else (0, 50, 235)
                        cv2.rectangle(display_frame, (x, y), (x + w, y + h), color, 2)
                        tag_text = f"{nombre} ({conf:.0f}%)" if es_ok else "NO IDENTIFICADO"
                        (tw, th), _ = cv2.getTextSize(tag_text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
                        cv2.rectangle(display_frame, (x, max(0, y - th - 12)), (x + tw + 14, y), color, -1)
                        cv2.putText(
                            display_frame,
                            tag_text,
                            (x + 7, y - 6),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.55,
                            (15, 20, 25) if es_ok else (255, 255, 255),
                            2,
                            cv2.LINE_AA
                        )
                elif str(camara.funcion).strip().upper() == "SUPERVISION_LABORATORIO":
                    display_frame, _ = aruco_zones_engine.procesar_cuadro(display_frame, cam_id=camara.id)
                frame = display_frame

        success, buffer = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
        if not success:
            return jsonify({"success": False, "error": "Error codificando imagen"}), 500

        # Si se solicita base64
        if request.args.get("format") == "base64":
            b64_str = base64.b64encode(buffer.tobytes()).decode("utf-8")
            return jsonify({
                "success": True,
                "base64": f"data:image/jpeg;base64,{b64_str}"
            }), 200

        return Response(buffer.tobytes(), mimetype="image/jpeg")


@api_bp.route("/camaras/<int:camara_id>/auto_centrar_ptz", methods=["POST"])
def auto_centrar_ptz(camara_id: int):
    """
    Control de lazo cerrado para búsqueda, seguimiento y centrado facial activo con los motores PTZ.
    Si la cámara está orientada hacia abajo (mesa/suelo), la eleva autónomamente
    hasta encontrar el rostro y lo centra en el encuadre.
    """
    with get_db_context() as session:
        camara = session.get(Camara, camara_id)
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
    with get_db_context() as session:
        camara = session.get(Camara, camara_id)
        if not camara:
            return jsonify({"success": False, "error": "Cámara no encontrada"}), 404

        cam_nombre = str(camara.nombre)

    with stream_lock:
        if camara_id in active_streams:
            try:
                active_streams[camara_id].stop()
            except Exception:
                pass
            del active_streams[camara_id]

        with get_db_context() as session:
            camara_obj = session.get(Camara, camara_id)
            stream = get_or_create_stream(camara_obj)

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

    with get_db_context() as session:
        camara = session.get(Camara, camara_id)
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

        if not camara.activa and camara.id in active_streams:
            st = active_streams.pop(camara.id, None)
            if st:
                st.stop()

        return jsonify({
            "success": True,
            "data": camara.to_dict(),
            "message": f"Cámara {'activada' if camara.activa else 'desactivada'}"
        }), 200


@api_bp.route("/camaras/<int:camara_id>", methods=["DELETE"])
def delete_camara(camara_id: int):
    """Elimina una cámara registrada."""
    with get_db_context() as session:
        camara = session.get(Camara, camara_id)
        if not camara:
            return jsonify({"success": False, "error": "Cámara no encontrada"}), 404

        if camara.id in active_streams:
            st = active_streams.pop(camara.id, None)
            if st:
                st.stop()

        session.delete(camara)
        return jsonify({"success": True, "message": "Cámara eliminada"}), 200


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


@api_bp.route("/usuarios/registrar", methods=["POST"])
@api_bp.route("/usuarios", methods=["POST"])
def registrar_usuario():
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
        data = request.get_json()
        matricula = data.get("matricula", "").strip().upper()
        nombre_completo = data.get("nombre_completo", "").strip()
        correo = data.get("correo", "").strip().lower()
        id_rol = data.get("id_rol")
        foto_base64 = data.get("foto_base64")
        fotos_base64 = data.get("fotos_base64")
        capturar_cam_id = data.get("capturar_de_camara_id")
        file_obj = None
    else:
        matricula = request.form.get("matricula", "").strip().upper()
        nombre_completo = request.form.get("nombre_completo", "").strip()
        correo = request.form.get("correo", "").strip().lower()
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

    if not matricula or not nombre_completo or not correo or not id_rol:
        return jsonify({
            "success": False,
            "error": "Matrícula, nombre completo, correo y rol son requeridos."
        }), 400

    try:
        id_rol = int(id_rol)
    except ValueError:
        return jsonify({"success": False, "error": "ID de rol inválido"}), 400

    # 2. Adquisición de fotogramas para procesamiento biométrico multi-vectorial
    frames_list = []
    primary_bytes = None

    # Opción A: Lista de fotos Base64 (Ráfaga guiada multi-ángulo)
    if fotos_base64 and isinstance(fotos_base64, list):
        for b64 in fotos_base64:
            if isinstance(b64, str) and "," in b64:
                try:
                    _, encoded = b64.split(",", 1)
                    buf = base64.b64decode(encoded)
                    nparr = np.frombuffer(buf, np.uint8)
                    fr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
                    if fr is not None and fr.size > 0:
                        frames_list.append(fr)
                        if primary_bytes is None:
                            primary_bytes = buf
                except Exception as ex:
                    print(f"[!] Error decodificando fotograma de ráfaga: {ex}")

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
            "error": f"Fallo en la biometría: {'; '.join(err_rostro)}. Asegúrese de mirar al frente con buena iluminación."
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
            activo=True
        )
        session.add(nuevo_usuario)
        session.flush()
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
    with get_db_context() as session:
        usuario = session.get(Usuario, usuario_id)
        if not usuario:
            return jsonify({"success": False, "error": "Usuario no encontrado"}), 404

        usuario.activo = not usuario.activo
        session.flush()

    sincronizar_rostros_en_memoria()
    return jsonify({
        "success": True,
        "data": usuario.to_dict(),
        "message": f"Usuario {'activado' if usuario.activo else 'suspendido'}"
    }), 200


@api_bp.route("/usuarios/<int:usuario_id>", methods=["GET"])
def get_usuario(usuario_id: int):
    """Obtiene los detalles de un usuario específico para su visualización o edición."""
    with get_db_context() as session:
        usuario = session.get(Usuario, usuario_id)
        if not usuario:
            return jsonify({"success": False, "error": "Usuario no encontrado"}), 404
        return jsonify({"success": True, "data": usuario.to_dict()}), 200


@api_bp.route("/usuarios/<int:usuario_id>", methods=["PUT"])
def update_usuario(usuario_id: int):
    """Actualiza datos de un usuario y opcionalmente su biometría facial."""
    if request.is_json:
        data = request.get_json(silent=True) or {}
        nombre_completo = data.get("nombre_completo", "").strip()
        matricula = data.get("matricula", "").strip().upper()
        correo = data.get("correo", "").strip().lower()
        id_rol = data.get("id_rol")
        activo = data.get("activo")
        foto_base64 = data.get("foto_base64")
        fotos_base64 = data.get("fotos_base64")
    else:
        nombre_completo = request.form.get("nombre_completo", "").strip()
        matricula = request.form.get("matricula", "").strip().upper()
        correo = request.form.get("correo", "").strip().lower()
        id_rol = request.form.get("id_rol")
        activo = request.form.get("activo")
        foto_base64 = request.form.get("foto_base64")
        fotos_base64 = request.form.get("fotos_base64")

    with get_db_context() as session:
        usuario = session.get(Usuario, usuario_id)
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
            for b64 in fotos_base64:
                if isinstance(b64, str) and "," in b64:
                    try:
                        _, enc = b64.split(",", 1)
                        nparr = np.frombuffer(base64.b64decode(enc), np.uint8)
                        fr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
                        if fr is not None:
                            nuevas_fotos.append(fr)
                    except Exception:
                        pass
        elif foto_base64 and "," in foto_base64:
            try:
                _, enc = foto_base64.split(",", 1)
                nparr = np.frombuffer(base64.b64decode(enc), np.uint8)
                fr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
                if fr is not None:
                    nuevas_fotos.append(fr)
            except Exception:
                pass

        if nuevas_fotos:
            if len(nuevas_fotos) > 1:
                ok, vecs, crops, _ = face_engine.registrar_rostros_multiples(nuevas_fotos)
            else:
                ok, v1, c1, _ = face_engine.registrar_rostro(nuevas_fotos[0])
                ok, vecs, crops = ok, [v1] if ok and v1 else [], [c1] if ok and c1 else []

            if ok and vecs:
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


# =============================================================================
# 6. INVENTARIO DEL LABORATORIO (REACTIVOS, CADUCIDADES, LOTES E INSTRUMENTOS)
# Delegado a backend/routes/insumos_routes.py (Regla 4.2 PROJECT_CONTEXT.md)
# =============================================================================


# =============================================================================
# 7. ENDPOINTS DE AUDITORÍA Y REGISTROS HISTÓRICOS
# =============================================================================

@api_bp.route("/auditoria/accesos", methods=["GET"])
def get_auditoria_accesos():
    """
    Bitácora histórica de accesos físicos por reconocimiento facial.
    Filtros soportados:
    - fecha_inicio (YYYY-MM-DD)
    - fecha_fin (YYYY-MM-DD)
    - id_usuario
    - tipo_evento ('ENTRADA', 'SALIDA', 'ACCESO_DENEGADO')
    - limite (default 100)
    """
    fecha_ini_str = request.args.get("fecha_inicio")
    fecha_fin_str = request.args.get("fecha_fin")
    id_usuario = request.args.get("id_usuario", type=int)
    tipo_evento = request.args.get("tipo_evento", "").strip().upper()
    limite = min(int(request.args.get("limite", 100)), 500)

    with get_db_context() as session:
        query = session.query(BitacoraAcceso)

        if id_usuario:
            query = query.filter(BitacoraAcceso.id_usuario == id_usuario)
        if tipo_evento in ("ENTRADA", "SALIDA", "ACCESO_DENEGADO"):
            query = query.filter(BitacoraAcceso.tipo_evento == tipo_evento)
        if fecha_ini_str:
            try:
                dt_ini = datetime.fromisoformat(fecha_ini_str)
                query = query.filter(BitacoraAcceso.fecha_hora >= dt_ini)
            except ValueError:
                pass
        if fecha_fin_str:
            try:
                dt_fin = datetime.fromisoformat(fecha_fin_str)
                query = query.filter(BitacoraAcceso.fecha_hora <= dt_fin)
            except ValueError:
                pass

        registros = query.order_by(BitacoraAcceso.fecha_hora.desc()).limit(limite).all()
        data = [r.to_dict() for r in registros]

        return jsonify({
            "success": True,
            "data": data,
            "total": len(data)
        }), 200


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
                "aforo_actual": 10,
                "aforo_maximo": 35,
            }
        }), 200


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


