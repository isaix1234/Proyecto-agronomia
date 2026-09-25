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

from backend.database import get_db_context
from backend.models.oltp_models import Rol, Usuario, Camara, BitacoraAcceso
from vision.rtsp_stream import RTSPStreamReader
from vision.face_engine import face_engine
from vision.tapo_ptz import tapo_ptz
from vision.speaker_engine import speaker_engine

api_bp = Blueprint("api", __name__, url_prefix="/api")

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

        # Construir RTSPStreamReader con la URL de la cámara y fallback a webcam
        rtsp_url = camara.get_rtsp_url()
        stream = RTSPStreamReader(
            rtsp_url=rtsp_url,
            fallback_index=0,
            timeout_sec=4.0,
            auto_fallback=True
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


def generate_mjpeg_stream(stream: RTSPStreamReader, cam_id: int, cam_nombre: str, cam_funcion: str):
    """
    Generador multipart JPEG con inferencia de reconocimiento facial si la cámara
    tiene función 'ACCESO_PUERTA'.
    """
    global ultimo_reconocimiento
    es_acceso = (cam_funcion == "ACCESO_PUERTA")

    frame_counter = 0
    cached_recognition = None

    while True:
        try:
            ret, frame = stream.read()
            now = time.time()

            if ret and frame is not None and frame.size > 0:
                frame_counter += 1
                display_frame = frame.copy()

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

    return Response(
        generate_mjpeg_stream(stream, cam_id, cam_nombre, cam_funcion),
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

        success, buffer = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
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
# 2. ENDPOINTS DE BIOMETRÍA Y USUARIOS
# =============================================================================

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

    # Guardar imagen representativa en disco
    safe_mat = secure_filename(matricula)
    filename = f"user_{safe_mat}_{int(time.time())}.jpg"
    file_path = UPLOAD_FOLDER / filename
    if primary_bytes:
        with open(file_path, "wb") as f:
            f.write(primary_bytes)
    elif recortes and len(recortes) > 0:
        cv2.imwrite(str(file_path), recortes[0])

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
