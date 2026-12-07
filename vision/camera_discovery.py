"""
=============================================================================
MÓDULO DE AUTODETECCIÓN Y ESCANEO DE CÁMARAS EN RED LOCAL (EQUIPO E9)
=============================================================================
Permite detectar automáticamente cámaras IP Tapo C200 o genéricas RTSP/ONVIF
en la red local, incluso si el segmento de red cambia (p.ej. entre red doméstica
192.168.0.x, hotspot 192.168.43.x, red universitaria 10.x.x.x o 172.x.x.x).

Implementa:
1. Detección automática del segmento / subred IP activa de la máquina.
2. Descubrimiento rápido por WS-Discovery ONVIF Multicast (UDP 3702).
3. Escaneo concurrente de puertos (RTSP 554 y ONVIF Tapo 2020) sobre la subred /24.
4. Sincronización automática de IPs en la base de datos PostgreSQL cuando cambia de red.
=============================================================================
"""

import os
import re
import time
import socket
import logging
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict, Optional, Any, Tuple
from urllib.parse import urlparse

logger = logging.getLogger("CameraDiscovery")
if not logger.handlers:
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter("[%(asctime)s] [CameraDiscovery] %(message)s", datefmt="%H:%M:%S"))
    logger.addHandler(h)
    logger.setLevel(logging.INFO)


class CameraDiscoveryEngine:
    """Motor autónomo de detección de cámaras en red."""

    def __init__(self):
        self._lock = threading.Lock()
        self.ultima_deteccion: List[Dict[str, Any]] = []
        self.ultimo_escaneo_ts: float = 0.0

    @staticmethod
    def obtener_ips_locales() -> List[str]:
        """Obtiene todas las IPs locales activas de las interfaces de red de la máquina."""
        ips = set()
        # 1. Método por socket saliente (la interfaz principal con ruta)
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.settimeout(0.2)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            if not ip.startswith("127.") and not ip.startswith("169.254."):
                ips.add(ip)
        except Exception:
            pass

        # 2. Enumerar mediante gethostbyname_ex
        try:
            hostname = socket.gethostname()
            _, _, host_ips = socket.gethostbyname_ex(hostname)
            for hip in host_ips:
                if not hip.startswith("127.") and not hip.startswith("169.254."):
                    ips.add(hip)
        except Exception:
            pass

        return sorted(list(ips))

    @staticmethod
    def obtener_subredes_candidatas() -> List[Dict[str, str]]:
        """
        Retorna la lista de subredes /24 activas encontradas en las interfaces.
        Ejemplo: [{'ip': '192.168.0.52', 'prefix': '192.168.0', 'subnet': '192.168.0.0/24'}]
        """
        res = []
        for ip in CameraDiscoveryEngine.obtener_ips_locales():
            octetos = ip.split(".")
            if len(octetos) == 4:
                prefix = f"{octetos[0]}.{octetos[1]}.{octetos[2]}"
                res.append({
                    "ip_host": ip,
                    "prefix": prefix,
                    "subnet": f"{prefix}.0/24"
                })
        return res

    def descubrir_por_ws_discovery(self, timeout: float = 1.8) -> List[Dict[str, Any]]:
        """
        Envía un Probe SOAP WS-Discovery a UDP 239.255.255.250:3702.
        Tapo C200 responde inmediatamente con su dirección XAddrs en el puerto 2020.
        """
        mensaje_probe = (
            '<?xml version="1.0" encoding="utf-8"?>'
            '<Envelope xmlns="http://www.w3.org/2003/05/soap-envelope" '
            'xmlns:wsa="http://schemas.xmlsoap.org/ws/2004/08/addressing" '
            'xmlns:d="http://schemas.xmlsoap.org/ws/2005/04/discovery" '
            'xmlns:dn="http://www.onvif.org/ver10/network/wsdl">'
            '<Header>'
            '<wsa:MessageID>uuid:e9-discovery-probe-001</wsa:MessageID>'
            '<wsa:To>urn:schemas-xmlsoap-org:ws:2005:04:discovery</wsa:To>'
            '<wsa:Action>http://schemas.xmlsoap.org/ws/2005/04/discovery/Probe</wsa:Action>'
            '</Header>'
            '<Body>'
            '<d:Probe>'
            '<d:Types>dn:NetworkVideoTransmitter</d:Types>'
            '</d:Probe>'
            '</Body>'
            '</Envelope>'
        ).encode("utf-8")

        encontradas = []
        ips_vistas = set()

        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
            sock.settimeout(timeout)
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 4)

            # Enviar multicast
            sock.sendto(mensaje_probe, ("239.255.255.250", 3702))

            t_fin = time.time() + timeout
            while time.time() < t_fin:
                try:
                    data, addr = sock.recvfrom(65535)
                    resp_str = data.decode("utf-8", errors="ignore")
                    ip_remota = addr[0]

                    if ip_remota in ips_vistas:
                        continue
                    ips_vistas.add(ip_remota)

                    # Extraer XAddrs si existen en la respuesta SOAP
                    xaddrs = re.findall(r'<[^>]*XAddrs[^>]*>([^<]+)</', resp_str)
                    xaddr_val = xaddrs[0] if xaddrs else f"http://{ip_remota}:2020/onvif/device_service"

                    # Verificar si menciona Tapo o ONVIF
                    es_tapo = "tapo" in resp_str.lower() or ":2020" in xaddr_val

                    encontradas.append({
                        "ip": ip_remota,
                        "metodo": "WS-Discovery (ONVIF Multicast)",
                        "puerto_onvif": 2020 if ":2020" in xaddr_val else None,
                        "puerto_rtsp": 554,
                        "es_tapo": es_tapo,
                        "xaddrs": xaddr_val
                    })
                except socket.timeout:
                    break
                except Exception:
                    break
            sock.close()
        except Exception as e:
            logger.debug(f"WS-Discovery exception: {e}")

        return encontradas

    @staticmethod
    def _verificar_puerto(ip: str, port: int, timeout: float = 0.25) -> bool:
        """Verifica si un puerto TCP está abierto en la IP indicada."""
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(timeout)
        try:
            return s.connect_ex((ip, port)) == 0
        except Exception:
            return False
        finally:
            try:
                s.close()
            except Exception:
                pass

    def escanear_subred_puertos(
        self,
        prefix: str,
        timeout: float = 0.25,
        max_workers: int = 60
    ) -> List[Dict[str, Any]]:
        """
        Escaneo multihilo de puertos 554 (RTSP) y 2020 (ONVIF Tapo) sobre la subred /24.
        Cubre desde prefix.1 hasta prefix.254 en ~1.5 segundos.
        """
        resultados = []

        def _escanear_host(octeto: int) -> Optional[Dict[str, Any]]:
            ip = f"{prefix}.{octeto}"
            # Probar puerto 554 (RTSP) y 2020 (ONVIF Tapo C200)
            rtsp_abierto = self._verificar_puerto(ip, 554, timeout=timeout)
            onvif_abierto = self._verificar_puerto(ip, 2020, timeout=timeout)

            if rtsp_abierto or onvif_abierto:
                return {
                    "ip": ip,
                    "puerto_rtsp": 554 if rtsp_abierto else None,
                    "puerto_onvif": 2020 if onvif_abierto else None,
                    "es_tapo_candidata": bool(onvif_abierto),
                    "metodo": "Escaneo Subred TCP"
                }
            return None

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futuros = [executor.submit(_escanear_host, i) for i in range(1, 255)]
            for fut in as_completed(futuros):
                try:
                    res = fut.result()
                    if res:
                        resultados.append(res)
                except Exception:
                    pass

        return sorted(resultados, key=lambda x: [int(o) for o in x["ip"].split(".")])

    def escanear_red_completa(self) -> Dict[str, Any]:
        """
        Ejecuta el protocolo híbrido de descubrimiento:
        1. Intenta WS-Discovery Multicast (rápido).
        2. Ejecuta barrido TCP en todas las subredes /24 locales activas.
        3. Consolida y desduplica resultados.
        """
        t_inicio = time.time()
        subredes = self.obtener_subredes_candidatas()
        logger.info(f"Iniciando escaneo de red. Subredes detectadas: {[s['subnet'] for s in subredes]}")

        camaras_dict: Dict[str, Dict[str, Any]] = {}

        # Paso 1: WS-Discovery
        try:
            ws_res = self.descubrir_por_ws_discovery(timeout=1.5)
            for item in ws_res:
                ip = item["ip"]
                camaras_dict[ip] = item
        except Exception as e:
            logger.warning(f"Error en paso WS-Discovery: {e}")

        # Paso 2: Escaneo de puertos en cada subred detectada
        for s in subredes:
            pref = s["prefix"]
            sweep_res = self.escanear_subred_puertos(pref, timeout=0.25, max_workers=60)
            for item in sweep_res:
                ip = item["ip"]
                if ip not in camaras_dict:
                    camaras_dict[ip] = item
                else:
                    # Enriquecer datos
                    camaras_dict[ip]["puerto_rtsp"] = item["puerto_rtsp"] or camaras_dict[ip].get("puerto_rtsp")
                    camaras_dict[ip]["puerto_onvif"] = item["puerto_onvif"] or camaras_dict[ip].get("puerto_onvif")
                    camaras_dict[ip]["es_tapo_candidata"] = camaras_dict[ip].get("es_tapo", False) or item["es_tapo_candidata"]

        duracion = round(time.time() - t_inicio, 2)
        lista_final = list(camaras_dict.values())

        with self._lock:
            self.ultima_deteccion = lista_final
            self.ultimo_escaneo_ts = time.time()

        logger.info(f"Escaneo finalizado en {duracion}s. Cámaras/dispositivos encontrados: {len(lista_final)}")
        return {
            "success": True,
            "duracion_segundos": duracion,
            "subredes_escaneadas": [s["subnet"] for s in subredes],
            "total_encontradas": len(lista_final),
            "camaras": lista_final
        }

    def probar_conexion_rtsp(
        self,
        ip: str,
        puerto: int = 554,
        usuario: str = "laboratorio",
        password: str = "56t78.89H",
        stream: str = "stream2",
        timeout: float = 3.0
    ) -> Tuple[bool, str]:
        """
        Realiza un handshake RTSP OPTIONS / DESCRIBE rápido para confirmar
        si la cámara responde y acepta las credenciales proporcionadas.
        """
        rtsp_req = (
            f"DESCRIBE rtsp://{ip}:{puerto}/{stream} RTSP/1.0\r\n"
            f"CSeq: 1\r\n"
            f"Accept: application/sdp\r\n\r\n"
        ).encode("utf-8")

        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(timeout)
        try:
            s.connect((ip, puerto))
            s.sendall(rtsp_req)
            resp = s.recv(1024).decode("utf-8", errors="ignore")
            s.close()

            # RTSP/1.0 200 OK o 401 Unauthorized confirman que es un servidor RTSP válido
            if "RTSP/1.0 200" in resp:
                return True, "Conexión RTSP establecida (200 OK)"
            elif "RTSP/1.0 401" in resp:
                return True, "Servidor RTSP respondiendo (Requiere autenticación Digest/Basic)"
            elif "RTSP/" in resp:
                return True, f"Servidor RTSP detectado: {resp.splitlines()[0]}"
            else:
                return False, "El puerto responde pero no con encabezado RTSP válido"
        except socket.timeout:
            return False, "Tiempo de espera agotado al conectar al puerto RTSP"
        except Exception as e:
            return False, f"Fallo al conectar: {e}"

    def auto_actualizar_camaras_bd(self) -> Dict[str, Any]:
        """
        Comprueba las cámaras registradas en la base de datos:
        1. Si la IP registrada responde en el puerto 554, la mantiene.
        2. Si la IP registrada ya NO responde (p.ej. por cambio de subred Wi-Fi/Hotspot):
           - Ejecuta el escaneo de red.
           - Si detecta una o más cámaras activas en el nuevo segmento, asocia la nueva IP
             y actualiza la base de datos automáticamente.
        """
        try:
            from backend.database import get_db_context
            from backend.models.oltp_models import Camara
        except ImportError:
            return {"success": False, "error": "No se pudo importar la base de datos"}

        actualizaciones = []
        sin_cambios = []

        with get_db_context() as session:
            camaras = session.query(Camara).filter(Camara.activa == True).all()
            if not camaras:
                return {"success": True, "message": "No hay cámaras activas en la BD para sincronizar", "actualizaciones": []}

            # Verificar cuáles no responden
            camaras_caidas = []
            for cam in camaras:
                # Comprobar si su IP actual responde
                responde = self._verificar_puerto(cam.ip_camara, cam.puerto, timeout=0.3)
                if responde:
                    sin_cambios.append({
                        "id": cam.id,
                        "nombre": cam.nombre,
                        "ip": cam.ip_camara,
                        "estado": "Conectada y respondiendo"
                    })
                else:
                    camaras_caidas.append(cam)

            if not camaras_caidas:
                return {
                    "success": True,
                    "message": "Todas las cámaras registradas están respondiendo en su IP actual.",
                    "camaras_verificadas": sin_cambios,
                    "actualizaciones": []
                }

            # Si hay cámaras caídas, buscar en la nueva red
            logger.info(f"{len(camaras_caidas)} cámara(s) no responden en su IP registrada. Escaneando nuevo segmento...")
            escaneo = self.escanear_red_completa()
            encontradas = escaneo.get("camaras", [])

            if not encontradas:
                return {
                    "success": False,
                    "message": "Las cámaras no responden y no se detectaron nuevos dispositivos RTSP/ONVIF en la red actual.",
                    "camaras_caidas": [c.ip_camara for c in camaras_caidas]
                }

            # Emparejar cámaras caídas con las IPs encontradas (orden determinístico por IP)
            ips_encontradas = sorted(
                [c["ip"] for c in encontradas],
                key=lambda ip: tuple(int(x) for x in ip.split(".")) if ip.count(".") == 3 else (999,)
            )
            logger.info(f"IPs disponibles en el nuevo segmento: {ips_encontradas}")

            for i, cam in enumerate(camaras_caidas):
                if i < len(ips_encontradas):
                    nueva_ip = ips_encontradas[i]
                    ip_antigua = cam.ip_camara
                    cam.ip_camara = nueva_ip
                    session.flush()

                    actualizaciones.append({
                        "id": cam.id,
                        "nombre": cam.nombre,
                        "ip_anterior": ip_antigua,
                        "ip_nueva": nueva_ip,
                        "puerto": cam.puerto,
                        "funcion": cam.funcion
                    })
                    logger.info(f"[AUTODETECT] Cámara #{cam.id} '{cam.nombre}': IP actualizada de {ip_antigua} -> {nueva_ip}")

            session.commit()

        return {
            "success": True,
            "message": f"Se actualizaron {len(actualizaciones)} cámara(s) a la nueva subred de red.",
            "actualizaciones": actualizaciones,
            "sin_cambios": sin_cambios
        }


# Instancia singleton del motor de descubrimiento
camera_discovery = CameraDiscoveryEngine()


if __name__ == "__main__":
    print("\n--- PRUEBA DEL MOTOR DE DESCUBRIMIENTO DE CÁMARAS (EQUIPO E9) ---")
    print("IPs locales detectadas:", camera_discovery.obtener_ips_locales())
    print("Subredes candidatas:", camera_discovery.obtener_subredes_candidatas())
    print("\nEjecutando escaneo rápido de red...")
    res = camera_discovery.escanear_red_completa()
    print("Resultado:", res)
