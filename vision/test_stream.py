"""
=============================================================================
SCRIPT DE PRUEBA Y VISUALIZACIÓN DE STREAMING DE VIDEO EN VIVO
Proyecto E9: Laboratorio de Agronomía
=============================================================================
Prueba la conexión con la cámara Tapo C200 vía RTSP o conmutación a Webcam Local,
desplegando los FPS reales y el estado de la fuente en tiempo real sobre el video.

Controles:
  [Q] o cerrar ventana: Finalizar la visualización y liberar recursos.
"""

import sys
import time
import argparse
from pathlib import Path
import cv2
import numpy as np

# Configurar stdout para evitar errores de codificación en consolas de Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Agregar ruta base al path para importar el módulo vision
directorio_raiz = Path(__file__).resolve().parent.parent
if str(directorio_raiz) not in sys.path:
    sys.path.insert(0, str(directorio_raiz))

from vision.rtsp_stream import RTSPStreamReader, DEFAULT_RTSP_URL


def dibujar_hud(frame: np.ndarray, fuente: str, fps: float, ancho: int, alto: int) -> np.ndarray:
    """
    Superpone un panel HUD moderno con el estado de la fuente y los FPS reales.
    """
    overlay = frame.copy()
    
    # 1. Dimensiones y caja del encabezado superior
    panel_alto = 64
    cv2.rectangle(overlay, (0, 0), (ancho, panel_alto), (18, 22, 28), -1)
    
    # Aplicar transparencia para efecto glassmorphism
    alpha = 0.78
    cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0, frame)

    # 2. Línea divisoria inferior con acento
    color_acento = (0, 215, 115) if "RTSP" in fuente else (0, 165, 255)
    if fuente == RTSPStreamReader.SOURCE_DISCONNECTED:
        color_acento = (0, 0, 230)
    cv2.line(frame, (0, panel_alto), (ancho, panel_alto), color_acento, 2)

    # 3. Indicador de estado (círculo de color + texto)
    radio_indicador = 7
    pos_circulo = (24, 32)
    cv2.circle(frame, pos_circulo, radio_indicador, color_acento, -1)
    cv2.circle(frame, pos_circulo, radio_indicador + 2, (255, 255, 255), 1)

    # Texto de la fuente
    fuente_texto = f"Fuente: {fuente}"
    cv2.putText(
        frame,
        fuente_texto,
        (42, 38),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.75,
        (255, 255, 255),
        2,
        cv2.LINE_AA
    )

    # 4. Métrica de FPS Reales
    texto_fps = f"FPS: {fps:04.1f}"
    cv2.putText(
        frame,
        texto_fps,
        (380, 38),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.75,
        (0, 235, 255),
        2,
        cv2.LINE_AA
    )

    # 5. Resolución activa y ayuda para salir
    texto_res = f"Res: {ancho}x{alto}"
    cv2.putText(
        frame,
        texto_res,
        (560, 38),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.58,
        (180, 195, 205),
        1,
        cv2.LINE_AA
    )

    # Mensaje de tecla para salir (alineado a la derecha)
    texto_ayuda = "[Q] Salir"
    cv2.putText(
        frame,
        texto_ayuda,
        (ancho - 110, 38),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.65,
        (200, 200, 200),
        2,
        cv2.LINE_AA
    )

    return frame


def ejecutar_test_stream(
    rtsp_url: str = DEFAULT_RTSP_URL,
    auto_fallback: bool = True,
    timeout: float = 5.0,
    max_frames: int = None,
    headless: bool = False
) -> None:
    """
    Inicia la captura multihilo y despliega la ventana de visualización en vivo.
    """
    print("=" * 70)
    print("   MONITOR DE STREAMING DE VIDEO EN VIVO — EQUIPO E9")
    print("=" * 70)
    print(f" URL Objetivo: {rtsp_url}")
    print(f" Fallback:    {'Habilitado (Webcam Local 0)' if auto_fallback else 'Deshabilitado'}")
    print(f" Timeout:     {timeout} segundos")
    if headless:
        print(" Modo:        Headless (sin interfaz gráfica)")
    print("-" * 70)
    print(" Iniciando lector de video multihilo...")

    stream = RTSPStreamReader(
        rtsp_url=rtsp_url,
        fallback_index=0,
        timeout_sec=timeout,
        auto_fallback=auto_fallback
    )
    stream.start()

    nombre_ventana = "Laboratorio de Agronomia E9 - Monitoreo de Video"
    if not headless:
        cv2.namedWindow(nombre_ventana, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(nombre_ventana, 960, 540)

    # Variables para cálculo de FPS en el bucle de render
    render_fps = 0.0
    prev_render_time = time.time()
    esperando_primer_frame = True
    frames_procesados = 0

    try:
        while True:
            ret, frame = stream.read()
            now = time.time()

            # Cálculo de FPS del bucle de visualización
            dt = now - prev_render_time
            prev_render_time = now
            if dt > 0:
                render_fps = 0.85 * render_fps + 0.15 * (1.0 / dt)

            status = stream.get_status()
            fuente_actual = status["source_status"]

            if ret and frame is not None and frame.size > 0:
                frames_procesados += 1
                if esperando_primer_frame:
                    print(f"[OK] Primer fotograma recibido desde: {fuente_actual}")
                    esperando_primer_frame = False

                alto, ancho = frame.shape[:2]

                # Métrica de FPS: se priorizan los FPS reales de captura de la cámara
                fps_a_mostrar = status["fps"] if status["fps"] > 0.0 else render_fps

                # Dibujar HUD informativo
                frame_hud = dibujar_hud(
                    frame=frame,
                    fuente=fuente_actual,
                    fps=fps_a_mostrar,
                    ancho=ancho,
                    alto=alto
                )

                if not headless:
                    cv2.imshow(nombre_ventana, frame_hud)
                else:
                    if frames_procesados % 10 == 0:
                        print(f" [Headless] Cuadro #{frames_procesados} | {fuente_actual} | {fps_a_mostrar:.1f} FPS")

                if max_frames and frames_procesados >= max_frames:
                    print(f"\n[INFO] Límite de {max_frames} fotogramas alcanzado.")
                    break

            else:
                if not headless:
                    # Si aún no hay frame disponible, mostrar pantalla de espera
                    placeholder = np.zeros((480, 854, 3), dtype=np.uint8)
                    placeholder[:] = (25, 28, 33)
                    cv2.putText(
                        placeholder,
                        f"Conectando a {fuente_actual}...",
                        (180, 240),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.8,
                        (0, 200, 255),
                        2,
                        cv2.LINE_AA
                    )
                    cv2.putText(
                        placeholder,
                        "Espere o presione [Q] para cancelar",
                        (220, 280),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.55,
                        (150, 160, 170),
                        1,
                        cv2.LINE_AA
                    )
                    cv2.imshow(nombre_ventana, placeholder)
                time.sleep(0.01)

            if not headless:
                # Esperar 1 ms y capturar tecla presionada
                tecla = cv2.waitKey(1) & 0xFF
                if tecla == ord('q') or tecla == ord('Q'):
                    print("\n[INFO] Salida solicitada por el usuario (tecla 'Q').")
                    break

                # Si el usuario cierra la ventana con la 'X' de la barra de título
                if cv2.getWindowProperty(nombre_ventana, cv2.WND_PROP_VISIBLE) < 1:
                    print("\n[INFO] Ventana cerrada por el usuario.")
                    break

    except KeyboardInterrupt:
        print("\n[INFO] Interrupción por teclado (Ctrl+C).")

    finally:
        print(" Liberando recursos y deteniendo hilo de video...")
        stream.stop()
        if not headless:
            cv2.destroyAllWindows()
        print(" [OK] Visualización finalizada correctamente.\n")


def parse_args():
    parser = argparse.ArgumentParser(description="Monitor de video en vivo para Laboratorio de Agronomía (E9)")
    parser.add_argument(
        "--url",
        type=str,
        default=DEFAULT_RTSP_URL,
        help="URL RTSP de la cámara (por defecto Tapo C200)"
    )
    parser.add_argument(
        "--no-fallback",
        action="store_true",
        help="Desactiva la conmutación a webcam local"
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=5.0,
        help="Segundos de timeout antes de conmutar a fallback (default: 5.0)"
    )
    parser.add_argument(
        "--max-frames",
        type=int,
        default=None,
        help="Número máximo de cuadros a procesar antes de salir (útil para pruebas)"
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Ejecuta en modo sin ventana gráfica (modo consola)"
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    ejecutar_test_stream(
        rtsp_url=args.url,
        auto_fallback=not args.no_fallback,
        timeout=args.timeout,
        max_frames=args.max_frames,
        headless=args.headless
    )
