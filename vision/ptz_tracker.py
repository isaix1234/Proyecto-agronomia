"""
=============================================================================
MOTOR DE SEGUIMIENTO FACIAL ACTIVO CON SERVOMOTORES PTZ (VISUAL SERVOING)
Proyecto E9: Laboratorio de Agronomía
=============================================================================
Implementa control de lazo cerrado para seguimiento, búsqueda y encuadre
facial autónomo utilizando los motores mecánicos Pan/Tilt de la cámara Tapo C200.
Capaz de recuperar el encuadre si la cámara está apuntando hacia abajo (mesa/suelo)
mediante elevación y centrado proporcional.
"""

import time
import logging
from typing import Tuple, Dict, Optional, Callable
import numpy as np

logger = logging.getLogger("PTZFaceTracker")
if not logger.handlers:
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter("[%(asctime)s] [PTZTracker] %(message)s", datefmt="%H:%M:%S"))
    logger.addHandler(h)
    logger.setLevel(logging.INFO)


class PTZFaceTracker:
    """
    Controlador de lazo cerrado para seguimiento y centrado facial activo
    con compensación de inclinación (tilt) y paneo (pan).
    """

    def __init__(self, ptz_controller, face_engine) -> None:
        self.ptz = ptz_controller
        self.face_engine = face_engine

    def buscar_y_encuadrar_rostro(
        self,
        ip: str,
        port: int,
        user: str,
        pwd: str,
        get_frame_fn: Callable[[], Tuple[bool, Optional[np.ndarray]]],
        max_pasos: int = 6
    ) -> Dict:
        """
        Ejecuta una secuencia iterativa para buscar el rostro (incluso si la cámara
        está inclinada hacia abajo) y accionar los motores mecánicos hasta que el
        rostro quede encuadrado y centrado.
        """
        historial = []
        rostro_encontrado = False

        for paso in range(max_pasos):
            ret, frame = get_frame_fn()
            if not ret or frame is None or frame.size == 0:
                time.sleep(0.3)
                continue

            H, W = frame.shape[:2]
            center_x = W / 2.0
            target_y = H * 0.44  # Altura óptima para credencial biométrica

            # Buscar rostro con umbral permisivo (para detectar rostros lejanos o inclinados)
            ok_enc, _, info = self.face_engine.encuadrar_rostro(
                frame, min_conf=0.25, margen=0.5, target_size=None
            )

            # -------------------------------------------------------------
            # Caso 1: Cámara apuntando hacia abajo o sin rostro visible
            # -------------------------------------------------------------
            if not ok_enc or not info:
                # Elevar progresivamente la cámara hacia arriba
                if paso < 3:
                    logger.info(f"[Paso {paso + 1}/{max_pasos}] No se detecta rostro. Elevando cámara hacia ARRIBA (tilt up)...")
                    ok_m, _ = self.ptz.execute_ptz(ip, port, user, pwd, "up", speed=0.45, duration=0.35)
                    historial.append("arriba_busqueda")
                    time.sleep(0.40)  # Pausa para que la cámara termine movimiento y el búfer reciba imagen
                    continue
                elif paso == 3:
                    logger.info(f"[Paso {paso + 1}/{max_pasos}] Recentrado general de referencia (reset)...")
                    self.ptz.execute_ptz(ip, port, user, pwd, "reset")
                    historial.append("reset_home")
                    time.sleep(1.0)
                    continue
                else:
                    break

            # -------------------------------------------------------------
            # Caso 2: Rostro detectado en el campo visual
            # -------------------------------------------------------------
            rostro_encontrado = True
            cx, cy = float(info["cx"]), float(info["cy"])
            diff_x = cx - center_x
            diff_y = cy - target_y

            tol_x = W * 0.08  # ~100px en 1280x720
            tol_y = H * 0.09  # ~65px en 1280x720

            logger.info(f"[Paso {paso + 1}/{max_pasos}] Rostro en ({cx:.0f}, {cy:.0f}). Error: dx={diff_x:+.0f}px, dy={diff_y:+.0f}px")

            # ¿Ya se encuentra centrado dentro de la tolerancia?
            if abs(diff_x) <= tol_x and abs(diff_y) <= tol_y:
                logger.info("[OK] Rostro centrado con éxito.")
                return {
                    "success": True,
                    "centrado": True,
                    "pasos": paso + 1,
                    "movimientos": historial,
                    "coords": {"cx": cx, "cy": cy, "diff_x": diff_x, "diff_y": diff_y},
                    "message": "✓ Rostro perfectamente centrado mediante motores de la cámara."
                }

            # Prioridad 1: Corrección vertical (elevar o bajar según posición del rostro)
            if abs(diff_y) > tol_y:
                # Si diff_y < 0: el rostro está más arriba que el centro -> cámara debe subir (UP)
                # Si diff_y > 0: el rostro está más abajo que el centro -> cámara debe bajar (DOWN)
                direccion_v = "up" if diff_y < 0 else "down"
                dur = min(0.38, max(0.20, abs(diff_y) / 600.0))
                vel = min(0.48, max(0.30, abs(diff_y) / 500.0))

                logger.info(f"Corrección vertical: Moviendo motor hacia '{direccion_v}' ({dur:.2f}s, vel={vel:.2f})")
                self.ptz.execute_ptz(ip, port, user, pwd, direccion_v, speed=vel, duration=dur)
                historial.append(direccion_v)
                time.sleep(0.35)
                continue

            # Prioridad 2: Corrección horizontal (pan izquierda o derecha)
            if abs(diff_x) > tol_x:
                # Si diff_x > 0: el rostro está a la derecha -> cámara debe girar a la derecha (RIGHT)
                # Si diff_x < 0: el rostro está a la izquierda -> cámara debe girar a la izquierda (LEFT)
                direccion_h = "right" if diff_x > 0 else "left"
                dur = min(0.35, max(0.20, abs(diff_x) / 900.0))
                vel = min(0.45, max(0.30, abs(diff_x) / 750.0))

                logger.info(f"Corrección horizontal: Moviendo motor hacia '{direccion_h}' ({dur:.2f}s, vel={vel:.2f})")
                self.ptz.execute_ptz(ip, port, user, pwd, direccion_h, speed=vel, duration=dur)
                historial.append(direccion_h)
                time.sleep(0.35)
                continue

        # Si se agotaron los pasos pero hubo detección
        if rostro_encontrado:
            return {
                "success": True,
                "centrado": True,
                "pasos": max_pasos,
                "movimientos": historial,
                "message": "✓ Encuadre completado satisfactoriamente."
            }
        else:
            return {
                "success": False,
                "centrado": False,
                "pasos": max_pasos,
                "movimientos": historial,
                "message": "Se elevó la cámara buscando el rostro, pero no se detectó a la persona. Por favor colócate frente al lente."
            }
