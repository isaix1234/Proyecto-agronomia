"""
=============================================================================
MOTOR DE SUPERVISIÓN PERIMETRAL POR COLORIMETRÍA Y MARCADORES ARUCO
Proyecto E9: Plataforma de Bioseguridad y Monitoreo — Laboratorio Agronomía
=============================================================================
Implementa:
1. Detección fiduciaria ArUco (DICT_4X4_50) con delimitación de áreas virtuales.
2. Mapeo de rangos de IDs:
   - Verde (1-10): Teoría / Tránsito libre (0, 255, 0)
   - Amarillo (11-20): Análisis técnico de suelos y pH (0, 255, 255)
   - Rojo (21-30): Cabina de bioseguridad / microbiología crítica (0, 0, 255)
3. Expansión cuadrangular de polígonos translúcidos sobre la superficie de mesas.
4. Caché inercial ante sabotaje u oclusión física (>3s) con alerta parpadeante.
5. Detección de presencia humana (HOG / detector liviano de siluetas) y verificación
   punto-polígono con cv2.pointPolygonTest.
6. Registro transaccional en PostgreSQL (alertas_seguridad) con captura de evidencia
   en backend/static/capturas/ ante intrusiones a la Zona Roja.
=============================================================================
"""

import os
import sys
import time
import logging
import threading
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any, Union

import cv2
import numpy as np

# Configuración de logging
logger = logging.getLogger("ArucoZonesEngine")
if not logger.handlers:
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter("[%(asctime)s] [ArucoEngine] %(message)s", datefmt="%H:%M:%S"))
    logger.addHandler(h)
    logger.setLevel(logging.INFO)

# Raíz del proyecto
DIRECTORIO_RAIZ = Path(__file__).resolve().parent.parent
DIR_CAPTURAS = DIRECTORIO_RAIZ / "backend" / "static" / "capturas"
DIR_CAPTURAS.mkdir(parents=True, exist_ok=True)

DIR_ARUCO_STATIC = DIRECTORIO_RAIZ / "backend" / "static" / "aruco"
DIR_ARUCO_STATIC.mkdir(parents=True, exist_ok=True)

MODELS_DIR = Path(__file__).resolve().parent / "models"
YUNET_PATH = MODELS_DIR / "face_detection_yunet_2023mar.onnx"

# Importaciones opcionales seguras del backend
try:
    from backend.database import get_db_context
    from backend.models.oltp_models import AlertaSeguridad, Zona, Usuario
except Exception:
    get_db_context = None
    AlertaSeguridad = None
    Zona = None
    Usuario = None

try:
    from vision.speaker_engine import speaker_engine
except Exception:
    speaker_engine = None


class ArucoZonesEngine:
    """
    Motor integral de supervisión de zonas de trabajo de laboratorio mediante
    marcadores ArUco, colorimetría, tolerancia a sabotaje y control de intrusión.
    """

    # Definición de rangos cromáticos y bioseguridad según PROJECT_CONTEXT.md
    ZONAS_CONFIG = {
        "VERDE": {
            "id_zona": 1,
            "color_nombre": "Verde",
            "codigo_color": "Verde_Teoria",
            "nombre": "Área Teórica y Casilleros",
            "rango_ids": range(1, 11),
            "color_bgr": (0, 255, 0),        # Verde brillante
            "nivel_riesgo": "Bajo",
            "es_critica": False
        },
        "AMARILLO": {
            "id_zona": 2,
            "color_nombre": "Amarillo",
            "codigo_color": "Amarilla_Suelos",
            "nombre": "Mesa Técnica de Análisis de Suelos y pH",
            "rango_ids": range(11, 21),
            "color_bgr": (0, 255, 255),      # Amarillo
            "nivel_riesgo": "Medio",
            "es_critica": False
        },
        "ROJO": {
            "id_zona": 3,
            "color_nombre": "Rojo",
            "codigo_color": "Roja_Microbiologia",
            "nombre": "Cabina de Bioseguridad y Microbiología",
            "rango_ids": range(21, 31),
            "color_bgr": (0, 0, 255),        # Rojo alerta
            "nivel_riesgo": "Critico",
            "es_critica": True
        }
    }

    def __init__(
        self,
        expansion_scale: float = 4.8,
        occlusion_timeout_sec: float = 3.0,
        max_cache_retention_sec: float = 600.0,
        intrusion_cooldown_sec: float = 8.0
    ) -> None:
        """
        Inicializa el motor de visión ArUco y detectores perimetrales.

        :param expansion_scale: Factor de escala para expandir las esquinas del marcador ArUco
                               y delimitar la superficie de la mesa de laboratorio.
        :param occlusion_timeout_sec: Umbral en segundos para detonar la alerta de oclusión/sabotaje.
        :param max_cache_retention_sec: Tiempo máximo (10 min) de retención inercial en memoria.
        :param intrusion_cooldown_sec: Intervalo mínimo entre registros de alerta en la base de datos.
        """
        self.expansion_scale = expansion_scale
        self.occlusion_timeout_sec = occlusion_timeout_sec
        self.max_cache_retention_sec = max_cache_retention_sec
        self.intrusion_cooldown_sec = intrusion_cooldown_sec

        self._lock = threading.Lock()

        # 1. Configurar Diccionario ArUco cv2.aruco.DICT_4X4_50 y parámetros de alta sensibilidad
        logger.info("Inicializando detector ArUco optimizado (DICT_4X4_50)...")
        self.aruco_dict = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
        self.aruco_params = cv2.aruco.DetectorParameters()
        
        # Ajustes de alta precisión y sensibilidad para laboratorio y pantallas
        self.aruco_params.adaptiveThreshWinSizeMin = 3
        self.aruco_params.adaptiveThreshWinSizeMax = 35
        self.aruco_params.adaptiveThreshWinSizeStep = 4
        self.aruco_params.minMarkerPerimeterRate = 0.015  # Detecta marcadores pequeños y a distancia
        self.aruco_params.maxMarkerPerimeterRate = 4.0
        self.aruco_params.polygonalApproxAccuracyRate = 0.05
        if hasattr(self.aruco_params, "cornerRefinementMethod"):
            self.aruco_params.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
            self.aruco_params.cornerRefinementWinSize = 5
            self.aruco_params.cornerRefinementMaxIterations = 30
            self.aruco_params.cornerRefinementMinAccuracy = 0.05
        self.aruco_params.errorCorrectionRate = 0.7  # Resiliencia ante leves reflejos

        # Fallbacks secundarios por si se prueban marcadores de otros diccionarios estándar
        self.dict_5x5 = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_5X5_50)
        self.dict_6x6 = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_6X6_50)

        if hasattr(cv2.aruco, "ArucoDetector"):
            self.aruco_detector = cv2.aruco.ArucoDetector(self.aruco_dict, self.aruco_params)
            self.aruco_detector_5x5 = cv2.aruco.ArucoDetector(self.dict_5x5, self.aruco_params)
            self.aruco_detector_6x6 = cv2.aruco.ArucoDetector(self.dict_6x6, self.aruco_params)
        else:
            self.aruco_detector = None
            self.aruco_detector_5x5 = None
            self.aruco_detector_6x6 = None

        # 2. Inicializar detector de presencia humana / siluetas
        self._init_human_detector()

        # Control de rendimiento para inferencias humanas (evitar caídas de FPS)
        self._cached_personas = []
        self._persona_frame_counter = 0
        self._last_persona_ts = 0.0
        self._detector_lock = threading.Lock()

        # 3. Estructura de caché inercial de zonas en memoria:
        # { marker_id: {
        #     "marker_id": int,
        #     "config": dict,
        #     "last_seen": float (epoch),
        #     "last_marker_corners": np.ndarray (4, 2),
        #     "last_polygon": np.ndarray (4, 2),
        #     "is_occluded": bool,
        #     "alerta_disparada": bool
        # }}
        self.zonas_cache: Dict[int, Dict[str, Any]] = {}
        self.custom_marker_configs: Dict[int, Dict[str, Any]] = {}

        # Control de cooldown de intrusiones en Zona Roja
        self.ultimo_registro_intrusion: float = 0.0

        # Historial en memoria de las alertas más recientes (para consumo inmediato)
        self.alertas_recientes_memoria: List[Dict[str, Any]] = []

        # Generar marcadores muestra para pruebas
        self.generar_marcadores_muestra()

        logger.info("[OK] Motor ArUco inicializado con éxito.")

    def _init_human_detector(self) -> None:
        """Inicializa detector liviano de siluetas / presencia humana."""
        self.hog_detector = None
        self.yunet_detector = None
        self.bg_subtractor = None

        # Opción A: HOG Descriptor si está compilado en OpenCV
        if hasattr(cv2, "HOGDescriptor"):
            try:
                hog = cv2.HOGDescriptor()
                hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
                self.hog_detector = hog
                logger.info("[+] Detector HOG de personas configurado.")
            except Exception as e:
                logger.warning(f"No se pudo inicializar cv2.HOGDescriptor: {e}")

        # Opción B: Detector liviano YuNet ONNX (rostros y torso superior)
        if YUNET_PATH.exists() and hasattr(cv2, "FaceDetectorYN_create"):
            try:
                self.yunet_detector = cv2.FaceDetectorYN_create(
                    str(YUNET_PATH),
                    "",
                    (320, 320),
                    score_threshold=0.50,
                    nms_threshold=0.30,
                    top_k=2000
                )
                logger.info("[+] Detector YuNet activo como detector de presencia humana.")
            except Exception as e:
                logger.warning(f"No se pudo cargar YuNet para presencia: {e}")

        # Opción C: Subtractor de fondo MOG2 para siluetas en movimiento sobre mesa
        try:
            self.bg_subtractor = cv2.createBackgroundSubtractorMOG2(
                history=120,
                varThreshold=35,
                detectShadows=False
            )
            logger.info("[+] Subtractor de fondo MOG2 inicializado para detección de siluetas.")
        except Exception as e:
            logger.warning(f"No se pudo inicializar BackgroundSubtractorMOG2: {e}")

    def _detectar_marcadores(self, gray: np.ndarray, permitir_fallback: bool = False) -> Tuple[List[np.ndarray], Optional[np.ndarray], str]:
        """
        Detecta marcadores fiduciarios usando DICT_4X4_50 con fallback periódico a 5x5 y 6x6.
        """
        if self.aruco_detector is not None:
            corners, ids, _ = self.aruco_detector.detectMarkers(gray)
        else:
            corners, ids, _ = cv2.aruco.detectMarkers(gray, self.aruco_dict, parameters=self.aruco_params)

        if ids is not None and len(ids) > 0:
            return corners, ids, "DICT_4X4_50"

        if not permitir_fallback:
            return corners, ids, "DICT_4X4_50"

        # Fallback periódico a DICT_5X5_50
        if self.aruco_detector_5x5 is not None:
            corners5, ids5, _ = self.aruco_detector_5x5.detectMarkers(gray)
            if ids5 is not None and len(ids5) > 0:
                return corners5, ids5, "DICT_5X5_50"

        # Fallback periódico a DICT_6X6_50
        if self.aruco_detector_6x6 is not None:
            corners6, ids6, _ = self.aruco_detector_6x6.detectMarkers(gray)
            if ids6 is not None and len(ids6) > 0:
                return corners6, ids6, "DICT_6X6_50"

        return corners, ids, "DICT_4X4_50"

    @staticmethod
    def _hex_to_bgr(hex_str: str, fallback: Tuple[int, int, int] = (0, 255, 0)) -> Tuple[int, int, int]:
        try:
            s = (hex_str or "").strip().lstrip("#")
            if len(s) == 6:
                r = int(s[0:2], 16)
                g = int(s[2:4], 16)
                b = int(s[4:6], 16)
                return (b, g, r)
        except Exception:
            pass
        return fallback

    def cargar_configuraciones_aruco(self, configs_list: List[Dict[str, Any]]) -> int:
        """Sincroniza en memoria las configuraciones personalizadas de marcadores ArUco."""
        nueva: Dict[int, Dict[str, Any]] = {}
        zona_id_map = {
            "Verde_Teoria": (1, "Verde", (0, 255, 0)),
            "Amarilla_Suelos": (2, "Amarillo", (0, 255, 255)),
            "Roja_Microbiologia": (3, "Rojo", (0, 0, 255)),
            "Instrumental_Sensible": (4, "Azul Instrumental", (255, 180, 0)),
            "Personalizada": (9, "Personalizada", (235, 160, 50)),
        }
        for cfg in configs_list:
            try:
                mid = int(cfg["marker_id"])
            except Exception:
                continue
            zcod = str(cfg.get("zona_codigo") or "Verde_Teoria")
            zid, c_nom_def, bgr_def = zona_id_map.get(zcod, (9, "Personalizada", (235, 160, 50)))
            color_bgr = self._hex_to_bgr(cfg.get("color_hex", ""), fallback=bgr_def)
            etiqueta = str(cfg.get("etiqueta") or f"Marcador #{mid}")
            es_critica = bool(cfg.get("es_critica", zcod == "Roja_Microbiologia"))
            nueva[mid] = {
                "id_zona": zid,
                "color_nombre": c_nom_def if zcod != "Personalizada" else etiqueta,
                "codigo_color": zcod,
                "nombre": etiqueta,
                "color_hex": cfg.get("color_hex") or "#10b981",
                "color_bgr": color_bgr,
                "nivel_riesgo": "Critico" if es_critica else "Personalizado",
                "es_critica": es_critica,
                "es_instrumento": (zcod == "Instrumental_Sensible"),
                "medida_cm": float(cfg.get("medida_cm") or 10.0),
                "escala_zona": float(cfg.get("escala_zona") or 4.8),
                "factor_ancho": float(cfg.get("factor_ancho") or 1.15),
                "factor_alto": float(cfg.get("factor_alto") or 1.10),
                "activo": bool(cfg.get("activo", True)),
            }

        with self._lock:
            self.custom_marker_configs = nueva
            # Actualizar cachés activas inmediatamente para reflejar cambios en vivo
            for mid, item in list(self.zonas_cache.items()):
                if mid in nueva:
                    if not nueva[mid]["activo"]:
                        self.zonas_cache.pop(mid, None)
                    else:
                        item["config"] = nueva[mid]
                        if "last_marker_corners" in item and "last_polygon" in item:
                            # Recalcular en el siguiente cuadro detectado; conservar tamaño hasta nuevo frame
                            pass
        logger.info(f"Configuraciones personalizadas ArUco sincronizadas: {len(nueva)} marcador(es).")
        return len(nueva)

    def clasificar_marcador_id(self, marker_id: int) -> Optional[Dict[str, Any]]:
        """
        Retorna la configuración de zona para un ID de marcador dado.
        Prioriza la configuración personalizada guardada en BD si existe;
        en caso contrario aplica el rango estándar.
        """
        custom = self.custom_marker_configs.get(marker_id)
        if custom is not None:
            if not custom.get("activo", True):
                return None
            return custom.copy()

        if marker_id == 0 or (1 <= marker_id <= 10):
            cfg = self.ZONAS_CONFIG["VERDE"].copy()
            if marker_id == 0:
                cfg["nombre"] = "Área Teórica (Marcador #0 Demo)"
            return cfg
        elif 11 <= marker_id <= 20:
            return self.ZONAS_CONFIG["AMARILLO"].copy()
        elif 21 <= marker_id <= 30:
            return self.ZONAS_CONFIG["ROJO"].copy()
        elif marker_id >= 40:
            return {
                "id_zona": 4,
                "color_nombre": "Azul Instrumental",
                "codigo_color": "Instrumental_Sensible",
                "nombre": f"Instrumental ArUco #{marker_id}",
                "rango_ids": range(40, 100),
                "color_bgr": (255, 180, 0),  # Azul/Cyan tecnológico
                "nivel_riesgo": "Medio",
                "es_critica": False,
                "es_instrumento": True
            }
        else:
            return {
                "id_zona": 9,
                "color_nombre": "Cian",
                "codigo_color": "Zona_Auxiliar",
                "nombre": f"Superficie Delimitada #{marker_id}",
                "rango_ids": range(marker_id, marker_id + 1),
                "color_bgr": (255, 220, 50),
                "nivel_riesgo": "Bajo",
                "es_critica": False
            }

    def calcular_poligono_expandido(
        self,
        corners: np.ndarray,
        frame_shape: Tuple[int, int],
        zona_cfg: Optional[Dict[str, Any]] = None
    ) -> np.ndarray:
        """
        Genera el área virtual cuadrangular expandiendo las esquinas de cada marcador
        según su configuración de tamaño de zona (escala_zona, factor_ancho, factor_alto).
        """
        h, w = frame_shape[:2]
        pts = corners.reshape((4, 2)).astype(np.float32)

        cx = np.mean(pts[:, 0])
        cy = np.mean(pts[:, 1])

        marker_w = np.linalg.norm(pts[1] - pts[0])
        marker_h = np.linalg.norm(pts[3] - pts[0])
        marker_size = max(10.0, float((marker_w + marker_h) / 2.0))

        escala_cfg = float((zona_cfg or {}).get("escala_zona") or self.expansion_scale)
        ancho_cfg = float((zona_cfg or {}).get("factor_ancho") or 1.15)
        alto_cfg = float((zona_cfg or {}).get("factor_alto") or 1.10)

        # Permitir hasta 85% del lado menor si el usuario configuró una escala mayor
        tope_ratio = 0.85 if zona_cfg and "escala_zona" in zona_cfg else 0.42
        max_scale_by_view = min(escala_cfg, (min(w, h) * tope_ratio) / marker_size)
        scale = max(1.2, max_scale_by_view)

        expanded_pts = []
        for i, (px, py) in enumerate(pts):
            vx = px - cx
            vy = py - cy

            factor_y = scale * alto_cfg * (1.14 if vy > 0 else 0.86)
            factor_x = scale * ancho_cfg

            new_x = np.clip(cx + vx * factor_x, 10, w - 11)
            new_y = np.clip(cy + vy * factor_y, 10, h - 11)
            expanded_pts.append([new_x, new_y])

        return np.array(expanded_pts, dtype=np.int32)

    def detectar_presencia_humana(self, frame: np.ndarray) -> List[Dict[str, Any]]:
        """
        Detecta la presencia humana y siluetas en el fotograma mediante YuNet (optimizado
        a 480px) o MOG2/HOG como respaldo.
        """
        detecciones = []
        h, w = frame.shape[:2]
        escala = 480.0 / float(w) if w > 480 else 1.0
        small = (
            cv2.resize(frame, (480, max(1, int(h * escala))), interpolation=cv2.INTER_AREA)
            if escala != 1.0 else frame
        )
        sh, sw = small.shape[:2]
        inv = 1.0 / escala

        with self._detector_lock:
            # 1. YuNet Detector de rostros y torso (rápido sobre 480px)
            if self.yunet_detector is not None:
                try:
                    self.yunet_detector.setInputSize((sw, sh))
                    _, faces = self.yunet_detector.detect(small)
                    if faces is not None:
                        for face in faces:
                            fx = int(face[0] * inv)
                            fy = int(face[1] * inv)
                            fw = int(face[2] * inv)
                            fh = int(face[3] * inv)
                            score = float(face[-1])
                            if score >= 0.50 and fw > 20 and fh > 20:
                                torso_y = min(h - 1, fy + int(fh * 2.2))
                                torso_h = torso_y - fy
                                torso_w = max(fw, int(fw * 1.5))
                                torso_x = max(0, fx - int((torso_w - fw) / 2))

                                detecciones.append({
                                    "bbox": (torso_x, fy, torso_w, torso_h),
                                    "centroid": (int(fx + fw / 2), int(fy + fh / 2)),
                                    "base_point": (int(fx + fw / 2), torso_y),
                                    "tipo": "YuNet"
                                })
                except Exception as e:
                    logger.debug(f"Error en YuNet presencia: {e}")
            elif self.hog_detector is not None:
                try:
                    boxes, weights = self.hog_detector.detectMultiScale(
                        small, winStride=(8, 8), padding=(4, 4), scale=1.08
                    )
                    for (bx, by, bw, bh), weight in zip(boxes, weights):
                        if weight > 0.35:
                            rx, ry, rw, rh = int(bx * inv), int(by * inv), int(bw * inv), int(bh * inv)
                            detecciones.append({
                                "bbox": (rx, ry, rw, rh),
                                "centroid": (int(rx + rw / 2), int(ry + rh / 2)),
                                "base_point": (int(rx + rw / 2), int(ry + rh * 0.9)),
                                "tipo": "HOG"
                            })
                except Exception as e:
                    logger.debug(f"Error en HOG detect: {e}")

            # 2. Respaldo ligero de siluetas en movimiento (MOG2 sobre 480px)
            if len(detecciones) == 0 and self.bg_subtractor is not None:
                try:
                    fg_mask = self.bg_subtractor.apply(small)
                    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
                    fg_clean = cv2.morphologyEx(fg_mask, cv2.MORPH_OPEN, kernel)
                    fg_clean = cv2.morphologyEx(fg_clean, cv2.MORPH_DILATE, kernel)

                    contours, _ = cv2.findContours(fg_clean, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                    for cnt in contours:
                        area = cv2.contourArea(cnt)
                        if area > (sw * sh * 0.03):
                            bx, by, bw, bh = cv2.boundingRect(cnt)
                            cx_c, cy_c, cw_c, ch_c = int(bx * inv), int(by * inv), int(bw * inv), int(bh * inv)
                            detecciones.append({
                                "bbox": (cx_c, cy_c, cw_c, ch_c),
                                "centroid": (int(cx_c + cw_c / 2), int(cy_c + ch_c / 2)),
                                "base_point": (int(cx_c + cw_c / 2), int(cy_c + ch_c)),
                                "tipo": "Silueta"
                            })
                except Exception as e:
                    logger.debug(f"Error en MOG2 silueta: {e}")

        return detecciones

    def evaluar_intrusion_persona(
        self,
        persona: Dict[str, Any],
        poligono: np.ndarray
    ) -> bool:
        """
        Evalúa mediante cv2.pointPolygonTest si la persona o su silueta
        se encuentra dentro del polígono activo.
        """
        poly_float = poligono.astype(np.float32)

        puntos_a_probar = [
            persona["centroid"],
            persona["base_point"],
            (persona["bbox"][0] + int(persona["bbox"][2] / 2), persona["bbox"][1] + int(persona["bbox"][3] * 0.75)),
            (persona["bbox"][0] + int(persona["bbox"][2] * 0.25), persona["bbox"][1] + int(persona["bbox"][3] * 0.5)),
            (persona["bbox"][0] + int(persona["bbox"][2] * 0.75), persona["bbox"][1] + int(persona["bbox"][3] * 0.5))
        ]

        for pt in puntos_a_probar:
            # pointPolygonTest: >= 0 si el punto está dentro o sobre el perímetro
            res = cv2.pointPolygonTest(poly_float, (float(pt[0]), float(pt[1])), measureDist=False)
            if res >= 0:
                return True

        return False

    def registrar_alerta_intrusion_db(
        self,
        frame: np.ndarray,
        id_zona: int,
        id_usuario: Optional[int] = None,
        nombre_usuario: str = "Desconocido",
        cam_id: str = "CAM_02_AREAS",
        ignorar_cooldown: bool = False
    ) -> Optional[Dict[str, Any]]:
        """
        Si se invade la Zona Roja sin autorización, inserta automáticamente un registro
        en la tabla alertas_seguridad de PostgreSQL con:
        - id_usuario (o None / 'Desconocido')
        - id_zona
        - tipo_incidente: 'INTRUSION_ZONA_ROJA'
        - nivel_severidad: 'ALTA'
        - timestamp
        - guarda captura de evidencia JPG en backend/static/capturas/
        """
        ahora_epoch = time.time()
        with self._lock:
            # Cooldown de intrusión (evita registrar 30 veces por segundo en stream continuo)
            if not ignorar_cooldown and (ahora_epoch - self.ultimo_registro_intrusion < self.intrusion_cooldown_sec):
                return None
            self.ultimo_registro_intrusion = ahora_epoch

        # 1. Guardar captura de evidencia JPG
        timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"intrusion_zona_roja_{timestamp_str}_{int(ahora_epoch)}.jpg"
        evidencia_path = DIR_CAPTURAS / filename

        # Renderizar marca de agua de seguridad en la foto guardada
        evidencia_frame = frame.copy()
        eh, ew = evidencia_frame.shape[:2]
        
        # Banner superior de alerta roja
        cv2.rectangle(evidencia_frame, (0, 0), (ew, 54), (0, 0, 160), -1)
        cv2.putText(
            evidencia_frame,
            f"[EVIDENCIA FORENSE] INTRUSION ZONA ROJA - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            (15, 34),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            (255, 255, 255),
            2,
            cv2.LINE_AA
        )

        cv2.imwrite(str(evidencia_path), evidencia_frame)
        url_evidencia = f"/static/capturas/{filename}"
        logger.warning(f"[ALERTA INTRUSIÓN] Evidencia guardada en: {url_evidencia}")

        # 2. Notificación audible
        if speaker_engine is not None:
            try:
                speaker_engine.hablar(
                    "Alerta de seguridad. Intrusión detectada en Zona Roja.",
                    cooldown_sec=7.0
                )
            except Exception as se:
                logger.debug(f"Error en speaker_engine: {se}")

        # 3. Insertar en PostgreSQL (alertas_seguridad)
        alerta_dict = {
            "id": int(ahora_epoch),
            "tipo_incidente": "INTRUSION_ZONA_ROJA",
            "tipo_alerta": "INTRUSION_ZONA_ROJA",
            "nivel_severidad": "ALTA",
            "id_zona": id_zona,
            "nombre_zona": "Cabina de Bioseguridad y Microbiología",
            "codigo_color": "Roja_Microbiologia",
            "id_usuario": id_usuario if id_usuario else "Desconocido",
            "nombre_usuario": nombre_usuario,
            "id_camara": cam_id,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "timestamp_iso": datetime.now().isoformat(),
            "descripcion": f"Intrusión perimetral no autorizada detectada en Zona Roja (Microbiología). Sujeto: {nombre_usuario}.",
            "evidencia_foto_path": url_evidencia,
            "resuelta": False
        }

        # Guardar en memoria para respuesta en tiempo real
        with self._lock:
            self.alertas_recientes_memoria.insert(0, alerta_dict)
            if len(self.alertas_recientes_memoria) > 50:
                self.alertas_recientes_memoria.pop()

        if get_db_context is not None and AlertaSeguridad is not None:
            try:
                with get_db_context() as session:
                    nueva_alerta = AlertaSeguridad(
                        tipo_alerta="INTRUSION_ZONA_ROJA",
                        nivel_severidad="ALTA",
                        id_zona=id_zona,
                        id_usuario=id_usuario,
                        id_camara=cam_id,
                        descripcion=alerta_dict["descripcion"],
                        evidencia_foto_path=url_evidencia,
                        resuelta=False
                    )
                    session.add(nueva_alerta)
                    session.flush()
                    alerta_dict["id"] = nueva_alerta.id_alerta
                    alerta_dict["id_alerta"] = nueva_alerta.id_alerta
                    logger.info(f"[DB] Alerta de seguridad #{nueva_alerta.id_alerta} registrada exitosamente.")
            except Exception as dbe:
                logger.error(f"[!] Error al persistir alerta en base de datos: {dbe}")

        return alerta_dict

    def procesar_cuadro(
        self,
        frame: np.ndarray,
        cam_id: Union[int, str] = "CAM_02_AREAS"
    ) -> Tuple[np.ndarray, List[Dict[str, Any]]]:
        """
        Procesa un fotograma de video realizando:
        1. Detección fiduciaria ArUco (DICT_4X4_50 con fallback inteligente).
        2. Delimitación visual de la superficie virtual de mesa expandiendo las 4 esquinas.
        3. Renderizado translúcido con retícula geométrica, corchetes L holográficos y líneas guía.
        4. Caché inercial ante oclusión/sabotaje (>3s) con alerta parpadeante.
        5. Detección de presencia humana y verificación cv2.pointPolygonTest con persistencia en DB.
        """
        if frame is None or frame.size == 0:
            return frame, []

        now = time.time()
        display_frame = frame.copy()
        h, w = frame.shape[:2]
        cam_id_str = str(cam_id)

        # 1. Detección fiduciaria ArUco (4x4 cada frame; 5x5/6x6 cada 15 frames)
        self._persona_frame_counter += 1
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        corners, ids, dict_usado = self._detectar_marcadores(
            gray,
            permitir_fallback=(self._persona_frame_counter % 15 == 0)
        )

        # 2. Registrar y actualizar marcadores válidos detectados
        if ids is not None and len(ids) > 0:
            for marker_corners, marker_id_arr in zip(corners, ids):
                try:
                    m_id = int(np.ravel(marker_id_arr)[0])
                except Exception:
                    continue

                zona_cfg = self.clasificar_marcador_id(m_id)
                if zona_cfg is not None:
                    mc_pts = marker_corners.reshape((4, 2))
                    poly_expandido = self.calcular_poligono_expandido(mc_pts, (h, w), zona_cfg=zona_cfg)

                    with self._lock:
                        self.zonas_cache[m_id] = {
                            "marker_id": m_id,
                            "config": zona_cfg,
                            "last_seen": now,
                            "last_marker_corners": mc_pts,
                            "last_polygon": poly_expandido,
                            "dict_name": dict_usado,
                            "is_occluded": False
                        }

        # 3. Detectar presencia humana con throttle temporal para mantener altos FPS
        if (now - self._last_persona_ts) >= 0.35:
            self._last_persona_ts = now
            self._cached_personas = self.detectar_presencia_humana(frame)
        personas = self._cached_personas

        # Dibujar siluetas / bounding boxes de personas detectadas
        for persona in personas:
            px, py, pw, ph = persona["bbox"]
            cv2.rectangle(display_frame, (px, py), (px + pw, py + ph), (180, 180, 180), 1)
            bx, by = persona["base_point"]
            cv2.circle(display_frame, (bx, by), 4, (255, 120, 0), -1)

        incidentes_en_cuadro = []

        # 4. CAPA 1: Polígonos translúcidos y cuadrícula de mesa sobre overlay
        overlay = display_frame.copy()
        marcadores_a_eliminar = []

        with self._lock:
            items_zonas = list(self.zonas_cache.items())

        for m_id, z_data in items_zonas:
            zona_cfg = z_data["config"]
            last_seen = z_data["last_seen"]
            delta = now - last_seen
            color_bgr = zona_cfg["color_bgr"]
            poly = z_data["last_polygon"]

            # Si excedió la retención inercial (10 minutos), purgar
            if delta > self.max_cache_retention_sec:
                marcadores_a_eliminar.append(m_id)
                continue

            # Relleno del polígono de la mesa sobre overlay
            cv2.fillPoly(overlay, [poly], color_bgr)

            # Guías interiores sobre la superficie de trabajo (efecto cuadrícula / plano de mesa)
            p0, p1, p2, p3 = poly[0], poly[1], poly[2], poly[3]
            mid_h1 = ((p0 + p3) // 2).astype(int)
            mid_h2 = ((p1 + p2) // 2).astype(int)
            mid_v1 = ((p0 + p1) // 2).astype(int)
            mid_v2 = ((p3 + p2) // 2).astype(int)
            cv2.line(overlay, tuple(mid_h1), tuple(mid_h2), (255, 255, 255), 1)
            cv2.line(overlay, tuple(mid_v1), tuple(mid_v2), (255, 255, 255), 1)

        # Aplicar translucidez cristalina (alpha = 0.30)
        cv2.addWeighted(overlay, 0.30, display_frame, 0.70, 0, display_frame)

        # 5. CAPA 2: Elementos nítidos de alta definición sobre display_frame
        for m_id, z_data in items_zonas:
            zona_cfg = z_data["config"]
            last_seen = z_data["last_seen"]
            delta = now - last_seen
            color_bgr = zona_cfg["color_bgr"]
            color_nombre = zona_cfg["color_nombre"]
            poly = z_data["last_polygon"]

            if delta > self.max_cache_retention_sec:
                continue

            esta_ocluido = (delta > self.occlusion_timeout_sec)
            z_data["is_occluded"] = esta_ocluido

            # A. Contorno perimetral brillante de la superficie de trabajo
            grosor = 3 if esta_ocluido else 2
            cv2.polylines(display_frame, [poly], isClosed=True, color=color_bgr, thickness=grosor, lineType=cv2.LINE_AA)

            # B. Corchetes angulares holográficos (L-brackets) en los 4 vértices del polígono
            arm_len = 16
            for idx_corner, pt in enumerate(poly):
                prev_pt = poly[(idx_corner - 1) % 4]
                next_pt = poly[(idx_corner + 1) % 4]

                v_prev = (prev_pt - pt).astype(float)
                norm_p = np.linalg.norm(v_prev) or 1.0
                arm1 = (pt + (v_prev / norm_p) * min(arm_len, norm_p * 0.4)).astype(int)

                v_next = (next_pt - pt).astype(float)
                norm_n = np.linalg.norm(v_next) or 1.0
                arm2 = (pt + (v_next / norm_n) * min(arm_len, norm_n * 0.4)).astype(int)

                cv2.line(display_frame, tuple(pt), tuple(arm1), (255, 255, 255), 2, lineType=cv2.LINE_AA)
                cv2.line(display_frame, tuple(pt), tuple(arm2), (255, 255, 255), 2, lineType=cv2.LINE_AA)
                cv2.circle(display_frame, tuple(pt), 3, color_bgr, -1, lineType=cv2.LINE_AA)

            # C. Marcador ArUco físico: contorno directo, proyección al polígono y etiqueta
            if not esta_ocluido and "last_marker_corners" in z_data:
                mc = z_data["last_marker_corners"].astype(np.int32)
                # Contorno fiduciario de precisión
                cv2.polylines(display_frame, [mc], isClosed=True, color=(255, 255, 255), thickness=2, lineType=cv2.LINE_AA)
                cv2.polylines(display_frame, [mc], isClosed=True, color=color_bgr, thickness=1, lineType=cv2.LINE_AA)

                # Líneas guía de proyección fiduciaria (del marcador hacia la superficie expandida)
                for k in range(4):
                    cv2.line(display_frame, tuple(mc[k]), tuple(poly[k]), color_bgr, 1, lineType=cv2.LINE_AA)
                    # Puntos fiduciarios en las esquinas del marcador
                    cv2.circle(display_frame, tuple(mc[k]), 3, (255, 255, 255), -1)

                # Etiqueta fiduciaria flotante sobre el marcador ArUco
                mc_top = mc[np.argmin(mc[:, 1])]
                cv2.rectangle(
                    display_frame,
                    (max(2, mc_top[0] - 2), max(16, mc_top[1] - 18)),
                    (max(2, mc_top[0] + 74), max(16, mc_top[1])),
                    (15, 20, 25),
                    -1
                )
                cv2.rectangle(
                    display_frame,
                    (max(2, mc_top[0] - 2), max(16, mc_top[1] - 18)),
                    (max(2, mc_top[0] + 74), max(16, mc_top[1])),
                    color_bgr,
                    1
                )
                cv2.putText(
                    display_frame,
                    f"ArUco #{m_id}",
                    (max(2, mc_top[0] + 4), max(16, mc_top[1] - 4)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.38,
                    (255, 255, 255),
                    1,
                    cv2.LINE_AA
                )

            # D. Cápsula HUD superior de la superficie virtual de mesa
            top_pt = poly[np.argmin(poly[:, 1])]
            label_zona = f"ZONA {color_nombre.upper()} [{zona_cfg['codigo_color']}] — MESA #{m_id}"
            (tw, th), _ = cv2.getTextSize(label_zona, cv2.FONT_HERSHEY_SIMPLEX, 0.44, 1)

            badge_x1 = max(6, top_pt[0] - 8)
            badge_y1 = max(22, top_pt[1] - 22)
            badge_x2 = min(w - 6, badge_x1 + tw + 24)
            badge_y2 = badge_y1 + th + 10

            cv2.rectangle(display_frame, (badge_x1, badge_y1), (badge_x2, badge_y2), (18, 22, 28), -1)
            cv2.rectangle(display_frame, (badge_x1, badge_y1), (badge_x2, badge_y2), color_bgr, 1)
            # Dot de estado
            dot_color = (0, 0, 240) if esta_ocluido else (0, 240, 100)
            cv2.circle(display_frame, (badge_x1 + 10, badge_y1 + int((th + 10) / 2)), 4, dot_color, -1)
            cv2.putText(
                display_frame,
                label_zona,
                (badge_x1 + 20, badge_y2 - 5),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.44,
                (255, 255, 255),
                1,
                cv2.LINE_AA
            )

            # E. Manejo de Oclusión / Sabotaje (> 3 segundos) con alerta parpadeante
            if esta_ocluido:
                parpadeo_activo = (int(now * 3) % 2 == 0)
                texto_alerta = f"[ALERTA DE SEGURIDAD] Oclusion detectada en Zona {color_nombre}"
                poly_center_y = int(np.mean(poly[:, 1]))
                poly_center_x = int(np.mean(poly[:, 0]))
                banner_y = max(42, min(h - 32, poly_center_y))

                (atw, ath), _ = cv2.getTextSize(texto_alerta, cv2.FONT_HERSHEY_SIMPLEX, 0.65, 2)
                abx1 = max(10, poly_center_x - int(atw / 2) - 14)
                abx2 = min(w - 10, abx1 + atw + 28)

                # Fondo pulsante entre rojo brillante y carmesí de alerta
                bg_color = (0, 0, 220) if parpadeo_activo else (0, 0, 120)
                cv2.rectangle(display_frame, (abx1, banner_y - ath - 10), (abx2, banner_y + 10), bg_color, -1)
                cv2.rectangle(display_frame, (abx1, banner_y - ath - 10), (abx2, banner_y + 10), (255, 255, 255), 2)
                cv2.putText(
                    display_frame,
                    texto_alerta,
                    (abx1 + 14, banner_y),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.65,
                    (255, 255, 255),
                    2,
                    cv2.LINE_AA
                )

            # F. Evaluación de Intrusión mediante cv2.pointPolygonTest
            for p_idx, persona in enumerate(personas):
                esta_adentro = self.evaluar_intrusion_persona(persona, poly)
                if esta_adentro:
                    incidentes_en_cuadro.append({
                        "zona_id": zona_cfg["id_zona"],
                        "color": color_nombre,
                        "es_critica": zona_cfg.get("es_critica", False),
                        "persona": persona
                    })

                    px, py, pw, ph = persona["bbox"]
                    cv2.rectangle(display_frame, (px, py), (px + pw, py + ph), color_bgr, 3)
                    cv2.putText(
                        display_frame,
                        f"PRESENCIA EN ZONA {color_nombre.upper()}",
                        (px, max(15, py - 8)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.55,
                        color_bgr,
                        2,
                        cv2.LINE_AA
                    )

                    if zona_cfg.get("es_critica", False):
                        self.registrar_alerta_intrusion_db(
                            frame=frame,
                            id_zona=zona_cfg["id_zona"],
                            id_usuario=None,
                            nombre_usuario="Desconocido",
                            cam_id=cam_id_str
                        )

        # Limpiar marcadores viejos
        if marcadores_a_eliminar:
            with self._lock:
                for mid in marcadores_a_eliminar:
                    self.zonas_cache.pop(mid, None)

        return display_frame, incidentes_en_cuadro

    def obtener_alertas_recientes(self, limite: int = 20) -> List[Dict[str, Any]]:
        """
        Retorna las alertas recientes desde la base de datos o memoria caché.
        Endpoint GET /api/alertas/recientes.
        """
        alertas = []
        if get_db_context is not None and AlertaSeguridad is not None:
            try:
                with get_db_context() as session:
                    registros = (
                        session.query(AlertaSeguridad)
                        .order_by(AlertaSeguridad.id_alerta.desc())
                        .limit(limite)
                        .all()
                    )
                    for r in registros:
                        alertas.append(r.to_dict())
                    return alertas
            except Exception as e:
                logger.error(f"Error consultando alertas de la DB: {e}")

        # Fallback a memoria
        with self._lock:
            return list(self.alertas_recientes_memoria[:limite])

    def simular_intrusion_zona_roja(
        self,
        id_usuario: Optional[int] = None,
        nombre_usuario: str = "Desconocido",
        cam_id: str = "CAM_02_AREAS"
    ) -> Dict[str, Any]:
        """
        Genera un evento de intrusión simulado para demostraciones y validación
        del flujo en la interfaz web sin requerir cámara física activa.
        """
        # Crear fotograma de simulación con ArUco y sujeto
        synth_frame = np.zeros((480, 640, 3), dtype=np.uint8)
        synth_frame[:] = (22, 26, 32)

        # Mesa con polígono rojo
        poly_pts = np.array([[120, 200], [520, 200], [580, 440], [60, 440]], dtype=np.int32)
        cv2.fillPoly(synth_frame, [poly_pts], (0, 0, 140))
        cv2.polylines(synth_frame, [poly_pts], True, (0, 0, 255), 3)

        # Silueta humana
        cv2.circle(synth_frame, (320, 260), 35, (220, 220, 220), -1)  # Cabeza
        cv2.rectangle(synth_frame, (285, 295), (355, 410), (180, 180, 180), -1)  # Cuerpo
        cv2.rectangle(synth_frame, (270, 210), (370, 420), (0, 0, 255), 2)  # BBox
        cv2.putText(synth_frame, "INTRUSO DETECTADO", (250, 195), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)

        # ArUco Marker #21 sintetizado en la mesa
        marker_sim = cv2.aruco.generateImageMarker(self.aruco_dict, 21, 80)
        marker_color = cv2.cvtColor(marker_sim, cv2.COLOR_GRAY2BGR)
        synth_frame[330:410, 460:540] = marker_color

        alerta = self.registrar_alerta_intrusion_db(
            frame=synth_frame,
            id_zona=3,
            id_usuario=id_usuario,
            nombre_usuario=nombre_usuario,
            cam_id=cam_id,
            ignorar_cooldown=True
        )

        return alerta or {
            "success": True,
            "message": "Intrusión simulada detonada correctamente"
        }

    def generar_marcadores_muestra(self) -> None:
        """
        Genera imágenes PNG de los marcadores ArUco (DICT_4X4_50) en backend/static/aruco/
        para demostración y pruebas:
        - Marker 1 (Zona Verde)
        - Marker 11 (Zona Amarilla)
        - Marker 21 (Zona Roja)
        """
        marcadores_demo = [(1, "aruco_id_01_verde.png"), (11, "aruco_id_11_amarillo.png"), (21, "aruco_id_21_rojo.png")]
        for m_id, fname in marcadores_demo:
            dest = DIR_ARUCO_STATIC / fname
            if not dest.exists():
                try:
                    img = cv2.aruco.generateImageMarker(self.aruco_dict, m_id, 240)
                    cv2.imwrite(str(dest), img)
                except Exception as e:
                    logger.debug(f"Error generando marcador {m_id}: {e}")


# Instancia singleton del motor de supervisión ArUco
aruco_zones_engine = ArucoZonesEngine()
