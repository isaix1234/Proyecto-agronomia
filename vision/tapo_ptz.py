"""
=============================================================================
CONTROL PTZ PARA CÁMARA TAPO C200 (Y CÁMARAS COMPATIBLES CON ONVIF)
Proyecto E9: Laboratorio de Agronomía
=============================================================================
Implementa el protocolo estándar ONVIF Profile S sobre HTTP/SOAP (puerto 2020)
con autenticación WS-Security (PasswordDigest). Permite movimientos continuos
(izquierda, derecha, arriba, abajo), parada (stop) y centrado absoluto (reset).
"""

import os
import time
import base64
import hashlib
import logging
import threading
from datetime import datetime, timezone
from typing import Dict, Optional, Tuple
import requests

logger = logging.getLogger("TapoPTZ")
if not logger.handlers:
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter("[%(asctime)s] [TapoPTZ] %(message)s", datefmt="%H:%M:%S"))
    logger.addHandler(h)
    logger.setLevel(logging.INFO)


class TapoPTZController:
    """
    Controlador de movimiento PTZ mediante el servicio ONVIF de la cámara Tapo C200.
    """

    def __init__(self, timeout: float = 4.0) -> None:
        self.timeout = timeout
        self._cached_tokens: Dict[str, str] = {}  # ip -> profile_token

    def _build_wsse_header(self, username: str, password: str) -> str:
        """
        Construye el encabezado de seguridad WS-Security con PasswordDigest según
        la especificación OASIS WSS Username Token Profile 1.0.
        PasswordDigest = Base64(SHA-1(nonce_bytes + created_utc_bytes + password_bytes))
        """
        nonce_raw = os.urandom(16)
        nonce_b64 = base64.b64encode(nonce_raw).decode("utf-8")
        created = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")

        hasher = hashlib.sha1()
        hasher.update(nonce_raw)
        hasher.update(created.encode("utf-8"))
        hasher.update(password.encode("utf-8"))
        digest_b64 = base64.b64encode(hasher.digest()).decode("utf-8")

        return f"""<s:Header>
    <wsse:Security xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
                   xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd">
      <wsse:UsernameToken>
        <wsse:Username>{username}</wsse:Username>
        <wsse:Password Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordDigest">{digest_b64}</wsse:Password>
        <wsse:Nonce EncodingType="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-soap-message-security-1.0#Base64Binary">{nonce_b64}</wsse:Nonce>
        <wsu:Created>{created}</wsu:Created>
      </wsse:UsernameToken>
    </wsse:Security>
  </s:Header>"""

    def _post_soap(self, ip: str, port: int, service_path: str, body_xml: str, username: str, password: str) -> requests.Response:
        """Envía una petición SOAP firmada con WS-Security al servicio ONVIF especificado."""
        url = f"http://{ip}:{port}{service_path}"
        envelope = f"""<?xml version="1.0" encoding="utf-8"?>
<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope">
  {self._build_wsse_header(username, password)}
  <s:Body>
    {body_xml}
  </s:Body>
</s:Envelope>"""

        headers = {"Content-Type": "application/soap+xml; charset=utf-8"}
        return requests.post(url, data=envelope, headers=headers, timeout=self.timeout)

    def get_profile_token(self, ip: str, port: int, username: str, password: str) -> str:
        """Obtiene el token de perfil de medios de la cámara (por defecto 'profile_1')."""
        cache_key = f"{ip}:{port}"
        if cache_key in self._cached_tokens:
            return self._cached_tokens[cache_key]

        try:
            body = '<trt:GetProfiles xmlns:trt="http://www.onvif.org/ver10/media/wsdl"/>'
            resp = self._post_soap(ip, port, "/onvif/media_service", body, username, password)
            if resp.status_code == 200:
                import re
                tokens = re.findall(r'token="([^"]+)"', resp.text)
                for t in tokens:
                    if "profile" in t.lower():
                        self._cached_tokens[cache_key] = t
                        return t
                if tokens:
                    self._cached_tokens[cache_key] = tokens[0]
                    return tokens[0]
        except Exception as e:
            logger.warning(f"No se pudo consultar GetProfiles para {ip}: {e}")

        # Fallback estándar para Tapo C200
        return "profile_1"

    def stop(self, ip: str, port: int, username: str, password: str, token: str) -> bool:
        """Detiene cualquier movimiento PTZ en curso."""
        try:
            body = f"""<tptz:Stop xmlns:tptz="http://www.onvif.org/ver20/ptz/wsdl">
  <tptz:ProfileToken>{token}</tptz:ProfileToken>
  <tptz:PanTilt>true</tptz:PanTilt>
</tptz:Stop>"""
            resp = self._post_soap(ip, port, "/onvif/ptz_service", body, username, password)
            return resp.status_code == 200
        except Exception as e:
            logger.warning(f"Error enviando PTZ Stop a {ip}: {e}")
            return False

    def move_continuous(
        self,
        ip: str,
        port: int,
        username: str,
        password: str,
        pan_speed: float = 0.0,
        tilt_speed: float = 0.0,
        duration: float = 0.45
    ) -> Tuple[bool, str]:
        """
        Ejecuta un movimiento a una velocidad especificada durante 'duration' segundos y luego detiene la cámara.
        
        :param pan_speed: Velocidad horizontal (-1.0 izquierda a +1.0 derecha).
        :param tilt_speed: Velocidad vertical (-1.0 abajo a +1.0 arriba).
        :param duration: Duración del pulso de movimiento en segundos.
        """
        token = self.get_profile_token(ip, port, username, password)
        try:
            body = f"""<tptz:ContinuousMove xmlns:tptz="http://www.onvif.org/ver20/ptz/wsdl"
                                    xmlns:tt="http://www.onvif.org/ver10/schema">
  <tptz:ProfileToken>{token}</tptz:ProfileToken>
  <tptz:Velocity>
    <tt:PanTilt x="{pan_speed:.2f}" y="{tilt_speed:.2f}"/>
  </tptz:Velocity>
</tptz:ContinuousMove>"""

            resp = self._post_soap(ip, port, "/onvif/ptz_service", body, username, password)
            if resp.status_code != 200:
                return False, f"Respuesta de la cámara {resp.status_code}: {resp.text[:120]}"

            # Esperar duración del pulso
            time.sleep(duration)

            # Detener movimiento
            self.stop(ip, port, username, password, token)
            return True, f"Movimiento completado ({duration}s)"
        except Exception as e:
            logger.error(f"Fallo en move_continuous para {ip}: {e}")
            # Asegurar parada
            try:
                self.stop(ip, port, username, password, token)
            except Exception:
                pass
            return False, str(e)

    def reset_position(self, ip: str, port: int, username: str, password: str) -> Tuple[bool, str]:
        """Centra la cámara en su posición de referencia inicial (0.0, 0.0)."""
        token = self.get_profile_token(ip, port, username, password)
        try:
            body = f"""<tptz:AbsoluteMove xmlns:tptz="http://www.onvif.org/ver20/ptz/wsdl"
                                  xmlns:tt="http://www.onvif.org/ver10/schema">
  <tptz:ProfileToken>{token}</tptz:ProfileToken>
  <tptz:Position>
    <tt:PanTilt x="0.0" y="0.0"/>
  </tptz:Position>
</tptz:AbsoluteMove>"""

            resp = self._post_soap(ip, port, "/onvif/ptz_service", body, username, password)
            if resp.status_code == 200:
                return True, "Cámara re-centrada a posición inicial (0, 0)"
            else:
                return False, f"Error al centrar: {resp.status_code}"
        except Exception as e:
            logger.error(f"Fallo al resetear posición para {ip}: {e}")
            return False, str(e)

    def execute_ptz(
        self,
        ip: str,
        port: int,
        username: str,
        password: str,
        action: str,
        speed: float = 0.45,
        duration: float = 0.4
    ) -> Tuple[bool, str]:
        """
        Interpreta y despacha el comando solicitado.
        Acciones admitidas: 'left'/'izquierda', 'right'/'derecha', 'up'/'arriba', 'down'/'abajo', 'reset'/'centrar'.
        """
        act = action.lower().strip()
        logger.info(f"Despachando comando PTZ '{act}' para cámara en {ip}:{port}")

        if act in ["left", "izquierda"]:
            return self.move_continuous(ip, port, username, password, pan_speed=-speed, tilt_speed=0.0, duration=duration)
        elif act in ["right", "derecha"]:
            return self.move_continuous(ip, port, username, password, pan_speed=speed, tilt_speed=0.0, duration=duration)
        elif act in ["up", "arriba"]:
            return self.move_continuous(ip, port, username, password, pan_speed=0.0, tilt_speed=speed, duration=duration)
        elif act in ["down", "abajo"]:
            return self.move_continuous(ip, port, username, password, pan_speed=0.0, tilt_speed=-speed, duration=duration)
        elif act in ["reset", "centrar", "home"]:
            return self.reset_position(ip, port, username, password)
        else:
            return False, f"Acción '{action}' no reconocida"


# Instancia compartida del controlador PTZ
tapo_ptz = TapoPTZController()
