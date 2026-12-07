"""
=============================================================================
PUNTO DE ENTRADA PRINCIPAL — APLICACIÓN WEB FLASK (EQUIPO E9)
Laboratorio de Agronomía: Monitoreo Biométrico, Video en Vivo y Gestión
=============================================================================
Levanta el servidor web en 0.0.0.0:5000 para acceso desde PC y dispositivos móviles.
"""

import sys
import json
import socket
import threading
from pathlib import Path

# Configurar sys.path con la raíz del proyecto para importaciones limpias
directorio_raiz = Path(__file__).resolve().parent.parent
if str(directorio_raiz) not in sys.path:
    sys.path.insert(0, str(directorio_raiz))

from flask import Flask, render_template, send_from_directory, jsonify
from flask_cors import CORS

from backend.database import engine, Base
from backend.init_db import sync_database
from backend.routes.api_routes import api_bp, sincronizar_rostros_en_memoria, sincronizar_config_aruco_en_memoria
from backend.routes.aruco_generator import aruco_bp
from backend.routes.insumos_routes import insumos_bp
from backend.services.sync_service import iniciar_demonio_hibrido



def obtener_ip_local() -> str:
    """Detecta la IP local de la máquina en la red Wi-Fi/LAN."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.2)
        # No necesita conectarse realmente a internet, solo determina interfaz de salida
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


_hilo_udp_discovery = None


def iniciar_descubrimiento_udp(puerto_http: int = 5000, puerto_udp: int = 5005) -> None:
    """
    Hilo demonio UDP en 0.0.0.0:5005 para auto-descubrimiento instantáneo (<100ms)
    desde celulares y tabletas en la misma red Wi-Fi / LAN.
    """
    global _hilo_udp_discovery
    if _hilo_udp_discovery is not None and _hilo_udp_discovery.is_alive():
        return

    def _responder_udp():
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        except Exception:
            pass
        try:
            sock.bind(("0.0.0.0", puerto_udp))
            print(f"[*] [AUTO-DISCOVERY] Escuchando paquetes UDP en puerto {puerto_udp}...")
            while True:
                try:
                    data, addr = sock.recvfrom(1024)
                    msg = data.decode("utf-8", errors="ignore").strip()
                    if msg.startswith("AGROVISION_DISCOVER"):
                        ip_local = obtener_ip_local()
                        respuesta = json.dumps({
                            "success": True,
                            "service": "AgroVision",
                            "ip": ip_local,
                            "port": puerto_http,
                            "url": f"http://{ip_local}:{puerto_http}"
                        }).encode("utf-8")
                        sock.sendto(respuesta, addr)
                except Exception:
                    pass
        except Exception as e:
            print(f"[!] [AUTO-DISCOVERY] No se pudo abrir UDP {puerto_udp}: {e}")
        finally:
            try:
                sock.close()
            except Exception:
                pass

    _hilo_udp_discovery = threading.Thread(target=_responder_udp, daemon=True, name="UDPDiscovery")
    _hilo_udp_discovery.start()


def create_app() -> Flask:
    """Fábrica de la aplicación Flask."""
    app = Flask(
        __name__,
        template_folder=str(Path(__file__).resolve().parent / "templates"),
        static_folder=str(Path(__file__).resolve().parent / "static")
    )

    # Configuración general
    app.config["SECRET_KEY"] = "agronomia_e9_secret_key_2026_biosecurity"
    app.config["MAX_CONTENT_LENGTH"] = 48 * 1024 * 1024  # 48 MB max upload (soporta ráfagas de 18 fotos)

    # Habilitar CORS para integración móvil (Flutter) o clientes externos
    CORS(app, resources={r"/api/*": {"origins": "*"}})

    # Inicializar y sincronizar tablas + sembrar datos por defecto
    try:
        sync_database()
        sincronizar_rostros_en_memoria()
        sincronizar_config_aruco_en_memoria()
    except Exception as e:
        print(f"[!] Advertencia al sincronizar base de datos o biometría: {e}")

    # Registrar blueprints
    app.register_blueprint(api_bp)
    app.register_blueprint(aruco_bp)
    app.register_blueprint(insumos_bp)

    # Iniciar demonio de sincronización híbrida (Edge Local <-> Nube Supabase)
    iniciar_demonio_hibrido()

    # Iniciar respondedor UDP de auto-descubrimiento en LAN
    iniciar_descubrimiento_udp(puerto_http=5000, puerto_udp=5005)


    # Rutas frontend
    @app.route("/")
    def index():
        """Ruta principal: Centro de Monitoreo y Administración."""
        return render_template("index.html")

    @app.route("/api/info", methods=["GET"])
    def system_info():
        """Información del entorno y direcciones de acceso."""
        ip = obtener_ip_local()
        return jsonify({
            "success": True,
            "sistema": "Plataforma de Bioseguridad y Monitoreo — Laboratorio Agronomía (AgroVision)",
            "ip_local": ip,
            "url_pc": "http://localhost:5000",
            "url_movil": f"http://{ip}:5000",
            "puerto": 5000
        })

    @app.errorhandler(Exception)
    def handle_global_exception(e):
        import traceback
        traceback.print_exc()
        return jsonify({"success": False, "error": str(e), "traceback": traceback.format_exc()}), 500

    return app


app = create_app()


if __name__ == "__main__":
    ip_red = obtener_ip_local()
    puerto = 5000

    print("\n" + "=" * 75)
    print("   CENTRO DE MONITOREO Y GESTIÓN — LABORATORIO DE AGRONOMÍA (E9)")
    print("=" * 75)
    print(f" [PC Local]:         http://localhost:{puerto}")
    print(f" [Dispositivo Móvil]: http://{ip_red}:{puerto}")
    print(" Conexión abierta en 0.0.0.0:5000 para acceso desde cualquier dispositivo.")
    print("=" * 75 + "\n")

    # Ejecutar en 0.0.0.0 para acceso tanto local como desde el celular en la misma Wi-Fi
    app.run(host="0.0.0.0", port=puerto, debug=False, threaded=True)
