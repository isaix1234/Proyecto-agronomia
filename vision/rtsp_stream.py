"""
=============================================================================
MÓDULO DE ADQUISICIÓN DE VIDEO RTSP MULTIHILO CON FALLBACK A WEBCAM
Proyecto E9: Laboratorio de Agronomía
=============================================================================
Implementa captura de video de baja latencia (búfer = 1) en un hilo secundario
con conmutación automática (fallback) a la webcam local ante fallos de red.
"""

import os
import time
import logging
import threading
from typing import Optional, Tuple
from pathlib import Path
import cv2
import numpy as np

# Cargar variables de entorno desde .env si existe
def _cargar_env() -> None:
    rutas = [
        Path.cwd() / ".env",
        Path(__file__).resolve().parent.parent / ".env",
        Path(__file__).resolve().parent / ".env",
    ]
    for r in rutas:
        if r.exists():
            with open(r, "r", encoding="utf-8") as f:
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

# Configurar opciones de FFmpeg para forzar transporte TCP en RTSP
# y evitar corrupción de macrobloques H.264 sobre Wi-Fi.
os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;tcp"

# Configuración por defecto de la cámara Tapo C200
DEFAULT_USER = os.getenv("CAMERA_USER", "isaix1234")
DEFAULT_PASSWORD = os.getenv("CAMERA_PASSWORD", "56t78.89H")
DEFAULT_IP = os.getenv("CAMERA_IP", "192.168.43.233")
DEFAULT_PORT = os.getenv("CAMERA_PORT", "554")
DEFAULT_STREAM = os.getenv("CAMERA_STREAM", "stream2")

DEFAULT_RTSP_URL = os.getenv(
    "RTSP_URL",
    f"rtsp://{DEFAULT_USER}:{DEFAULT_PASSWORD}@{DEFAULT_IP}:{DEFAULT_PORT}/{DEFAULT_STREAM}"
)

# Configuración de logging
logger = logging.getLogger("RTSPStreamReader")
if not logger.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter(
        "[%(asctime)s] [%(levelname)s] [VisionStream] %(message)s",
        datefmt="%H:%M:%S"
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


class RTSPStreamReader:
    """
    Lector de flujo de video multihilo optimizado para tiempo real.
    
    Características:
    - Ejecución en hilo desacoplado (evita congelar el bucle principal de IA).
    - cv2.CAP_FFMPEG con búfer unitario (CAP_PROP_BUFFERSIZE = 1) para descartar fotogramas viejos.
    - Mecanismo de fallback automático: conmuta a webcam local (índice 0)
      si la cámara RTSP no responde o pierde la conexión por más de timeout_sec.
    """

    SOURCE_RTSP = "Tapo C200 RTSP"
    SOURCE_WEBCAM = "Webcam Local"
    SOURCE_DISCONNECTED = "Desconectado"

    def __init__(
        self,
        rtsp_url: str = DEFAULT_RTSP_URL,
        fallback_index: int = 0,
        timeout_sec: float = 8.0,
        auto_fallback: bool = True
    ) -> None:
        """
        Inicializa el lector de video.

        :param rtsp_url: URL RTSP completa de la cámara (Tapo C200).
        :param fallback_index: Índice de la cámara local de respaldo (por defecto 0).
        :param timeout_sec: Tiempo máximo en segundos para conectar o recuperar fotogramas.
        :param auto_fallback: Si es True, activa la webcam cuando falle el stream RTSP.
        """
        self.rtsp_url: str = rtsp_url
        self.fallback_index: int = fallback_index
        self.timeout_sec: float = timeout_sec
        self.auto_fallback: bool = auto_fallback

        # Estado de la captura
        self.cap: Optional[cv2.VideoCapture] = None
        self.source_status: str = self.SOURCE_DISCONNECTED
        self.is_running: bool = False
        self.is_connected: bool = False

        # Datos del fotograma y sincronización
        self._frame: Optional[np.ndarray] = None
        self._lock: threading.Lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None

        # Métricas de rendimiento
        self.fps: float = 0.0
        self.frame_count: int = 0
        self._fps_counter: int = 0
        self._fps_timer: float = time.time()

    def start(self) -> "RTSPStreamReader":
        """Inicia el hilo de captura en segundo plano."""
        if self.is_running:
            logger.warning("El hilo de captura ya está en ejecución.")
            return self

        self.is_running = True
        self.source_status = "Conectando..."
        self._thread = threading.Thread(target=self._worker_loop, daemon=True, name="RTSPReaderThread")
        self._thread.start()
        logger.info("Hilo de captura iniciado.")
        return self

    def wait_until_ready(self, timeout: float = 8.0) -> bool:
        """
        Espera de forma bloqueante hasta obtener el primer fotograma válido o agotar el tiempo.
        
        :param timeout: Tiempo máximo de espera en segundos.
        :return: True si hay un fotograma listo para ser consumido, False si expiró el tiempo.
        """
        inicio = time.time()
        while (time.time() - inicio) < timeout:
            with self._lock:
                if self._frame is not None and self.is_connected:
                    return True
            time.sleep(0.05)
        return False

    def _open_rtsp_capture(self) -> Optional[cv2.VideoCapture]:
        """Intenta abrir la conexión RTSP con FFmpeg y búfer = 1 dentro del timeout."""
        logger.info(f"Intentando conectar a Tapo C200: {self.rtsp_url}")
        
        # Envoltorio con timeout para evitar bloqueos indefinidos en cv2.VideoCapture
        capture_container = {"cap": None}

        def _open_target():
            try:
                cap = cv2.VideoCapture(self.rtsp_url, cv2.CAP_FFMPEG)
                if cap.isOpened():
                    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                    capture_container["cap"] = cap
                else:
                    cap.release()
            except Exception as ex:
                logger.error(f"Error al abrir RTSP: {ex}")

        t = threading.Thread(target=_open_target, daemon=True)
        t.start()
        t.join(timeout=self.timeout_sec)

        cap = capture_container.get("cap")
        if cap is not None and cap.isOpened():
            # Permitir hasta 5.0s para decodificar el primer I-frame H.264
            start_check = time.time()
            frame_obtained = False
            while (time.time() - start_check) < 5.0:
                ret, test_frame = cap.read()
                if ret and test_frame is not None and test_frame.size > 0:
                    frame_obtained = True
                    break
                time.sleep(0.05)

            if frame_obtained:
                logger.info("[OK] Conexión RTSP establecida con Tapo C200.")
                return cap
            else:
                logger.warning("Cámara RTSP abrió conexión pero no envió fotogramas válidos en 5s.")
                cap.release()

        return None

    def _open_fallback_capture(self) -> Optional[cv2.VideoCapture]:
        """Abre la webcam local (índice 0) como fuente de respaldo."""
        logger.warning(f"Activando fallback a Webcam Local (índice {self.fallback_index})...")
        try:
            # En Windows cv2.CAP_DSHOW suele ser más rápido para inicializar cámaras web
            cap = cv2.VideoCapture(self.fallback_index, cv2.CAP_DSHOW)
            if not cap.isOpened():
                # Reintento con backend estándar
                cap = cv2.VideoCapture(self.fallback_index)

            if cap.isOpened():
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                # Opcional: resolución estándar 1280x720 o 640x480
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
                logger.info("[OK] Fallback exitoso: Webcam Local activa y capturando.")
                return cap
            else:
                logger.error("No se pudo abrir la Webcam Local.")
                cap.release()
        except Exception as ex:
            logger.error(f"Excepción al abrir Webcam Local: {ex}")

        return None

    def force_reconnect(self) -> bool:
        """Fuerza la reconexión inmediata al flujo RTSP de la cámara."""
        logger.info(f"Forzando reconexión inmediata de RTSP a {self.rtsp_url}...")
        rtsp_cap = self._open_rtsp_capture()
        if rtsp_cap is not None:
            with self._lock:
                old_cap = self.cap
                self.cap = rtsp_cap
                self.source_status = self.SOURCE_RTSP
                self.is_connected = True
            if old_cap is not None:
                try:
                    old_cap.release()
                except Exception:
                    pass
            logger.info("[OK] Reconexión manual exitosa a Tapo C200.")
            return True
        return False

    def _worker_loop(self) -> None:
        """Bucle principal de ejecución del hilo secundario."""
        # 1. Primer intento: Conectar a Tapo C200
        self.cap = self._open_rtsp_capture()
        if self.cap is not None:
            self.source_status = self.SOURCE_RTSP
            self.is_connected = True
        elif self.auto_fallback:
            self.cap = self._open_fallback_capture()
            if self.cap is not None:
                self.source_status = self.SOURCE_WEBCAM
                self.is_connected = True
            else:
                self.source_status = self.SOURCE_DISCONNECTED
                self.is_connected = False
        else:
            self.source_status = self.SOURCE_DISCONNECTED
            self.is_connected = False

        last_successful_read = time.time()
        last_rtsp_retry = time.time()

        # 2. Bucle continuo de captura
        while self.is_running:
            now = time.time()

            # Si estamos en fallback a Webcam o desconectados, y tenemos URL RTSP configurada,
            # reintentar periódicamente (cada 12 segundos) reconectar al flujo RTSP real
            if self.rtsp_url and self.source_status != self.SOURCE_RTSP and (now - last_rtsp_retry > 12.0):
                last_rtsp_retry = now
                logger.info(f"Verificando disponibilidad de Tapo C200 ({self.rtsp_url})...")
                rtsp_cap = self._open_rtsp_capture()
                if rtsp_cap is not None:
                    logger.info("[OK] Flujo RTSP recuperado. Promoviendo de vuelta a Tapo C200.")
                    with self._lock:
                        old_cap = self.cap
                        self.cap = rtsp_cap
                        self.source_status = self.SOURCE_RTSP
                        self.is_connected = True
                    if old_cap is not None:
                        try:
                            old_cap.release()
                        except Exception:
                            pass
                    last_successful_read = now

            if self.cap is not None and self.cap.isOpened():
                ret, frame = self.cap.read()
                now = time.time()

                if ret and frame is not None and frame.size > 0:
                    with self._lock:
                        self._frame = frame
                        self.is_connected = True

                    # Cálculo de FPS exacto en intervalos de 0.5 segundos para actualización ágil
                    self._fps_counter += 1
                    elapsed_fps = now - self._fps_timer
                    if elapsed_fps >= 0.5:
                        self.fps = self._fps_counter / elapsed_fps
                        self._fps_counter = 0
                        self._fps_timer = now

                    self.frame_count += 1
                    last_successful_read = now

                else:
                    # No se obtuvo fotograma
                    time.sleep(0.005)

                    # Verificar si se superó el umbral de timeout
                    if (now - last_successful_read) > self.timeout_sec:
                        logger.warning(
                            f"Pérdida de señal en '{self.source_status}' por más de {self.timeout_sec}s."
                        )
                        self._handle_disconnection()
                        last_successful_read = time.time()
            else:
                # No hay captura abierta; intentar reestablecer conexión o fallback
                time.sleep(1.0)
                if self.is_running:
                    self._handle_disconnection()

        # Al terminar bucle, liberar recursos
        self._release_current_capture()

    def _handle_disconnection(self) -> None:
        """Gestiona la desconexión conmutando a fallback o reintentando RTSP."""
        self._release_current_capture()

        # Si estábamos en RTSP y falló, pasar a Webcam Local si está habilitado
        if self.source_status == self.SOURCE_RTSP and self.auto_fallback:
            logger.info("Conmutando automáticamente a Webcam Local...")
            self.cap = self._open_fallback_capture()
            if self.cap is not None:
                self.source_status = self.SOURCE_WEBCAM
                self.is_connected = True
                return

        # Si ya estábamos en Webcam o si falló el fallback, reintentar RTSP
        logger.info("Reintentando conexión con cámara Tapo C200...")
        self.cap = self._open_rtsp_capture()
        if self.cap is not None:
            self.source_status = self.SOURCE_RTSP
            self.is_connected = True
        elif self.auto_fallback:
            self.cap = self._open_fallback_capture()
            if self.cap is not None:
                self.source_status = self.SOURCE_WEBCAM
                self.is_connected = True
            else:
                self.source_status = self.SOURCE_DISCONNECTED
                self.is_connected = False
        else:
            self.source_status = self.SOURCE_DISCONNECTED
            self.is_connected = False

    def _release_current_capture(self) -> None:
        """Libera de manera segura la instancia actual de VideoCapture."""
        if self.cap is not None:
            try:
                self.cap.release()
            except Exception as e:
                logger.error(f"Error liberando VideoCapture: {e}")
            self.cap = None

    def read(self) -> Tuple[bool, Optional[np.ndarray]]:
        """
        Devuelve el fotograma más reciente almacenado en memoria.

        :return: (True, frame) si hay un fotograma válido disponible, (False, None) si no.
        """
        with self._lock:
            if self._frame is None:
                return False, None
            return True, self._frame.copy()

    def get_status(self) -> dict:
        """Retorna diccionario con el estado operativo del stream."""
        return {
            "source_status": self.source_status,
            "fps": round(self.fps, 1),
            "is_connected": self.is_connected,
            "is_running": self.is_running,
            "frame_count": self.frame_count,
            "rtsp_url": self.rtsp_url
        }

    def stop(self) -> None:
        """Detiene el hilo de lectura y libera los recursos de video."""
        self.is_running = False
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        self._release_current_capture()
        logger.info("Lector de video detenido.")

    def __enter__(self) -> "RTSPStreamReader":
        return self.start()

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.stop()
