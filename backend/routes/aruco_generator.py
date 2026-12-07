"""
=============================================================================
GENERADOR DE ETIQUETAS Y MARCADORES ARUCO (DICT_4X4_50) — EQUIPO E9
=============================================================================
Genera imágenes fiduciarias de alta precisión para:
1. Marcadores de Mesa / Zonas de Bioseguridad (10x10 cm):
   - ID 1 (Zona Verde — Libre Tránsito y Teoría)
   - ID 11 (Zona Amarilla — Mesa Técnica de Suelos y pH)
   - ID 21 (Zona Roja — Cabina de Bioseguridad y Microbiología)
2. Marcadores Miniatura para Instrumental Crítico (3.5x3.5 cm):
   - ID 40: Medidor de pH Digital Multiparámetro
   - ID 41: Balanza Analítica de Humedad de Suelos
   - ID 42: Agitador Magnético con Calefacción
   - Instrumental dinámico registrado en la base de datos PostgreSQL
=============================================================================
"""

import io
from typing import Optional
from datetime import datetime
from typing import Optional
from flask import Blueprint, Response, render_template, request, jsonify, send_file
import cv2
import numpy as np

from backend.database import get_db_context
from backend.models.oltp_models import Insumo, Zona, ConfigAruco

aruco_bp = Blueprint("aruco", __name__, url_prefix="/api/aruco")

# Diccionario ArUco estándar definido para el laboratorio
ARUCO_DICT = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)


def generar_matriz_aruco(marker_id: int, size_px: int = 500, border_bits: int = 1, padding_px: Optional[int] = None) -> np.ndarray:
    """
    Genera la matriz de imagen del marcador ArUco especificado con margen blanco
    perimetral obligatorio (quiet zone) para detección fiduciaria infalible en cámaras.
    """
    if padding_px is None:
        padding_px = max(24, int(size_px * 0.08))

    inner_size = max(50, size_px - (2 * padding_px))
    if hasattr(cv2.aruco, "generateImageMarker"):
        raw_marker = cv2.aruco.generateImageMarker(ARUCO_DICT, marker_id, inner_size, borderBits=border_bits)
    else:
        raw_marker = cv2.aruco.drawMarker(ARUCO_DICT, marker_id, inner_size, borderBits=border_bits)

    # Agregar zona de silencio blanca perimetral (crucial para OpenCV detectMarkers)
    bordered = cv2.copyMakeBorder(
        raw_marker,
        padding_px, padding_px, padding_px, padding_px,
        cv2.BORDER_CONSTANT,
        value=255
    )
    return bordered


@aruco_bp.route("/marker/<int:marker_id>.png", methods=["GET"])
@aruco_bp.route("/marker/<int:marker_id>", methods=["GET"])
def get_aruco_marker_image(marker_id: int):
    """
    Retorna la imagen PNG pura del marcador ArUco para embeber o descargar.
    Parámetros opcionales query:
    - size: tamaño en píxeles (default 500)
    - border: bits de borde negro (default 1)
    """
    size = int(request.args.get("size", 500))
    border = int(request.args.get("border", 1))

    if marker_id < 0 or marker_id >= 50:
        return jsonify({"success": False, "error": f"ID ArUco {marker_id} fuera de rango (0-49) para DICT_4X4_50"}), 400

    img = generar_matriz_aruco(marker_id, size_px=size, border_bits=border)
    success, buffer = cv2.imencode(".png", img)
    if not success:
        return jsonify({"success": False, "error": "Error al codificar imagen PNG"}), 500

    return Response(buffer.tobytes(), mimetype="image/png")


@aruco_bp.route("/generar_hoja_impresion", methods=["GET"])
def generar_hoja_impresion():
    """
    Retorna la vista imprimible lista con formato CSS @media print profesional.
    Respeta las configuraciones dinámicas de ConfigAruco (medida en cm, color, zona y escala).
    """
    medida_override = request.args.get("medida_cm", type=float)
    etiquetas_mesa = []
    instrumentos = []
    configs_por_id = {}

    try:
        with get_db_context() as session:
            configs_db = (
                session.query(ConfigAruco)
                .filter(ConfigAruco.activo == True)
                .order_by(ConfigAruco.marker_id.asc())
                .all()
            )
            for c in configs_db:
                configs_por_id[c.marker_id] = c
                if c.zona_codigo != "Instrumental_Sensible":
                    med_cm = round(float(medida_override or c.medida_cm or 10.0), 1)
                    etiquetas_mesa.append({
                        "id": c.marker_id,
                        "zona": c.etiqueta,
                        "codigo": c.zona_codigo,
                        "color_hex": c.color_hex or "#10b981",
                        "descripcion": f"Zona {c.zona_codigo} • Escala {c.escala_zona:.1f}x ({c.factor_ancho:.2f}×{c.factor_alto:.2f})",
                        "aforo": "Zona Crítica" if c.es_critica else "Supervisión",
                        "rango": f"ID #{c.marker_id}",
                        "medida_cm": med_cm,
                        "img_cm": round(med_cm * 0.72, 2),
                    })

            insumos_db = (
                session.query(Insumo)
                .filter(Insumo.id_aruco_asociado != None)
                .order_by(Insumo.id_aruco_asociado.asc())
                .all()
            )
            for ins in insumos_db:
                cfg_inst = configs_por_id.get(ins.id_aruco_asociado)
                med_inst = round(float(cfg_inst.medida_cm), 1) if cfg_inst else 3.5
                instrumentos.append({
                    "id_aruco": ins.id_aruco_asociado,
                    "nombre": ins.nombre,
                    "sku": ins.codigo_sku,
                    "zona": ins.zona.nombre_zona if ins.zona else "Mesa de Prácticas",
                    "codigo_color": ins.zona.codigo_color if ins.zona else "Amarilla_Suelos",
                    "medida_cm": med_inst,
                    "img_cm": round(med_inst * 0.88, 2),
                })
    except Exception as e:
        print(f"[!] Error consultando configuraciones/instrumental para hoja de impresión: {e}")

    if not etiquetas_mesa:
        med_def = round(float(medida_override or 10.0), 1)
        etiquetas_mesa = [
            {
                "id": 1,
                "zona": "Zona Verde — Área Teórica",
                "codigo": "Verde_Teoria",
                "color_hex": "#10b981",
                "descripcion": "Delimitación de mesa para libre tránsito, cómputo y registro.",
                "aforo": "Aforo máx: 25 pers.",
                "rango": "IDs 1-10",
                "medida_cm": med_def,
                "img_cm": round(med_def * 0.72, 2),
            },
            {
                "id": 11,
                "zona": "Zona Amarilla — Suelos y pH",
                "codigo": "Amarilla_Suelos",
                "color_hex": "#f59e0b",
                "descripcion": "Mesa de análisis físico-químico, potenciómetros y humedad.",
                "aforo": "Aforo máx: 10 pers. (Agronomía)",
                "rango": "IDs 11-20",
                "medida_cm": med_def,
                "img_cm": round(med_def * 0.72, 2),
            },
            {
                "id": 21,
                "zona": "Zona Roja — Microbiología",
                "codigo": "Roja_Microbiologia",
                "color_hex": "#ef4444",
                "descripcion": "Cabina de bioseguridad, cultivo y reactivos controlados.",
                "aforo": "Zona Crítica",
                "rango": "IDs 21-30",
                "medida_cm": med_def,
                "img_cm": round(med_def * 0.72, 2),
            }
        ]

    if not instrumentos:
        instrumentos = [
            {"id_aruco": 40, "nombre": "Medidor de pH Digital", "sku": "INS-PH-040", "zona": "Mesa Técnica de Suelos", "codigo_color": "Amarilla_Suelos", "medida_cm": 3.5, "img_cm": 3.1},
            {"id_aruco": 41, "nombre": "Balanza de Humedad", "sku": "INS-BAL-041", "zona": "Mesa Técnica de Suelos", "codigo_color": "Amarilla_Suelos", "medida_cm": 3.5, "img_cm": 3.1},
            {"id_aruco": 42, "nombre": "Agitador Magnético", "sku": "INS-AGI-042", "zona": "Mesa General", "codigo_color": "Verde_Teoria", "medida_cm": 3.5, "img_cm": 3.1},
        ]

    return render_template(
        "impresion_aruco.html",
        etiquetas_mesa=etiquetas_mesa,
        instrumentos=instrumentos,
        fecha_emision=datetime.now().strftime("%d/%m/%Y %H:%M")
    )
