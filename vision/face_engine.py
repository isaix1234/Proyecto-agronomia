"""
=============================================================================
MOTOR BIOMÉTRICO DE RECONOCIMIENTO FACIAL EN TIEMPO REAL
Proyecto E9: Laboratorio de Agronomía
=============================================================================
Utiliza modelos neuronales nativos de OpenCV (YuNet para detección facial
y SFace para extracción de embeddings y verificación facial).
Soporta agrupamiento multi-vectorial (múltiples ángulos/distancias por usuario)
para máxima robustez perimetral en la puerta de acceso.
"""

import os
import io
import json
import logging
import threading
from pathlib import Path
from typing import Optional, Tuple, List, Dict, Union
import cv2
import numpy as np
from PIL import Image, ImageOps

logger = logging.getLogger("FaceBiometricEngine")
if not logger.handlers:
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter("[%(asctime)s] [FaceEngine] %(message)s", datefmt="%H:%M:%S"))
    logger.addHandler(h)
    logger.setLevel(logging.INFO)

# Rutas predeterminadas de los modelos ONNX
MODELS_DIR = Path(__file__).resolve().parent / "models"
YUNET_PATH = MODELS_DIR / "face_detection_yunet_2023mar.onnx"
SFACE_PATH = MODELS_DIR / "face_recognition_sface_2021dec.onnx"


class FaceBiometricEngine:
    """
    Motor biométrico de visión artificial que administra en memoria los descriptores
    faciales multi-vectoriales de usuarios autorizados e identifica rostros en tiempo real.
    """

    def __init__(
        self,
        yunet_path: Union[str, Path] = YUNET_PATH,
        sface_path: Union[str, Path] = SFACE_PATH,
        cosine_threshold: float = 0.363,  # Umbral estándar OpenCV SFace (FAR = 0.001)
        conf_detection_threshold: float = 0.60
    ) -> None:
        """
        Inicializa detector YuNet y reconocedor SFace.
        
        :param cosine_threshold: Umbral de similitud coseno (SFace estándar: 0.363).
        :param conf_detection_threshold: Umbral de confianza para detección facial.
        """
        self.yunet_path = Path(yunet_path)
        self.sface_path = Path(sface_path)
        self.cosine_threshold = cosine_threshold
        self.conf_threshold = conf_detection_threshold
        self._lock = threading.Lock()

        if not self.yunet_path.exists():
            raise FileNotFoundError(f"No se encontró el modelo YuNet en: {self.yunet_path}")
        if not self.sface_path.exists():
            raise FileNotFoundError(f"No se encontró el modelo SFace en: {self.sface_path}")

        # Instanciar modelos neuronales con OpenCV
        logger.info("Cargando detector YuNet y descriptor SFace...")
        self.detector = cv2.FaceDetectorYN_create(
            str(self.yunet_path),
            "",
            (320, 320),
            score_threshold=self.conf_threshold,
            nms_threshold=0.3,
            top_k=5000
        )
        self.recognizer = cv2.FaceRecognizerSF_create(str(self.sface_path), "")
        logger.info("[OK] Modelos biométricos inicializados con éxito.")

        # Caché en memoria de usuarios registrados:
        # [{ "id": 1, "nombre": "...", "rol": "...", "vectores": [np.ndarray, np.ndarray, ...] }]
        self.usuarios_en_memoria: List[Dict] = []

    def cargar_usuarios_activos(self, usuarios_list: List[Dict]) -> int:
        """
        Carga o actualiza en memoria los vectores faciales de los usuarios activos.
        Admite tanto un solo vector [128 floats] como múltiples vectores [[128 floats], ...].
        """
        cargados = 0
        total_vectores = 0
        nueva_cache = []

        for u in usuarios_list:
            if not u.get("activo", True):
                continue

            vec_raw = u.get("vector_facial")
            if not vec_raw:
                continue

            try:
                if isinstance(vec_raw, str):
                    parsed = json.loads(vec_raw)
                else:
                    parsed = vec_raw

                vectores_np: List[np.ndarray] = []

                # Caso 1: Lista de listas (multi-vector: múltiples fotos/ángulos)
                if isinstance(parsed, list) and len(parsed) > 0 and isinstance(parsed[0], list):
                    for v in parsed:
                        if len(v) == 128:
                            vectores_np.append(np.array(v, dtype=np.float32).reshape(1, -1))
                # Caso 2: Lista simple (un solo vector de 128 floats)
                elif isinstance(parsed, list) and len(parsed) == 128:
                    vectores_np.append(np.array(parsed, dtype=np.float32).reshape(1, -1))

                if vectores_np:
                    nueva_cache.append({
                        "id": u["id"],
                        "matricula": u.get("matricula"),
                        "nombre": u.get("nombre_completo", "Sin Nombre"),
                        "rol": u.get("rol_nombre", "Usuario"),
                        "correo": u.get("correo"),
                        "foto_referencia_url": u.get("foto_referencia_url"),
                        "vectores": vectores_np
                    })
                    cargados += 1
                    total_vectores += len(vectores_np)
            except Exception as e:
                logger.warning(f"Error parseando vector facial para usuario {u.get('id')}: {e}")

        self.usuarios_en_memoria = nueva_cache
        logger.info(f"Caché biométrica sincronizada: {cargados} usuarios activos ({total_vectores} vectores de referencia en memoria).")
        return cargados

    def _decodificar_frame(self, imagen_input: Union[bytes, str, Path, np.ndarray]) -> Optional[np.ndarray]:
        """
        Convierte diferentes formatos de entrada a una matriz NumPy BGR,
        respetando la orientación EXIF de cámaras móviles (Android/iOS).
        """
        if isinstance(imagen_input, (str, Path)):
            ruta = str(imagen_input)
            if not os.path.exists(ruta):
                return None
            try:
                with open(ruta, "rb") as f:
                    raw_bytes = f.read()
                pil_img = ImageOps.exif_transpose(Image.open(io.BytesIO(raw_bytes)))
                return cv2.cvtColor(np.array(pil_img.convert("RGB")), cv2.COLOR_RGB2BGR)
            except Exception:
                return cv2.imread(ruta)
        elif isinstance(imagen_input, (bytes, bytearray)):
            try:
                pil_img = ImageOps.exif_transpose(Image.open(io.BytesIO(imagen_input)))
                return cv2.cvtColor(np.array(pil_img.convert("RGB")), cv2.COLOR_RGB2BGR)
            except Exception:
                nparr = np.frombuffer(imagen_input, np.uint8)
                return cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        elif isinstance(imagen_input, np.ndarray):
            return imagen_input.copy()
        return None

    def _detectar_con_rotacion(
        self,
        frame: np.ndarray,
        min_score: Optional[float] = None,
    ) -> Tuple[Optional[np.ndarray], np.ndarray]:
        """
        Ejecuta YuNet sobre el fotograma original y, si no detecta rostro (por ejemplo si el
        sensor móvil guardó rotación física sin EXIF), prueba rotaciones de 90°/270°/180°.
        """
        rotaciones = [
            None,
            cv2.ROTATE_90_CLOCKWISE,
            cv2.ROTATE_90_COUNTERCLOCKWISE,
            cv2.ROTATE_180,
        ]
        score_usar = min_score if min_score is not None else self.conf_threshold

        with self._lock:
            orig_thresh = self.detector.getScoreThreshold()
            self.detector.setScoreThreshold(score_usar)
            try:
                for rot in rotaciones:
                    cand = frame if rot is None else cv2.rotate(frame, rot)
                    alto, ancho = cand.shape[:2]
                    self.detector.setInputSize((ancho, alto))
                    _, faces = self.detector.detect(cand)
                    if faces is not None and len(faces) > 0:
                        return faces, cand
            finally:
                self.detector.setScoreThreshold(orig_thresh)
        return None, frame

    def analizar_posicion_rostro(self, frame: np.ndarray) -> Dict:
        """
        Analiza si el rostro está bien centrado, muy lejos o muy cerca para guiar al usuario.
        """
        if frame is None or frame.size == 0:
            return {"detectado": False, "calidad": "sin_rostro", "mensaje": "Sin señal de video", "bbox": None}

        alto, ancho = frame.shape[:2]
        with self._lock:
            self.detector.setInputSize((ancho, alto))
            _, faces = self.detector.detect(frame)

        if faces is None or len(faces) == 0:
            return {"detectado": False, "calidad": "sin_rostro", "mensaje": "Colócate frente a la cámara", "bbox": None}

        cara = faces[0]
        if len(faces) > 1:
            cara = max(faces, key=lambda f: (f[2] * f[3]) * f[14])

        x, y, w, h = int(cara[0]), int(cara[1]), int(cara[2]), int(cara[3])
        ancho_rel = w / ancho

        if ancho_rel < 0.14:
            return {
                "detectado": True,
                "calidad": "muy_lejos",
                "mensaje": "Acércate un poco más a la cámara",
                "bbox": {"x": x, "y": y, "w": w, "h": h}
            }
        elif ancho_rel > 0.65:
            return {
                "detectado": True,
                "calidad": "muy_cerca",
                "mensaje": "Aléjate un poco de la cámara",
                "bbox": {"x": x, "y": y, "w": w, "h": h}
            }
        else:
            return {
                "detectado": True,
                "calidad": "optimo",
                "mensaje": "Posición adecuada. Mantén la pose",
                "bbox": {"x": x, "y": y, "w": w, "h": h}
            }

    def encuadrar_rostro(
        self,
        frame: np.ndarray,
        margen: float = 0.55,
        target_size: Optional[Tuple[int, int]] = (480, 480),
        min_conf: float = 0.35,
        dibujar_reticula: bool = False
    ) -> Tuple[bool, np.ndarray, Optional[Dict]]:
        """
        Detecta el rostro principal en el fotograma y genera un encuadre
        centrado exclusivamente en el rostro y hombros (estilo fotografía de credencial/biométrica).
        
        :param frame: Fotograma BGR completo (e.g. 1280x720 de Tapo C200).
        :param margen: Proporción de margen alrededor de la cara (0.55 = 55% extra alrededor).
        :param target_size: Tamaño final del encuadre (ancho, alto). Si es None, no reescala.
        :param min_conf: Umbral mínimo de confianza para detección facial.
        :param dibujar_reticula: Si es True, dibuja una retícula biométrica sutil en el recorte.
        :return: (detectado, imagen_encuadrada, bbox_info)
        """
        if frame is None or frame.size == 0:
            return False, frame, None

        alto, ancho = frame.shape[:2]
        with self._lock:
            self.detector.setInputSize((ancho, alto))
            original_thresh = self.detector.getScoreThreshold()
            self.detector.setScoreThreshold(min_conf)
            _, faces = self.detector.detect(frame)
            self.detector.setScoreThreshold(original_thresh)

        if faces is None or len(faces) == 0:
            return False, frame.copy(), None

        # Seleccionar rostro con mayor área/confianza
        cara = faces[0]
        if len(faces) > 1:
            cara = max(faces, key=lambda f: (f[2] * f[3]) * f[14])

        x, y, w, h = float(cara[0]), float(cara[1]), float(cara[2]), float(cara[3])
        conf = float(cara[14])
        cx = x + w / 2.0
        cy = y + h / 2.0

        # Dimensión del encuadre cuadrado
        face_size = max(w, h)
        crop_dim = int(face_size * (1.0 + margen * 2.0))
        # Limitar para que no sea menor a 200px ni mayor que las dimensiones del frame
        crop_dim = max(crop_dim, 200)
        crop_dim = min(crop_dim, alto, ancho)

        # Centro vertical con ligero desplazamiento hacia arriba para dar espacio al mentón/cuello
        y_center = cy - (face_size * 0.12)

        x1 = int(cx - crop_dim / 2.0)
        y1 = int(y_center - crop_dim / 2.0)
        x2 = x1 + crop_dim
        y2 = y1 + crop_dim

        # Ajuste de bordes manteniendo la dimensión de recorte
        if x1 < 0:
            x2 = min(ancho, x2 - x1)
            x1 = 0
        if y1 < 0:
            y2 = min(alto, y2 - y1)
            y1 = 0
        if x2 > ancho:
            x1 = max(0, x1 - (x2 - ancho))
            x2 = ancho
        if y2 > alto:
            y1 = max(0, y1 - (y2 - alto))
            y2 = alto

        crop = frame[y1:y2, x1:x2].copy()

        if dibujar_reticula:
            # Dibujar esquinas tipo retícula biométrica de encuadre en el recorte
            ch, cw = crop.shape[:2]
            c_color = (0, 220, 115)  # Verde esmeralda
            line_len = int(cw * 0.08)
            t = 2
            # Esquina superior izquierda
            cv2.line(crop, (10, 10), (10 + line_len, 10), c_color, t)
            cv2.line(crop, (10, 10), (10, 10 + line_len), c_color, t)
            # Esquina superior derecha
            cv2.line(crop, (cw - 10, 10), (cw - 10 - line_len, 10), c_color, t)
            cv2.line(crop, (cw - 10, 10), (cw - 10, 10 + line_len), c_color, t)
            # Esquina inferior izquierda
            cv2.line(crop, (10, ch - 10), (10 + line_len, ch - 10), c_color, t)
            cv2.line(crop, (10, ch - 10), (10, ch - 10 - line_len), c_color, t)
            # Esquina inferior derecha
            cv2.line(crop, (cw - 10, ch - 10), (cw - 10 - line_len, ch - 10), c_color, t)
            cv2.line(crop, (cw - 10, ch - 10), (cw - 10, ch - 10 - line_len), c_color, t)

            # Etiqueta de encuadre activo
            cv2.putText(crop, "ENCUADRE FACIAL ACTIVO", (14, ch - 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45, c_color, 1, cv2.LINE_AA)

        if target_size and crop.shape[0] > 0 and crop.shape[1] > 0:
            crop = cv2.resize(crop, target_size, interpolation=cv2.INTER_LANCZOS4)

        info = {
            "x": int(x), "y": int(y), "w": int(w), "h": int(h),
            "cx": float(cx), "cy": float(cy),
            "confianza": float(conf),
            "crop_coords": [x1, y1, x2, y2]
        }
        return True, crop, info

    def registrar_rostro(
        self,
        imagen_input: Union[bytes, str, Path, np.ndarray],
        min_score: Optional[float] = None,
    ) -> Tuple[bool, Optional[List[float]], Optional[np.ndarray], Optional[str]]:
        """
        Procesa una fotografía, detecta el rostro (con corrección automática de orientación),
        recorta y calcula el vector biométrico característico.
        """
        frame = self._decodificar_frame(imagen_input)
        if frame is None or frame.size == 0:
            return False, None, None, "No se pudo decodificar la imagen suministrada."

        faces, frame_ok = self._detectar_con_rotacion(frame, min_score=min_score)
        if faces is None or len(faces) == 0:
            return False, None, None, "No se detectó ningún rostro en la imagen suministrada."

        mejor_cara = faces[0]
        if len(faces) > 1:
            mejor_cara = max(faces, key=lambda f: (f[2] * f[3]) * f[14])

        with self._lock:
            aligned_face = self.recognizer.alignCrop(frame_ok, mejor_cara)
            feature_vector = self.recognizer.feature(aligned_face)

        vector_lista = feature_vector.flatten().tolist()
        return True, vector_lista, aligned_face, None

    def validar_rafaga_yunet(
        self,
        imagenes_list: List[Union[bytes, str, Path, np.ndarray]],
        paso: int = 1,
        min_detectadas: Optional[int] = None,
    ) -> Dict:
        """
        Verifica con YuNet si los fotogramas capturados en una ráfaga contienen un rostro
        claro y dentro del rango mínimo de tamaño/confianza.
        Ajusta la tolerancia para giros laterales (pasos 2 y 3) y corrige orientación móvil.
        """
        total = len(imagenes_list)
        if total == 0:
            return {
                "valido": False,
                "detectadas": 0,
                "total": 0,
                "requeridas": 1,
                "requiere_reescaneo": True,
                "mensaje": "No se recibieron fotografías. Repite el escaneo.",
            }

        es_lateral = paso in (2, 3)
        min_score = 0.45 if es_lateral else 0.52
        requeridas = (
            min_detectadas
            if min_detectadas is not None
            else (max(1, total // 2) if es_lateral else max(1, (total * 2 + 2) // 3))
        )
        detectadas = 0
        muy_lejos = 0

        for img in imagenes_list:
            frame = self._decodificar_frame(img)
            if frame is None or frame.size == 0:
                continue

            faces, frame_ok = self._detectar_con_rotacion(frame, min_score=min_score)
            if faces is not None and len(faces) > 0:
                ancho = frame_ok.shape[1]
                cara = max(faces, key=lambda f: (f[2] * f[3]) * f[14]) if len(faces) > 1 else faces[0]
                ancho_rel = float(cara[2]) / float(ancho)
                if ancho_rel < 0.08:
                    muy_lejos += 1
                else:
                    detectadas += 1

        valido = detectadas >= requeridas
        if valido:
            mensaje = f"Detección YuNet válida ({detectadas}/{total} tomas)."
        elif muy_lejos > 0 and detectadas == 0:
            mensaje = f"Rostro muy lejos ({detectadas}/{total} válidas). Acércate y repite el escaneo."
        else:
            pista = "gira un poco menos la cabeza" if es_lateral else "mira al centro con buena luz"
            mensaje = (
                f"YuNet perdió la detección ({detectadas}/{total} válidas, mín. {requeridas}). "
                f"Repite este escaneo y {pista}."
            )

        return {
            "valido": valido,
            "detectadas": detectadas,
            "total": total,
            "requeridas": requeridas,
            "requiere_reescaneo": not valido,
            "mensaje": mensaje,
        }

    def registrar_rostros_multiples(
        self,
        imagenes_list: List[Union[bytes, str, Path, np.ndarray]],
        min_validos: Optional[int] = None,
    ) -> Tuple[bool, List[List[float]], List[np.ndarray], List[str]]:
        """
        Procesa una serie de fotografías (frente, perfiles, inclinaciones, distancias),
        extrayendo el vector de 128-d de cada fotograma válido.
        Si demasiadas tomas fueron rechazadas por YuNet, exige repetir el escaneo.
        """
        vectores_validos: List[List[float]] = []
        recortes_validos: List[np.ndarray] = []
        errores: List[str] = []

        for idx, img in enumerate(imagenes_list):
            # Las primeras tomas son frontales (0.52); las siguientes pueden ser semi-perfiles (0.45)
            score_paso = 0.52 if idx < 6 else 0.45
            ok, vec, crop, err = self.registrar_rostro(img, min_score=score_paso)
            if ok and vec is not None:
                vectores_validos.append(vec)
                if crop is not None:
                    recortes_validos.append(crop)
            else:
                errores.append(f"Foto #{idx + 1}: {err}")

        total = len(imagenes_list)
        umbral_min = min_validos if min_validos is not None else (max(4, total // 2) if total >= 6 else 1)

        if len(vectores_validos) >= umbral_min:
            logger.info(f"Registro multi-ángulo completado: {len(vectores_validos)} vectores extraídos de {total} fotos.")
            return True, vectores_validos, recortes_validos, errores
        elif len(vectores_validos) == 0:
            msg = "YuNet no detectó un rostro claro en ninguna fotografía. Repite el escaneo."
            return False, [], [], [msg] + errores
        else:
            msg = (
                f"YuNet rechazó demasiadas tomas ({len(vectores_validos)}/{total} válidas, "
                f"se requieren al menos {umbral_min}). Repite el escaneo con mejor encuadre."
            )
            return False, [], [], [msg] + errores

    def identificar_rostro(
        self,
        frame: np.ndarray
    ) -> Tuple[Optional[int], str, str, float, Optional[Dict]]:
        """
        Busca y compara rostros presentes en el fotograma contra todos los vectores
        de los usuarios registrados (máxima certidumbre por ángulo/distancia).

        :param frame: Fotograma BGR proveniente de la cámara.
        :return: (usuario_id, nombre, rol, nivel_confianza_pct, bounding_box_dict)
                 Si no coincide retorna (None, 'DESCONOCIDO', 'Intruso/No Registrado', score, bbox)
                 Si no hay caras retorna (None, 'SIN_ROSTRO', '', 0.0, None)
        """
        if frame is None or frame.size == 0:
            return None, "SIN_ROSTRO", "", 0.0, None

        alto, ancho = frame.shape[:2]
        with self._lock:
            self.detector.setInputSize((ancho, alto))
            _, faces = self.detector.detect(frame)

            if faces is None or len(faces) == 0:
                return None, "SIN_ROSTRO", "", 0.0, None

            cara = faces[0]
            if len(faces) > 1:
                cara = max(faces, key=lambda f: (f[2] * f[3]) * f[14])

            x, y, w, h = int(cara[0]), int(cara[1]), int(cara[2]), int(cara[3])
            score_det = float(cara[14])
            bbox = {"x": x, "y": y, "w": w, "h": h, "score_det": round(score_det, 2)}

            aligned = self.recognizer.alignCrop(frame, cara)
            feat_query = self.recognizer.feature(aligned)

        if not self.usuarios_en_memoria:
            return None, "DESCONOCIDO", "Intruso/No Registrado", 0.0, bbox

        mejor_usuario = None
        max_similitud = -1.0

        # Comparar con cada usuario registrado evaluando el mejor ángulo de su cluster
        for u in self.usuarios_en_memoria:
            vectores = u.get("vectores", [])
            max_sim_u = -1.0

            for vec in vectores:
                sim = self.recognizer.match(feat_query, vec, cv2.FaceRecognizerSF_FR_COSINE)
                if sim > max_sim_u:
                    max_sim_u = sim

            if max_sim_u > max_similitud:
                max_similitud = max_sim_u
                mejor_usuario = u

        confianza_pct = round(max(0.0, min(100.0, float(max_similitud) * 100.0)), 1)

        # Evaluar contra el umbral de coincidencia SFace (0.363)
        if max_similitud >= self.cosine_threshold and mejor_usuario is not None:
            return (
                mejor_usuario["id"],
                mejor_usuario["nombre"],
                mejor_usuario["rol"],
                confianza_pct,
                bbox
            )
        else:
            return (
                None,
                "DESCONOCIDO",
                "Intruso/No Registrado",
                confianza_pct,
                bbox
            )


# Instancia única (Singleton) del motor para ser compartida en la aplicación
face_engine = FaceBiometricEngine()
