"""
=============================================================================
MOTOR DE SÍNTESIS DE VOZ DEL SERVIDOR / ESTACIÓN DE CONTROL
Proyecto E9: Laboratorio de Agronomía
=============================================================================
Emite anuncios por los altavoces de la estación de control y laboratorio
usando síntesis de voz en español de México (Microsoft Sabina).
Desacoplado mediante una cola en segundo plano (no bloquea el servidor).
"""

import queue
import logging
import threading
import time
from typing import Optional

logger = logging.getLogger("SpeakerEngine")
if not logger.handlers:
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter("[%(asctime)s] [Speaker] %(message)s", datefmt="%H:%M:%S"))
    logger.addHandler(h)
    logger.setLevel(logging.INFO)


class SpeakerEngine:
    """
    Administrador de reproducción de voz local en el servidor del laboratorio.
    """

    def __init__(self, rate: int = 155, volume: float = 1.0) -> None:
        self.rate = rate
        self.volume = volume
        self._queue: queue.Queue = queue.Queue(maxsize=10)
        self._thread: Optional[threading.Thread] = None
        self._running = False
        self._cooldown_frases = {}
        self._start_worker()

    def _start_worker(self) -> None:
        self._running = True
        self._thread = threading.Thread(target=self._worker_loop, daemon=True, name="SpeakerWorker")
        self._thread.start()

    def _worker_loop(self) -> None:
        """Hilo trabajador que inicializa el motor TTS en su propio hilo."""
        engine = None
        try:
            import pyttsx3
            engine = pyttsx3.init()
            engine.setProperty("rate", self.rate)
            engine.setProperty("volume", self.volume)

            # Buscar voz en español
            voces = engine.getProperty("voices")
            voz_es = None
            for v in voces:
                if "sabina" in v.name.lower() or "spanish" in v.name.lower() or "es-mx" in str(v.languages).lower() or "es" in str(v.languages).lower():
                    voz_es = v.id
                    break

            if voz_es:
                engine.setProperty("voice", voz_es)
                logger.info(f"Voz configurada en: {voz_es}")
            else:
                logger.info("Voz por defecto asignada.")
        except Exception as e:
            logger.warning(f"No se pudo inicializar pyttsx3 en el hilo: {e}")

        while self._running:
            try:
                texto = self._queue.get(timeout=1.0)
                if not texto:
                    continue

                if engine:
                    try:
                        engine.say(texto)
                        engine.runAndWait()
                    except Exception as ex:
                        logger.error(f"Error reproduciendo audio: {ex}")
                self._queue.task_done()
            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"Excepción en bucle de voz: {e}")

    def hablar(self, texto: str, cooldown_sec: float = 6.0) -> bool:
        """
        Encola un mensaje para ser pronunciado en los altavoces locales.
        Aplica control de cooldown para evitar repeticiones excesivas.
        """
        if not texto:
            return False

        ahora = time.time()
        ultimo = self._cooldown_frases.get(texto, 0.0)
        if (ahora - ultimo) < cooldown_sec:
            return False

        self._cooldown_frases[texto] = ahora

        try:
            # Si hay más de 3 mensajes acumulados, limpiar los viejos
            while self._queue.qsize() > 2:
                try:
                    self._queue.get_nowait()
                except Exception:
                    break

            self._queue.put_nowait(texto)
            logger.info(f"Mensaje encolado para reproducción: '{texto}'")
            return True
        except queue.Full:
            return False


# Instancia única compartida
speaker_engine = SpeakerEngine()
