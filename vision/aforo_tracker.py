"""
=============================================================================
MOTOR DE CONTEO Y SEGUIMIENTO DE AFORO EN TIEMPO REAL CON IDENTIFICADORES ÚNICOS
Proyecto E9: Laboratorio de Agronomía
=============================================================================
Implementa detección multi-persona y seguimiento continuo (Centroid/IoU Tracking)
con asignación de ID persistente por individuo para evitar duplicados o reconteos
cuando una persona se desplaza o cambia levemente de postura.

Soporta:
- Conteo simultáneo de personas reconocidas (alumnos/docentes) y desconocidas (visitantes).
- Configuración de cámara fuente (Cámara Laboratorio, Cámara Acceso o Fusión).
- Umbral configurable de Aforo Máximo de Bioseguridad.
- Superposición visual HUD con recuadros, retículas tácticas e identificador ID #X.
"""

import time
import math
import logging
import threading
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Any, Callable
import cv2
import numpy as np

CAPTURAS_DIR = Path(__file__).resolve().parent.parent / "backend" / "static" / "capturas"
CAPTURAS_DIR.mkdir(parents=True, exist_ok=True)

logger = logging.getLogger("AforoTracker")
if not logger.handlers:
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter("[%(asctime)s] [AforoTracker] %(message)s", datefmt="%H:%M:%S"))
    logger.addHandler(h)
    logger.setLevel(logging.INFO)


class PersonaRastreada:
    """Representa a un individuo rastreado en el campo visual con un ID persistente."""

    def __init__(
        self,
        track_id: int,
        bbox: Tuple[int, int, int, int],
        nombre: str = "Persona No Identificada",
        rol: str = "Visitante",
        id_usuario: Optional[int] = None,
        matricula: Optional[str] = None,
        correo: Optional[str] = None,
        foto_referencia_url: Optional[str] = None,
        es_conocido: bool = False,
        confianza: float = 0.0,
        camara_id: int = 1,
        camara_nombre: Optional[str] = None
    ) -> None:
        self.track_id: int = track_id
        self.bbox: Tuple[int, int, int, int] = bbox  # (x, y, w, h)
        self.cx: int = int(bbox[0] + bbox[2] / 2)
        self.cy: int = int(bbox[1] + bbox[3] / 2)
        self.nombre: str = nombre
        self.rol: str = rol
        self.id_usuario: Optional[int] = id_usuario
        self.matricula: Optional[str] = matricula
        self.correo: Optional[str] = correo
        self.foto_referencia_url: Optional[str] = foto_referencia_url
        self.es_conocido: bool = es_conocido
        self.confianza: float = confianza
        self.camara_id: int = camara_id
        self.camara_nombre: str = camara_nombre or f"Cámara {camara_id}"

        self.captura_url: Optional[str] = None
        self.captura_persistente_url: Optional[str] = None
        self.ultima_captura_ts: float = 0.0
        self.bitacora_registrada: bool = False
        self.necesita_captura: bool = True

        self.disappeared: int = 0
        self.total_frames: int = 1
        self.first_seen: float = time.time()
        self.last_seen: float = time.time()

    def actualizar(
        self,
        bbox: Tuple[int, int, int, int],
        nombre: Optional[str] = None,
        rol: Optional[str] = None,
        id_usuario: Optional[int] = None,
        matricula: Optional[str] = None,
        correo: Optional[str] = None,
        foto_referencia_url: Optional[str] = None,
        es_conocido: Optional[bool] = None,
        confianza: Optional[float] = None,
        camara_nombre: Optional[str] = None
    ) -> None:
        self.bbox = bbox
        self.cx = int(bbox[0] + bbox[2] / 2)
        self.cy = int(bbox[1] + bbox[3] / 2)
        self.last_seen = time.time()
        self.total_frames += 1
        self.disappeared = 0
        if camara_nombre:
            self.camara_nombre = camara_nombre

        # Si se detecta un reconocimiento positivo con mayor certidumbre, actualizar identidad
        if es_conocido and not self.es_conocido:
            self.es_conocido = True
            self.bitacora_registrada = False
            self.necesita_captura = True
            self._asignar_identidad(nombre, rol, id_usuario, matricula, correo, foto_referencia_url, confianza)
        elif es_conocido and confianza and confianza > self.confianza:
            self._asignar_identidad(nombre, rol, id_usuario, matricula, correo, foto_referencia_url, confianza)

    def _asignar_identidad(
        self,
        nombre: Optional[str],
        rol: Optional[str],
        id_usuario: Optional[int],
        matricula: Optional[str],
        correo: Optional[str],
        foto_referencia_url: Optional[str],
        confianza: Optional[float]
    ) -> None:
        if nombre:
            self.nombre = nombre
        if rol:
            self.rol = rol
        if id_usuario is not None:
            self.id_usuario = id_usuario
        if matricula:
            self.matricula = matricula
        if correo:
            self.correo = correo
        if foto_referencia_url:
            self.foto_referencia_url = foto_referencia_url
        if confianza is not None:
            self.confianza = confianza

    def to_dict(self) -> Dict[str, Any]:
        return {
            "track_id": self.track_id,
            "id_usuario": self.id_usuario,
            "matricula": self.matricula,
            "nombre": self.nombre,
            "rol": self.rol,
            "correo": self.correo,
            "es_conocido": self.es_conocido,
            "confianza": self.confianza,
            "camara_id": self.camara_id,
            "camara_nombre": self.camara_nombre,
            "foto_referencia_url": self.foto_referencia_url,
            "captura_url": self.captura_url,
            "hora_deteccion": datetime.fromtimestamp(self.first_seen).strftime("%H:%M:%S"),
            "ultima_vista_hora": datetime.fromtimestamp(self.last_seen).strftime("%H:%M:%S"),
            "first_seen": self.first_seen,
            "last_seen": self.last_seen,
            "tiempo_segundos": int(time.time() - self.first_seen)
        }


class AforoTrackerCamara:
    """
    Rastreador de aforo multi-objeto para una cámara IP específica.
    Utiliza persistencia de centroides y matriz de distancias para mantener IDs únicos.
    """

    def __init__(
        self,
        camara_id: int,
        max_disappeared: int = 25,  # ~2.5 segundos tolerando oclusiones breves sin perder el ID
        max_distance: float = 160.0  # Máxima distancia en píxeles para asociar el mismo individuo
    ) -> None:
        self.camara_id: int = camara_id
        self.max_disappeared: int = max_disappeared
        self.max_distance: float = max_distance
        self.next_track_id: int = 1
        self.tracks: Dict[int, PersonaRastreada] = {}
        self._lock = threading.RLock()

    def registrar_deteccion(
        self,
        bbox: Tuple[int, int, int, int],
        nombre: str,
        rol: str,
        id_usuario: Optional[int],
        es_conocido: bool,
        confianza: float,
        matricula: Optional[str] = None,
        correo: Optional[str] = None,
        foto_referencia_url: Optional[str] = None,
        camara_nombre: Optional[str] = None
    ) -> PersonaRastreada:
        p = PersonaRastreada(
            track_id=self.next_track_id,
            bbox=bbox,
            nombre=nombre,
            rol=rol,
            id_usuario=id_usuario,
            matricula=matricula,
            correo=correo,
            foto_referencia_url=foto_referencia_url,
            es_conocido=es_conocido,
            confianza=confianza,
            camara_id=self.camara_id,
            camara_nombre=camara_nombre
        )
        self.tracks[self.next_track_id] = p
        self.next_track_id += 1
        return p

    def _registrar_desde_dict(self, det: Dict[str, Any], camara_nombre: Optional[str] = None) -> PersonaRastreada:
        return self.registrar_deteccion(
            bbox=det["bbox"],
            nombre=det.get("nombre", "Persona No Identificada"),
            rol=det.get("rol", "Visitante"),
            id_usuario=det.get("id_usuario"),
            es_conocido=det.get("es_conocido", False),
            confianza=det.get("confianza", 0.0),
            matricula=det.get("matricula"),
            correo=det.get("correo"),
            foto_referencia_url=det.get("foto_referencia_url"),
            camara_nombre=camara_nombre
        )

    def desregistrar(self, track_id: int) -> None:
        if track_id in self.tracks:
            del self.tracks[track_id]

    def actualizar_frame(
        self,
        detecciones: List[Dict[str, Any]],
        camara_nombre: Optional[str] = None
    ) -> List[PersonaRastreada]:
        """
        Asocia las nuevas detecciones del fotograma actual con las personas previamente rastreadas.
        
        :param detecciones: Lista de diccionarios con keys:
               'bbox': (x, y, w, h), 'nombre', 'rol', 'id_usuario', 'es_conocido', 'confianza'
        :return: Lista de objetos PersonaRastreada activos.
        """
        with self._lock:
            # Caso 1: Si no hay detecciones en el fotograma
            if len(detecciones) == 0:
                for track_id in list(self.tracks.keys()):
                    self.tracks[track_id].disappeared += 1
                    if self.tracks[track_id].disappeared > self.max_disappeared:
                        self.desregistrar(track_id)
                return list(self.tracks.values())

            # Caso 2: Si no teníamos personas rastreadas, registrar todas las nuevas
            if len(self.tracks) == 0:
                for det in detecciones:
                    self._registrar_desde_dict(det, camara_nombre=camara_nombre)
                return list(self.tracks.values())

            # Caso 3: Emparejar detecciones con tracks existentes mediante distancias euclidianas
            track_ids = list(self.tracks.keys())
            track_centroids = [(self.tracks[t_id].cx, self.tracks[t_id].cy) for t_id in track_ids]

            det_centroids = []
            for det in detecciones:
                bx, by, bw, bh = det["bbox"]
                det_centroids.append((int(bx + bw / 2), int(by + bh / 2)))

            # Matriz de distancias
            D = np.zeros((len(track_ids), len(detecciones)), dtype=np.float32)
            for i, (tcx, tcy) in enumerate(track_centroids):
                for j, (dcx, dcy) in enumerate(det_centroids):
                    D[i, j] = math.hypot(tcx - dcx, tcy - dcy)

            # Emparejamiento por distancia mínima
            rows = D.min(axis=1).argsort()
            cols = D.argmin(axis=1)[rows]

            used_rows = set()
            used_cols = set()

            for row, col in zip(rows, cols):
                if row in used_rows or col in used_cols:
                    continue

                dist = D[row, col]
                if dist > self.max_distance:
                    continue

                t_id = track_ids[row]
                det = detecciones[col]
                self.tracks[t_id].actualizar(
                    bbox=det["bbox"],
                    nombre=det.get("nombre"),
                    rol=det.get("rol"),
                    id_usuario=det.get("id_usuario"),
                    matricula=det.get("matricula"),
                    correo=det.get("correo"),
                    foto_referencia_url=det.get("foto_referencia_url"),
                    es_conocido=det.get("es_conocido"),
                    confianza=det.get("confianza"),
                    camara_nombre=camara_nombre
                )

                used_rows.add(row)
                used_cols.add(col)

            # Desaparecidos no emparejados
            unused_rows = set(range(len(track_ids))) - used_rows
            for row in unused_rows:
                t_id = track_ids[row]
                self.tracks[t_id].disappeared += 1
                if self.tracks[t_id].disappeared > self.max_disappeared:
                    self.desregistrar(t_id)

            # Nuevas detecciones no emparejadas -> Asignar nuevo ID
            unused_cols = set(range(len(detecciones))) - used_cols
            for col in unused_cols:
                self._registrar_desde_dict(detecciones[col], camara_nombre=camara_nombre)

            return list(self.tracks.values())

    def obtener_activos(self) -> List[PersonaRastreada]:
        with self._lock:
            # Retornar personas visibles recientemente (<= 3 frames disappeared)
            return [t for t in self.tracks.values() if t.disappeared <= 3]


class AforoManager:
    """
    Gestor global y centralizado del aforo del Laboratorio de Agronomía.
    Permite configurar la cámara fuente, la capacidad máxima nominal,
    y computar el aforo real contando a personas reconocidas y desconocidas con ID.
    """

    def __init__(self, face_engine_instance=None) -> None:
        self.face_engine = face_engine_instance
        self.trackers: Dict[int, AforoTrackerCamara] = {}
        self._lock = threading.RLock()

        # Configuración por defecto:
        # modo_camara: 'LABORATORIO' (Cámara 2 - Supervisión), 'ACCESO' (Cámara 1), o 'FUSION' (Ambas)
        self.modo_camara: str = "LABORATORIO"
        self.camara_id_especifica: int = 2  # Cámara 2 Tapo C200 - Mesas / Laboratorio
        self.aforo_maximo: int = 25
        self.ultimo_aforo_computado: int = 0
        self.entradas_acumuladas: int = 0
        self.salidas_acumuladas: int = 0

        # Inicializar trackers para las cámaras principales
        self.get_tracker(1)
        self.get_tracker(2)

        self._on_identificacion_callback: Optional[Callable[[Dict[str, Any]], None]] = None
        self._cooldown_bitacora: Dict[str, float] = {}
        self._last_infer_ts: Dict[int, float] = {}

    def set_identificacion_callback(self, callback: Callable[[Dict[str, Any]], None]) -> None:
        """Registra un callback desacoplado para persistir accesos y actualizar feedback en vivo."""
        self._on_identificacion_callback = callback

    def get_tracker(self, camara_id: int) -> AforoTrackerCamara:
        with self._lock:
            if camara_id not in self.trackers:
                self.trackers[camara_id] = AforoTrackerCamara(camara_id=camara_id)
            return self.trackers[camara_id]

    def actualizar_configuracion(
        self,
        modo_camara: Optional[str] = None,
        camara_id: Optional[int] = None,
        aforo_maximo: Optional[int] = None
    ) -> Dict[str, Any]:
        with self._lock:
            if modo_camara is not None:
                modo_normalizado = modo_camara.strip().upper()
                if modo_normalizado in ("LABORATORIO", "ACCESO", "FUSION"):
                    self.modo_camara = modo_normalizado
                    if self.modo_camara == "LABORATORIO":
                        self.camara_id_especifica = 2
                    elif self.modo_camara == "ACCESO":
                        self.camara_id_especifica = 1

            if camara_id is not None:
                self.camara_id_especifica = int(camara_id)

            if aforo_maximo is not None and aforo_maximo > 0:
                self.aforo_maximo = int(aforo_maximo)

            logger.info(f"Configuración de Aforo actualizada: Modo={self.modo_camara}, CámaraID={self.camara_id_especifica}, Máximo={self.aforo_maximo}")
            return self.obtener_estado_aforo()

    def procesar_fotograma_camara(
        self,
        camara_id: int,
        frame: np.ndarray,
        dibujar_hud: bool = True,
        camara_nombre: Optional[str] = None
    ) -> Tuple[np.ndarray, List[PersonaRastreada]]:
        """
        Procesa un fotograma de una cámara:
        1. Detecta todos los rostros/personas presentes (reconocidos y desconocidos).
        2. Actualiza el AforoTracker con IDs persistentes.
        3. Dibuja recuadros tácticos con ID y etiqueta.
        4. Dibuja el banner superior de aforo en tiempo real.
        """
        if frame is None or frame.size == 0 or self.face_engine is None:
            return frame, []

        display_frame = frame.copy()
        alto, ancho = display_frame.shape[:2]
        tracker = self.get_tracker(camara_id)
        ahora_loop = time.time()

        # Throttle de inferencia pesada (máx 4 veces/seg por cámara) para evitar colas de bloqueo
        if (ahora_loop - self._last_infer_ts.get(camara_id, 0.0)) < 0.25:
            personas_activas = tracker.obtener_activos()
        else:
            self._last_infer_ts[camara_id] = ahora_loop
            # 1. Detección multi-persona con YuNet (reescalado a <= 480px de ancho para <60ms)
            detecciones: List[Dict[str, Any]] = []

            try:
                escala_det = 1.0
                frame_det = display_frame
                if ancho > 480:
                    escala_det = 480.0 / float(ancho)
                    frame_det = cv2.resize(
                        display_frame,
                        (480, max(1, int(alto * escala_det))),
                        interpolation=cv2.INTER_AREA
                    )
                det_h, det_w = frame_det.shape[:2]

                with self.face_engine._lock:
                    self.face_engine.detector.setInputSize((det_w, det_h))
                    original_score = self.face_engine.detector.getScoreThreshold()
                    self.face_engine.detector.setScoreThreshold(0.42)
                    _, faces = self.face_engine.detector.detect(frame_det)
                    self.face_engine.detector.setScoreThreshold(original_score)

                if faces is not None and len(faces) > 0:
                    inv_escala = 1.0 / escala_det
                    for cara_raw in faces:
                        cara = cara_raw.copy()
                        if escala_det != 1.0:
                            cara[:14] = cara[:14] * inv_escala
                        fx, fy, fw, fh = int(cara[0]), int(cara[1]), int(cara[2]), int(cara[3])

                        # Limitar coordenadas al fotograma
                        fx = max(0, fx)
                        fy = max(0, fy)
                        fw = min(fw, ancho - fx)
                        fh = min(fh, alto - fy)

                        if fw < 18 or fh < 18:
                            continue

                        # Extraer embedding y verificar si está registrado
                        nombre_det = "Persona No Identificada"
                        rol_det = "Visitante / Alumno no registrado"
                        uid_det = None
                        mat_det = None
                        correo_det = None
                        foto_ref_det = None
                        es_ok = False
                        conf_pct = 0.0

                        try:
                            with self.face_engine._lock:
                                aligned = self.face_engine.recognizer.alignCrop(display_frame, cara)
                                feat_query = self.face_engine.recognizer.feature(aligned)

                                if self.face_engine.usuarios_en_memoria:
                                    mejor_u = None
                                    max_sim = -1.0
                                    for u in self.face_engine.usuarios_en_memoria:
                                        for vec in u.get("vectores", []):
                                            sim = self.face_engine.recognizer.match(feat_query, vec, cv2.FaceRecognizerSF_FR_COSINE)
                                            if sim > max_sim:
                                                max_sim = sim
                                                mejor_u = u

                                    conf_pct = round(max(0.0, min(100.0, float(max_sim) * 100.0)), 1)
                                    if max_sim >= self.face_engine.cosine_threshold and mejor_u is not None:
                                        uid_det = mejor_u["id"]
                                        mat_det = mejor_u.get("matricula")
                                        correo_det = mejor_u.get("correo")
                                        foto_ref_det = mejor_u.get("foto_referencia_url")
                                        nombre_det = mejor_u["nombre"]
                                        rol_det = mejor_u.get("rol", "Usuario")
                                        es_ok = True
                        except Exception:
                            pass

                        detecciones.append({
                            "bbox": (fx, fy, fw, fh),
                            "nombre": nombre_det,
                            "rol": rol_det,
                            "id_usuario": uid_det,
                            "matricula": mat_det,
                            "correo": correo_det,
                            "foto_referencia_url": foto_ref_det,
                            "es_conocido": es_ok,
                            "confianza": conf_pct
                        })
            except Exception as e_det:
                logger.warning(f"Excepción en detección multi-persona (cam={camara_id}): {e_det}")

            # 2. Actualizar el rastreador con IDs persistentes
            personas_activas = tracker.actualizar_frame(detecciones, camara_nombre=camara_nombre)

            # 2.5 Capturar recortes limpios en vivo y notificar accesos sin bloquear el stream
            ahora = time.time()
            for p in personas_activas:
                if p.disappeared > 0:
                    continue

                debe_refrescar_foto = p.necesita_captura or (ahora - p.ultima_captura_ts >= 3.0)
                debe_log_entrada = p.es_conocido and p.id_usuario is not None and not p.bitacora_registrada
                debe_log_desconocido = (not p.es_conocido) and p.total_frames >= 8 and not p.bitacora_registrada

                if debe_refrescar_foto or debe_log_entrada or debe_log_desconocido:
                    persist_event = False
                    cooldown_key = None
                    if debe_log_entrada:
                        cooldown_key = f"u_{camara_id}_{p.id_usuario}"
                        if ahora - self._cooldown_bitacora.get(cooldown_key, 0.0) >= 180.0:
                            persist_event = True
                    elif debe_log_desconocido:
                        cooldown_key = f"unk_{camara_id}"
                        if ahora - self._cooldown_bitacora.get(cooldown_key, 0.0) >= 120.0:
                            persist_event = True

                    live_url, event_url = _guardar_recorte_persona(
                        frame=frame,
                        bbox=p.bbox,
                        camara_id=camara_id,
                        track_id=p.track_id,
                        es_conocido=p.es_conocido,
                        persistir_evento=persist_event,
                        id_usuario=p.id_usuario
                    )
                    if live_url:
                        p.captura_url = live_url
                        p.ultima_captura_ts = ahora
                        p.necesita_captura = False
                    if event_url:
                        p.captura_persistente_url = event_url

                    if debe_log_entrada or debe_log_desconocido:
                        p.bitacora_registrada = True
                        if persist_event and cooldown_key:
                            self._cooldown_bitacora[cooldown_key] = ahora
                        self._notificar_identificacion(p, persistir_db=persist_event)

        # 3. Dibujar bounding boxes con IDs únicos persistentes
        if dibujar_hud:
            for p in personas_activas:
                if p.disappeared > 1:
                    continue  # Si parpadeó un fotograma, no dibujar para evitar ruido visual

                x, y, w, h = p.bbox
                es_autorizado = p.es_conocido
                color_borde = (0, 220, 115) if es_autorizado else (0, 180, 255)  # Verde esmeralda o Ámbar

                # Bounding box con retículas en esquinas
                cv2.rectangle(display_frame, (x, y), (x + w, y + h), color_borde, 2)
                _dibujar_reticulas_esquinas(display_frame, x, y, w, h, color_borde)

                # Etiqueta sobre la persona con ID persistente
                if es_autorizado:
                    etiqueta = f"[ID #{p.track_id}] {p.nombre} ({p.confianza:.0f}%)"
                else:
                    etiqueta = f"[ID #{p.track_id}] Desconocido / No Registrado"

                (tw, th), _ = cv2.getTextSize(etiqueta, cv2.FONT_HERSHEY_SIMPLEX, 0.48, 1)
                banner_y = max(0, y - th - 10)
                cv2.rectangle(display_frame, (x, banner_y), (x + tw + 12, y), color_borde, -1)
                cv2.putText(
                    display_frame,
                    etiqueta,
                    (x + 6, y - 5),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.46,
                    (15, 20, 25) if es_autorizado else (10, 15, 20),
                    1,
                    cv2.LINE_AA
                )

                # Punto central de seguimiento
                cv2.circle(display_frame, (p.cx, p.cy), 4, color_borde, -1)

            # 4. Banner superior de Aforo en Tiempo Real (HUD Superior)
            conteo_actual = self.obtener_conteo_camara(camara_id)
            _dibujar_banner_aforo(display_frame, conteo_actual, self.aforo_maximo, camara_id)

        # Actualizar aforo global si esta cámara es la fuente activa
        if (self.modo_camara == "LABORATORIO" and camara_id == 2) or \
           (self.modo_camara == "ACCESO" and camara_id == 1) or \
           (self.modo_camara == "FUSION"):
            self._recalcular_aforo_global()

        return display_frame, personas_activas

    def obtener_conteo_camara(self, camara_id: int) -> int:
        tracker = self.get_tracker(camara_id)
        return len(tracker.obtener_activos())

    def _recalcular_aforo_global(self) -> int:
        with self._lock:
            if self.modo_camara == "LABORATORIO":
                tracker = self.trackers.get(2)
                total = len(tracker.obtener_activos()) if tracker else 0
            elif self.modo_camara == "ACCESO":
                tracker = self.trackers.get(1)
                total = len(tracker.obtener_activos()) if tracker else 0
            else:
                # Modo FUSIÓN: Sumar personas únicas
                tracker_1 = self.trackers.get(1)
                tracker_2 = self.trackers.get(2)
                total_1 = len(tracker_1.obtener_activos()) if tracker_1 else 0
                total_2 = len(tracker_2.obtener_activos()) if tracker_2 else 0
                total = max(total_1, total_2) + int(min(total_1, total_2) * 0.5)

            if total > self.ultimo_aforo_computado:
                self.entradas_acumuladas += (total - self.ultimo_aforo_computado)
            elif total < self.ultimo_aforo_computado:
                self.salidas_acumuladas += (self.ultimo_aforo_computado - total)

            self.ultimo_aforo_computado = total
            return total

    def obtener_estado_aforo(self) -> Dict[str, Any]:
        with self._lock:
            actual = self.ultimo_aforo_computado
            maximo = self.aforo_maximo
            ratio = (actual / maximo) if maximo > 0 else 0.0
            pct = round(ratio * 100, 1)

            if actual > maximo:
                estado = "SOBRECUPO"
            elif actual >= (maximo * 0.8):
                estado = "ALTO_AFORO"
            else:
                estado = "SEGURO"

            # Detalle de personas activas según modo seleccionado
            if self.modo_camara == "LABORATORIO":
                tracker = self.trackers.get(2)
                activas = tracker.obtener_activos() if tracker else []
                cam_nombre = "Cámara 2 — Laboratorio Mesas"
                cam_id = 2
            elif self.modo_camara == "ACCESO":
                tracker = self.trackers.get(1)
                activas = tracker.obtener_activos() if tracker else []
                cam_nombre = "Cámara 1 — Puerta de Acceso"
                cam_id = 1
            else:
                t1 = self.trackers.get(1)
                t2 = self.trackers.get(2)
                activas = (t1.obtener_activos() if t1 else []) + (t2.obtener_activos() if t2 else [])
                cam_nombre = "Fusión Multicámara (Lab + Acceso)"
                cam_id = 0

            reconocidos = [p for p in activas if p.es_conocido]
            desconocidos = [p for p in activas if not p.es_conocido]

            # Recopilar sujetos activos en TODAS las cámaras para panel VMS lateral
            todas_activas: List[PersonaRastreada] = []
            for trk in self.trackers.values():
                todas_activas.extend(trk.obtener_activos())
            todas_activas.sort(key=lambda p: (not p.es_conocido, -p.last_seen, p.track_id))

            return {
                "aforo_actual": actual,
                "aforo_maximo": maximo,
                "porcentaje_ocupacion": pct,
                "estado": estado,
                "alerta_critica": actual >= (maximo * 0.8),
                "modo_camara": self.modo_camara,
                "camara_activa_id": cam_id,
                "camara_activa_nombre": cam_nombre,
                "total_reconocidos": len(reconocidos),
                "total_desconocidos": len(desconocidos),
                "entradas_hoy": self.entradas_acumuladas,
                "salidas_hoy": self.salidas_acumuladas,
                "personas_presentes": [p.to_dict() for p in activas],
                "personas_monitoreo": [p.to_dict() for p in todas_activas],
            }

    def _notificar_identificacion(self, p: PersonaRastreada, persistir_db: bool = True) -> None:
        cb = self._on_identificacion_callback
        if cb is None:
            return
        payload = {
            "track_id": p.track_id,
            "id_usuario": p.id_usuario,
            "matricula": p.matricula,
            "nombre": p.nombre,
            "rol": p.rol,
            "correo": p.correo,
            "es_conocido": p.es_conocido,
            "confianza": p.confianza,
            "camara_id": p.camara_id,
            "camara_nombre": p.camara_nombre,
            "foto_referencia_url": p.foto_referencia_url,
            "captura_url": p.captura_persistente_url or p.captura_url,
            "persistir_db": persistir_db,
            "timestamp": datetime.now().strftime("%H:%M:%S"),
            "epoch": time.time(),
        }
        threading.Thread(target=cb, args=(payload,), daemon=True).start()


def _guardar_recorte_persona(
    frame: np.ndarray,
    bbox: Tuple[int, int, int, int],
    camara_id: int,
    track_id: int,
    es_conocido: bool,
    persistir_evento: bool = False,
    id_usuario: Optional[int] = None,
) -> Tuple[Optional[str], Optional[str]]:
    """
    Genera un recorte encuadrado limpio del sujeto detectado con su marco de detección
    estilo VMS y lo guarda como miniatura en /static/capturas/.
    """
    try:
        h_img, w_img = frame.shape[:2]
        fx, fy, fw, fh = bbox
        pad_x = int(fw * 0.45)
        pad_top = int(fh * 0.35)
        pad_bot = int(fh * 0.65)

        x1 = max(0, fx - pad_x)
        y1 = max(0, fy - pad_top)
        x2 = min(w_img, fx + fw + pad_x)
        y2 = min(h_img, fy + fh + pad_bot)

        if x2 - x1 < 20 or y2 - y1 < 20:
            return None, None

        crop = frame[y1:y2, x1:x2].copy()
        color_borde = (115, 220, 0) if es_conocido else (0, 180, 255)
        cv2.rectangle(crop, (fx - x1, fy - y1), (fx - x1 + fw, fy - y1 + fh), color_borde, 2)

        ch, cw = crop.shape[:2]
        if cw > 320:
            scale = 320.0 / float(cw)
            crop = cv2.resize(crop, (320, max(1, int(ch * scale))), interpolation=cv2.INTER_AREA)

        live_name = f"live_c{camara_id}_t{track_id}.jpg"
        live_path = CAPTURAS_DIR / live_name
        cv2.imwrite(str(live_path), crop, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
        live_url = f"/static/capturas/{live_name}?v={int(time.time() * 10)}"

        event_url = None
        if persistir_evento:
            ts_tag = int(time.time() * 1000)
            uid_tag = id_usuario if id_usuario is not None else 0
            event_name = f"acc_{ts_tag}_c{camara_id}_t{track_id}_u{uid_tag}.jpg"
            event_path = CAPTURAS_DIR / event_name
            cv2.imwrite(str(event_path), crop, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
            event_url = f"/static/capturas/{event_name}"

        return live_url, event_url
    except Exception:
        return None, None


def _dibujar_reticulas_esquinas(img, x, y, w, h, color, d=10):
    """Dibuja esquinas HUD tácticas en los recuadros."""
    # Top-Left
    cv2.line(img, (x, y), (x + d, y), color, 2)
    cv2.line(img, (x, y), (x, y + d), color, 2)
    # Top-Right
    cv2.line(img, (x + w, y), (x + w - d, y), color, 2)
    cv2.line(img, (x + w, y), (x + w, y + d), color, 2)
    # Bottom-Left
    cv2.line(img, (x, y + h), (x + d, y + h), color, 2)
    cv2.line(img, (x, y + h), (x, y + h - d), color, 2)
    # Bottom-Right
    cv2.line(img, (x + w, y + h), (x + w - d, y + h), color, 2)
    cv2.line(img, (x + w, y + h), (x + w, y + h - d), color, 2)


def _dibujar_banner_aforo(frame, actual: int, maximo: int, cam_id: int):
    """Dibuja un banner HUD moderno en la parte superior con el aforo y la cámara."""
    ancho = frame.shape[1]
    banner_h = 32

    pct = ((actual / maximo) * 100) if maximo > 0 else 0
    if actual > maximo:
        bg_color = (15, 20, 180)  # Rojo alerta
        tag_status = "SOBRECUPO CRITICO"
    elif actual >= (maximo * 0.8):
        bg_color = (20, 130, 210)  # Ámbar
        tag_status = "ALTO AFORO"
    else:
        bg_color = (20, 28, 25)  # Oscuro esmeralda
        tag_status = "AFORO SEGURO"

    # Franja superior semitransparente
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (ancho, banner_h), bg_color, -1)
    cv2.addWeighted(overlay, 0.82, frame, 0.18, 0, frame)

    # Texto de aforo
    cam_tag = "LABORATORIO (MESAS)" if cam_id == 2 else "PUERTA DE ACCESO"
    texto = f"AFORO EN TIEMPO REAL: {actual}/{maximo} PERSONAS ({pct:.0f}%) | {tag_status} | CAM: {cam_tag}"
    cv2.putText(frame, texto, (12, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (255, 255, 255), 1, cv2.LINE_AA)

    # Punto indicador
    color_dot = (0, 50, 230) if actual > maximo else ((0, 200, 255) if actual >= maximo * 0.8 else (0, 230, 120))
    cv2.circle(frame, (ancho - 18, 16), 5, color_dot, -1)


# Instancia única compartida del gestor de aforo
from vision.face_engine import face_engine
aforo_manager = AforoManager(face_engine_instance=face_engine)
