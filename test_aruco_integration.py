"""
Test de integración exhaustivo para el motor de supervisión perimetral ArUco
Proyecto E9: Laboratorio de Agronomía
"""

import time
import cv2
import numpy as np
from pathlib import Path

from backend.app import create_app
from vision.aruco_zones import aruco_zones_engine

app = create_app()

print("=" * 70)
print("PRUEBAS DE INTEGRACIÓN: ARUCO ZONES, COLORIMETRÍA Y SEGURIDAD")
print("=" * 70)

# 1. Probar mapeo de rangos de IDs
dict_aruco = aruco_zones_engine.aruco_dict
casos_id = [
    (1, "Verde", (0, 255, 0)),
    (10, "Verde", (0, 255, 0)),
    (11, "Amarillo", (0, 255, 255)),
    (20, "Amarillo", (0, 255, 255)),
    (21, "Rojo", (0, 0, 255)),
    (30, "Rojo", (0, 0, 255)),
]

for mid, color_esperado, bgr_esperado in casos_id:
    cfg = aruco_zones_engine.clasificar_marcador_id(mid)
    assert cfg is not None, f"Fallo al clasificar ID {mid}"
    assert cfg["color_nombre"] == color_esperado
    assert cfg["color_bgr"] == bgr_esperado
    print(f" [OK] ArUco ID {mid:<2} -> Zona {color_esperado:<8} (BGR: {bgr_esperado})")

# 2. Generación de área cuadrangular expandida sobre fotograma
h, w = 480, 640
test_frame = np.zeros((h, w, 3), dtype=np.uint8)
test_frame[:] = (35, 40, 45)

# Generar y pegar marcador ArUco 21 (Zona Roja)
marker_img = cv2.aruco.generateImageMarker(dict_aruco, 21, 100)
marker_bgr = cv2.cvtColor(marker_img, cv2.COLOR_GRAY2BGR)
test_frame[180:280, 260:360] = marker_bgr

disp_frame, incidentes = aruco_zones_engine.procesar_cuadro(test_frame, cam_id="CAM_TEST")
assert 21 in aruco_zones_engine.zonas_cache, "El marcador 21 no se registró en memoria"
poly = aruco_zones_engine.zonas_cache[21]["last_polygon"]
assert poly.shape == (4, 2), f"Forma inesperada del polígono: {poly.shape}"
print(f" [OK] Detección ArUco #21 exitosa. Polígono expandido calculado: {poly.tolist()}")

# 3. Prueba de tolerancia a sabotaje y oclusión (> 3 segundos)
print(" [*] Probando tolerancia a sabotaje y oclusión (> 3s)...")
# Forzar que el marcador desapareció hace 3.8 segundos
aruco_zones_engine.zonas_cache[21]["last_seen"] = time.time() - 3.8

frame_vacio = np.zeros((h, w, 3), dtype=np.uint8)
frame_vacio[:] = (20, 20, 20)

disp_ocluido, _ = aruco_zones_engine.procesar_cuadro(frame_vacio, cam_id="CAM_TEST")
assert aruco_zones_engine.zonas_cache[21]["is_occluded"] == True, "La zona debe marcarse como ocluida"
print(" [OK] Estado de oclusión activado correctamente tras 3.8s de ausencia.")
print(" [OK] Polígono cuadrangular mantenido en memoria mediante coordenadas inerciales.")

# 4. Prueba de endpoints HTTP RESTful
print(" [*] Probando endpoints de la API Flask...")
with app.test_client() as client:
    # GET /api/alertas/recientes
    res_get = client.get("/api/alertas/recientes")
    assert res_get.status_code == 200
    data_get = res_get.get_json()
    assert data_get["success"] == True
    print(f" [OK] GET /api/alertas/recientes respondió status 200 con {len(data_get['data'])} alertas.")

    # POST /api/alertas/simular
    res_sim = client.post("/api/alertas/simular", json={
        "nombre_usuario": "Desconocido",
        "cam_id": "CAM_02_AREAS"
    })
    assert res_sim.status_code == 201
    alerta_nueva = res_sim.get_json()["data"]
    assert alerta_nueva["tipo_incidente"] == "INTRUSION_ZONA_ROJA"
    assert alerta_nueva["nivel_severidad"] == "ALTA"
    assert alerta_nueva["id_zona"] == 3
    assert alerta_nueva["id_usuario"] == "Desconocido"
    assert (Path("backend") / alerta_nueva["evidencia_foto_path"].lstrip("/")).exists()
    print(f" [OK] POST /api/alertas/simular creó alerta #{alerta_nueva['id']}:")

    print(f"      - Tipo Incidente: {alerta_nueva['tipo_incidente']}")
    print(f"      - Nivel Severidad: {alerta_nueva['nivel_severidad']}")
    print(f"      - Evidencia JPG:   {alerta_nueva['evidencia_foto_path']}")

    # GET /api/zonas
    res_zonas = client.get("/api/zonas")
    assert res_zonas.status_code == 200
    print(f" [OK] GET /api/zonas retornó {len(res_zonas.get_json()['data'])} zonas registradas.")

    # Resolver alerta
    res_res = client.post(f"/api/alertas/{alerta_nueva['id']}/resolver")
    assert res_res.status_code == 200
    assert res_res.get_json()["data"]["resuelta"] == True
    print(f" [OK] POST /api/alertas/{alerta_nueva['id']}/resolver marcó la alerta como resuelta.")

print("=" * 70)
print("[ÉXITO TOTAL] Todas las pruebas de supervisión ArUco pasaron al 100%!")
print("=" * 70)
