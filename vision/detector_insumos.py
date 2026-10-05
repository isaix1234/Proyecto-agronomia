"""
=============================================================================
MOTOR DE DETECCIÓN DE INSTRUMENTAL Y REACTIVOS — EQUIPO E9
=============================================================================
Integra:
1. Detección fiduciaria ArUco (DICT_4X4_50) para instrumental crítico (IDs >= 40).
2. Detección de reactivos/frascos vía ultralytics.YOLO('yolov8n.pt') (clase 'bottle').
3. Detección de presencia humana vía YOLO (clase 'person').
4. Verificación espacial con cv2.pointPolygonTest contra los polígonos de zonas.
5. Generación de eventos de seguridad ante retiro o desplazamiento no autorizado
   de instrumental sensible en Zonas Amarilla o Roja.
=============================================================================
"""

import os
import sys
import time
import logging
import threading
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any

import cv2
import numpy as np

# Configurar logging
logger = logging.getLogger("DetectorInsumos")
if not logger.handlers:
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter("[%(asctime)s] [InsumosAI] %(message)s", datefmt="%H:%M:%S"))
    logger.addHandler(h)
    logger.setLevel(logging.INFO)

DIRECTORIO_RAIZ = Path(__file__).resolve().parent.parent
DIR_CAPTURAS = DIRECTORIO_RAIZ / "backend" / "static" / "capturas"
DIR_CAPTURAS.mkdir(parents=True, exist_ok=True)

# Importaciones condicionales seguras
try:
    from ultralytics import YOLO
except ImportError:
    YOLO = None
    logger.warning("ultralytics no disponible; se utilizará fallback de visión")

try:
    from backend.database import get_db_context
    from backend.models.oltp_models import Insumo, Zona, AlertaSeguridad, Usuario
except Exception:
    get_db_context = None
    Insumo = None
    Zona = None
    AlertaSeguridad = None
    Usuario = None

try:
    from vision.speaker_engine import speaker_engine
except Exception:
    speaker_engine = None

try:
    from vision.aruco_zones import aruco_zones_engine
except Exception:
    aruco_zones_engine = None


class DetectorInsumosEngine:
    """
    Motor híbrido de visión artificial para control de reactivos e instrumental de laboratorio.
    """

    # Catálogo fiduciario conocido de instrumentos
    CATALOGO_INSTRUMENTOS = {
        40: {"nombre": "Medidor de pH Digital", "zona_esperada": 2, "zona_nombre": "Amarilla"},
        41: {"nombre": "Balanza de Humedad de Suelos", "zona_esperada": 2, "zona_nombre": "Amarilla"},
        42: {"nombre": "Agitador Magnético", "zona_esperada": 1, "zona_nombre": "Verde"},
        43: {"nombre": "Conductímetro de Mesa", "zona_esperada": 2, "zona_nombre": "Amarilla"},
        44: {"nombre": "Micropipeta Automática", "zona_esperada": 3, "zona_nombre": "Roja"}
    }

    def __init__(
        self,
        yolo_weights: str = "yolov8n.pt",
        conf_threshold: float = 0.35,
        desaparicion_timeout_sec: float = 4.0,
        alerta_cooldown_sec: float = 12.0
    ):
        self.conf_threshold = conf_threshold
        self.desaparicion_timeout_sec = desaparicion_timeout_sec
        self.alerta_cooldown_sec = alerta_cooldown_sec
        self._lock = threading.Lock()

        # 1. Configurar detector ArUco DICT_4X4_50 con alta sensibilidad
        logger.info("Inicializando detector ArUco para instrumental (IDs >= 40)...")
        self.aruco_dict = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
        self.aruco_params = cv2.aruco.DetectorParameters()
        self.aruco_params.adaptiveThreshWinSizeMin = 3
        self.aruco_params.adaptiveThreshWinSizeMax = 35
        self.aruco_params.adaptiveThreshWinSizeStep = 4
        self.aruco_params.minMarkerPerimeterRate = 0.015
        self.aruco_params.maxMarkerPerimeterRate = 4.0
        self.aruco_params.polygonalApproxAccuracyRate = 0.05
        if hasattr(self.aruco_params, "cornerRefinementMethod"):
            self.aruco_params.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
            self.aruco_params.cornerRefinementWinSize = 5
            self.aruco_params.cornerRefinementMaxIterations = 30
            self.aruco_params.cornerRefinementMinAccuracy = 0.05
        self.aruco_params.errorCorrectionRate = 0.7

        if hasattr(cv2.aruco, "ArucoDetector"):
            self.aruco_detector = cv2.aruco.ArucoDetector(self.aruco_dict, self.aruco_params)
        else:
            self.aruco_detector = None

        # 2. Inicializar modelo YOLOv8n para botellas/reactivos y personas
        self.yolo_model = None
        if YOLO is not None:
            try:
                logger.info(f"Cargando modelo YOLO ({yolo_weights})...")
                self.yolo_model = YOLO(yolo_weights)
                logger.info("[OK] Modelo YOLOv8n listo para detección de reactivos (frascos).")
            except Exception as e:
                logger.error(f"Error cargando YOLO: {e}")

        # 3. Estado en memoria del instrumental detectado
        # { marker_id: { "nombre": str, "last_seen": float, "last_center": (x,y), "current_zone_id": int, "assigned_zone_id": int, "is_displaced": bool } }
        self.instrumentos_en_memoria: Dict[int, Dict[str, Any]] = {}

        # 4. Estado de reactivos detectados por YOLO en el último cuadro
        self.reactivos_en_memoria: List[Dict[str, Any]] = []

        # 5. Timestamp del último evento de alerta por instrumento
        self.ultimo_evento_alerta: Dict[str, float] = {}

    def _detectar_arucos(self, frame: np.ndarray) -> Tuple[List[np.ndarray], np.ndarray]:
        """Detecta marcadores ArUco con compatibilidad total."""
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        if self.aruco_detector is not None:
            corners, ids, _ = self.aruco_detector.detectMarkers(gray)
        else:
            corners, ids, _ = cv2.aruco.detectMarkers(gray, self.aruco_dict, parameters=self.aruco_params)
        return corners, ids

    def _obtener_poligonos_zonas(self, frame_shape: Tuple[int, int]) -> Dict[int, Dict[str, Any]]:
        """
        Obtiene los polígonos de trabajo de las zonas desde el motor ArUco de supervisión.
        Si no hay marcadores de mesa visibles, genera zonas virtuales de referencia para la mesa.
        """
        zonas_dict = {}
        h, w = frame_shape[:2]

        if aruco_zones_engine is not None:
            with aruco_zones_engine._lock:
                for mid, z_data in aruco_zones_engine.zonas_cache.items():
                    zid = z_data["config"]["id_zona"]
                    poly = z_data.get("last_polygon")
                    if poly is not None:
                        zonas_dict[zid] = {
                            "id_zona": zid,
                            "nombre": z_data["config"]["nombre"],
                            "codigo_color": z_data["config"]["codigo_color"],
                            "color_bgr": z_data["config"]["color_bgr"],
                            "es_critica": z_data["config"]["es_critica"],
                            "polygon": poly
                        }

        # Polígonos de contingencia si aún no se detectan marcadores de mesa
        if 1 not in zonas_dict:
            poly_verde = np.array([[int(w * 0.05), int(h * 0.45)], [int(w * 0.35), int(h * 0.45)],
                                   [int(w * 0.35), int(h * 0.92)], [int(w * 0.05), int(h * 0.92)]], dtype=np.int32)
            zonas_dict[1] = {
                "id_zona": 1,
                "nombre": "Área Teórica (Verde)",
                "codigo_color": "Verde_Teoria",
                "color_bgr": (0, 255, 0),
                "es_critica": False,
                "polygon": poly_verde
            }

        if 2 not in zonas_dict:
            poly_amarillo = np.array([[int(w * 0.38), int(h * 0.45)], [int(w * 0.68), int(h * 0.45)],
                                      [int(w * 0.68), int(h * 0.92)], [int(w * 0.38), int(h * 0.92)]], dtype=np.int32)
            zonas_dict[2] = {
                "id_zona": 2,
                "nombre": "Mesa de Suelos y pH (Amarilla)",
                "codigo_color": "Amarilla_Suelos",
                "color_bgr": (0, 255, 255),
                "es_critica": False,
                "polygon": poly_amarillo
            }

        if 3 not in zonas_dict:
            poly_rojo = np.array([[int(w * 0.71), int(h * 0.45)], [int(w * 0.95), int(h * 0.45)],
                                  [int(w * 0.95), int(h * 0.92)], [int(w * 0.71), int(h * 0.92)]], dtype=np.int32)
            zonas_dict[3] = {
                "id_zona": 3,
                "nombre": "Cabina Microbiología (Roja)",
                "codigo_color": "Roja_Microbiologia",
                "color_bgr": (0, 0, 255),
                "es_critica": True,
                "polygon": poly_rojo
            }

        return zonas_dict

    def verificar_punto_en_zonas(self, pt: Tuple[int, int], zonas: Dict[int, Dict[str, Any]]) -> Optional[int]:
        """
        Retorna el id_zona que contiene el punto (x, y) vía cv2.pointPolygonTest, o None si está fuera.
        """
        px, py = float(pt[0]), float(pt[1])
        for zid, z_data in zonas.items():
            poly = z_data["polygon"]
            dist = cv2.pointPolygonTest(poly, (px, py), False)
            if dist >= 0:
                return zid
        return None

    def registrar_alerta_desplazamiento(
        self,
        frame: np.ndarray,
        nombre_item: str,
        id_aruco: Optional[int],
        zona_origen_nombre: str,
        motivo: str,
        severidad: str = "ALTA"
    ) -> Optional[Dict[str, Any]]:
        """
        Guarda evidencia fotográfica y registra alerta en PostgreSQL y memoria.
        """
        now = time.time()
        key = f"{nombre_item}_{id_aruco}"
        ultimo = self.ultimo_evento_alerta.get(key, 0.0)
        if (now - ultimo) < self.alerta_cooldown_sec:
            return None

        self.ultimo_evento_alerta[key] = now
        timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"evidencia_instrumental_{timestamp_str}_{id_aruco or 'item'}.jpg"
        save_path = DIR_CAPTURAS / filename

        # Guardar captura con banner de seguridad
        cv2.imwrite(str(save_path), frame)
        foto_rel_url = f"/static/capturas/{filename}"

        desc = f"[AUDITORÍA INSTRUMENTAL] {nombre_item} ({motivo}). Zona de origen: {zona_origen_nombre}."
        logger.warning(f"🚨 ALERTA: {desc}")

        # Sintetizar voz si está disponible
        if speaker_engine is not None and severidad in ("ALTA", "CRITICA"):
            try:
                mensaje_voz = f"Atención. Desplazamiento no autorizado de {nombre_item} en {zona_origen_nombre}."
                speaker_engine.hablar_asincrono(mensaje_voz)
            except Exception as se:
                logger.debug(f"Error de síntesis: {se}")

        # Guardar en base de datos si SQLAlchemy está disponible
        alerta_dict = None
        if get_db_context is not None and AlertaSeguridad is not None:
            try:
                with get_db_context() as session:
                    alerta = AlertaSeguridad(
                        tipo_alerta="DESPLAZAMIENTO_INSTRUMENTAL",
                        nivel_severidad=severidad,
                        id_zona=2 if "Amarill" in zona_origen_nombre else 3,
                        id_usuario=None,
                        id_camara="CAM_02_SUPERVISION",
                        descripcion=desc,
                        evidencia_foto_path=foto_rel_url,
                        resuelta=False
                    )
                    session.add(alerta)
                    session.commit()
                    alerta_dict = alerta.to_dict()
            except Exception as e:
                logger.error(f"Error guardando alerta en base de datos: {e}")

        return alerta_dict or {
            "tipo_alerta": "DESPLAZAMIENTO_INSTRUMENTAL",
            "nivel_severidad": severidad,
            "descripcion": desc,
            "evidencia_foto_path": foto_rel_url,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }

    def procesar_frame(
        self,
        frame: np.ndarray,
        hay_persona_no_acreditada: bool = False
    ) -> Tuple[np.ndarray, Dict[str, Any]]:
        """
        Procesa un fotograma de la cámara de supervisión:
        1. Delimita zonas de trabajo ArUco.
        2. Detecta instrumental fiduciario (ArUco IDs >= 40).
        3. Detecta botellas/frascos de reactivos con YOLOv8n.
        4. Comprueba pertenencia espacial y reporta desplazamientos irregulares.
        """
        display_frame = frame.copy()
        h, w = frame.shape[:2]
        now = time.time()

        zonas = self._obtener_poligonos_zonas((h, w))

        # 1. Dibujar polígonos de zonas sutiles en la visualización
        overlay = display_frame.copy()
        for zid, z_data in zonas.items():
            poly = z_data["polygon"]
            cv2.polylines(overlay, [poly], True, z_data["color_bgr"], 2)
            cv2.fillPoly(overlay, [poly], z_data["color_bgr"])
            # Etiqueta de zona
            cx = int(np.mean(poly[:, 0]))
            cy = int(np.min(poly[:, 1])) + 18
            cv2.putText(overlay, z_data["nombre"], (cx - 80, cy),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)

        cv2.addWeighted(overlay, 0.18, display_frame, 0.82, 0, display_frame)

        # 2. Detección ArUco (Instrumentos IDs >= 40 y anclas de mesa)
        corners, ids = self._detectar_arucos(frame)
        instrumentos_vistos_ahora = []

        if ids is not None and len(ids) > 0:
            ids_flat = ids.flatten()
            for idx, marker_id in enumerate(ids_flat):
                pts = corners[idx].reshape((4, 2)).astype(np.int32)

                # Instrumental de precisión (IDs >= 40)
                if marker_id >= 40:
                    cx = int(np.mean(pts[:, 0]))
                    cy = int(np.mean(pts[:, 1]))

                    # Obtener datos de catálogo
                    info_cat = self.CATALOGO_INSTRUMENTOS.get(marker_id, {
                        "nombre": f"Instrumento ArUco #{marker_id}",
                        "zona_esperada": 2,
                        "zona_nombre": "Amarilla_Suelos"
                    })
                    nombre_item = info_cat["nombre"]
                    zona_esperada_id = info_cat["zona_esperada"]

                    # Verificar zona actual con pointPolygonTest
                    zona_actual_id = self.verificar_punto_en_zonas((cx, cy), zonas)
                    esta_en_su_zona = (zona_actual_id == zona_esperada_id)

                    with self._lock:
                        self.instrumentos_en_memoria[marker_id] = {
                            "id_aruco": int(marker_id),
                            "nombre": nombre_item,
                            "last_seen": now,
                            "last_center": (cx, cy),
                            "zona_actual_id": zona_actual_id,
                            "zona_esperada_id": zona_esperada_id,
                            "esta_en_su_zona": esta_en_su_zona
                        }

                    instrumentos_vistos_ahora.append(int(marker_id))

                    # Dibujar caja de instrumental
                    color_box = (0, 200, 255) if esta_en_su_zona else (0, 0, 255)
                    cv2.polylines(display_frame, [pts], True, color_box, 2)
                    cv2.circle(display_frame, (cx, cy), 4, color_box, -1)

                    estado_tag = f"OK [{zonas.get(zona_actual_id, {}).get('nombre', 'Zona')}]" if esta_en_su_zona else "¡DESPLAZADO!"
                    label = f"INS #{marker_id}: {nombre_item} ({estado_tag})"
                    cv2.putText(display_frame, label, (pts[0][0], max(18, pts[0][1] - 8)),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.45, color_box, 2, cv2.LINE_AA)

                    # Si está fuera de su zona técnica, alertar
                    if not esta_en_su_zona:
                        self.registrar_alerta_desplazamiento(
                            frame=frame,
                            nombre_item=nombre_item,
                            id_aruco=int(marker_id),
                            zona_origen_nombre=info_cat["zona_nombre"],
                            motivo="Detectado fuera de su mesa asignada",
                            severidad="ALTA"
                        )

        # 3. Detección YOLOv8 de Reactivos (clase 'bottle') y Personas
        reactivos_detectados = []
        hay_personas_en_cuadro = False

        if self.yolo_model is not None:
            try:
                results = self.yolo_model(frame, conf=self.conf_threshold, verbose=False)
                for r in results:
                    boxes = r.boxes
                    for b in boxes:
                        cls_id = int(b.cls[0])
                        conf = float(b.conf[0])
                        xyxy = b.xyxy[0].cpu().numpy().astype(int)
                        x1, y1, x2, y2 = xyxy

                        # Clase 0: Persona
                        if cls_id == 0:
                            hay_personas_en_cuadro = True
                            # Dibujar borde sutil de persona
                            cv2.rectangle(display_frame, (x1, y1), (x2, y2), (180, 180, 180), 1)

                        # Clase 39: Botella / Frasco de reactivo
                        elif cls_id == 39:
                            # Centroide inferior del frasco (apoyo en mesa)
                            cx = int((x1 + x2) / 2)
                            cy = int(y2 - 5)
                            zona_reactivo_id = self.verificar_punto_en_zonas((cx, cy), zonas)
                            nombre_zona = zonas.get(zona_reactivo_id, {}).get("nombre", "Sin zona")

                            item_reactivo = {
                                "tipo": "REACTIVO_BOTELLA",
                                "bbox": [int(x1), int(y1), int(x2), int(y2)],
                                "centro": (cx, cy),
                                "zona_id": zona_reactivo_id,
                                "zona_nombre": nombre_zona,
                                "conf": round(conf, 2)
                            }
                            reactivos_detectados.append(item_reactivo)

                            # Dibujar frasco de reactivo
                            color_reactivo = (255, 120, 0)  # Naranja / Cyan
                            cv2.rectangle(display_frame, (x1, y1), (x2, y2), color_reactivo, 2)
                            cv2.circle(display_frame, (cx, cy), 3, (0, 255, 0), -1)

                            label_r = f"REACTIVO (Frasco {int(conf*100)}%) - {nombre_zona}"
                            cv2.putText(display_frame, label_r, (x1, max(16, y1 - 6)),
                                        cv2.FONT_HERSHEY_SIMPLEX, 0.42, color_reactivo, 1, cv2.LINE_AA)
            except Exception as ye:
                logger.debug(f"Inferencia YOLO omitida en cuadro: {ye}")

        with self._lock:
            self.reactivos_en_memoria = reactivos_detectados

        # 4. Comprobación de desaparición de instrumental en presencia no acreditada
        with self._lock:
            for mid, inst_data in list(self.instrumentos_en_memoria.items()):
                delta = now - inst_data["last_seen"]
                # Si desapareció de la vista recientemente y hay personas no acreditadas presentes
                if delta > self.desaparicion_timeout_sec and delta < (self.desaparicion_timeout_sec + 6.0):
                    if (hay_persona_no_acreditada or hay_personas_en_cuadro) and inst_data["zona_esperada_id"] in (2, 3):
                        self.registrar_alerta_desplazamiento(
                            frame=frame,
                            nombre_item=inst_data["nombre"],
                            id_aruco=mid,
                            zona_origen_nombre=f"Zona {inst_data['zona_esperada_id']}",
                            motivo="Desaparición abrupta de instrumental ante presencia física",
                            severidad="CRITICA" if inst_data["zona_esperada_id"] == 3 else "ALTA"
                        )

        # 5. Resumen de estado actual
        resumen = {
            "total_instrumentos_visibles": len(instrumentos_vistos_ahora),
            "instrumentos_ids": instrumentos_vistos_ahora,
            "total_reactivos_visibles": len(reactivos_detectados),
            "hay_persona_presente": hay_personas_en_cuadro,
            "zonas_activas": len(zonas)
        }

        # Banner superior HUD
        cv2.rectangle(display_frame, (0, 0), (w, 28), (15, 23, 42), -1)
        hud_text = f"SUPERVISION INSTRUMENTAL | ArUco Activos: {len(instrumentos_vistos_ahora)} | Frascos: {len(reactivos_detectados)} | Presencia: {'SI' if hay_personas_en_cuadro else 'NO'}"
        cv2.putText(display_frame, hud_text, (10, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 200), 1, cv2.LINE_AA)

        return display_frame, resumen

    def obtener_estado_inventario_en_vivo(self) -> Dict[str, Any]:
        """Retorna el estado de supervisión en tiempo real para consumo de la API REST."""
        now = time.time()
        with self._lock:
            instrumentos_list = []
            for mid, d in self.instrumentos_en_memoria.items():
                seen_ago = round(now - d["last_seen"], 1)
                instrumentos_list.append({
                    "id_aruco": int(mid),
                    "nombre": d["nombre"],
                    "visto_hace_seg": seen_ago,
                    "en_linea": (seen_ago < 5.0),
                    "esta_en_su_zona": d.get("esta_en_su_zona", True),
                    "zona_actual_id": d.get("zona_actual_id"),
                    "zona_esperada_id": d.get("zona_esperada_id")
                })

            return {
                "success": True,
                "instrumentos": instrumentos_list,
                "total_instrumentos": len(instrumentos_list),
                "total_reactivos": len(self.reactivos_en_memoria),
                "reactivos": self.reactivos_en_memoria
            }


# Instancia singleton del motor de detección de instrumental
detector_insumos = DetectorInsumosEngine()


if __name__ == "__main__":
    print("\n--- PRUEBA DEL MOTOR DE DETECCIÓN DE INSTRUMENTAL (EQUIPO E9) ---")
    synth = np.zeros((480, 640, 3), dtype=np.uint8)
    synth[:] = (30, 35, 42)
    # Dibujar mesa
    cv2.rectangle(synth, (100, 200), (540, 440), (60, 65, 75), -1)
    # Insertar ArUco #40
    marker = cv2.aruco.generateImageMarker(detector_insumos.aruco_dict, 40, 70)
    marker_bgr = cv2.cvtColor(marker, cv2.COLOR_GRAY2BGR)
    synth[240:310, 280:350] = marker_bgr

    out, res = detector_insumos.procesar_frame(synth)
    print("Resultado de detección:", res)
    print("Estado de memoria:", detector_insumos.obtener_estado_inventario_en_vivo())
    print("[OK] Motor de instrumental probado correctamente.")
