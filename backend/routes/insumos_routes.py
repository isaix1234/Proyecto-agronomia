"""
Rutas y endpoints de gestión de inventario, reactivos, trazabilidad de lotes,
semaforización de caducidades y alertas preventivas.
(Regla 4.2 PROJECT_CONTEXT.md)
"""

from datetime import date, datetime
from flask import Blueprint, request, jsonify
from backend.database import get_db_context
from backend.models.oltp_models import Insumo, MovimientoInsumo, Usuario, Zona
from vision.detector_insumos import detector_insumos

insumos_bp = Blueprint("insumos_bp", __name__)


# =============================================================================
# 1. CATÁLOGO DE INSUMOS Y SEMAFORIZACIÓN DE CADUCIDADES
# =============================================================================

@insumos_bp.route("/api/insumos", methods=["GET"])
def get_insumos():
    """
    Retorna el catálogo completo de insumos, reactivos e instrumental.
    Calcula dinámicamente los días restantes para la caducidad y semaforización:
    - CADUCADO: dias < 0 (Badge rojo)
    - POR_VENCER: 0 <= dias <= 60 (Badge amarillo)
    - VIGENTE: dias > 60 o sin fecha de vencimiento (Badge verde)
    
    Filtros soportados:
    - activos: bool (default True)
    - tipo: 'REACTIVO', 'INSTRUMENTO_DIGITAL', 'VIDRIERIA'
    - zona_id: int
    - filtro_caducidad: 'todos', 'por_vencer' (<= 60 días), 'caducados' (< 0 días), 'vigentes' (> 60 días)
    """
    solo_activos = request.args.get("activos", "true").lower() == "true"
    tipo_filtro = request.args.get("tipo", "").strip().upper()
    zona_id = request.args.get("zona_id", type=int)
    filtro_caducidad = request.args.get("filtro_caducidad", "todos").strip().lower()

    with get_db_context() as session:
        query = session.query(Insumo)
        if solo_activos:
            query = query.filter(Insumo.activo == True)
        if tipo_filtro:
            query = query.filter(Insumo.tipo == tipo_filtro)
        if zona_id:
            query = query.filter(Insumo.id_zona_origen == zona_id)

        insumos_raw = query.order_by(Insumo.tipo.asc(), Insumo.nombre.asc()).all()
        
        # Serializar y clasificar estados de caducidad
        data = []
        conteo_caducados = 0
        conteo_por_vencer = 0
        conteo_vigentes = 0

        for ins in insumos_raw:
            d_dict = ins.to_dict()
            estado = d_dict["estado_caducidad"]

            if estado == "CADUCADO":
                conteo_caducados += 1
            elif estado == "POR_VENCER":
                conteo_por_vencer += 1
            else:
                conteo_vigentes += 1

            # Aplicar filtro de caducidad si se solicita
            if filtro_caducidad == "caducados" and estado != "CADUCADO":
                continue
            elif filtro_caducidad == "por_vencer" and estado != "POR_VENCER":
                continue
            elif filtro_caducidad == "vigentes" and estado != "VIGENTE":
                continue

            data.append(d_dict)

        return jsonify({
            "success": True,
            "data": data,
            "total": len(data),
            "resumen_caducidad": {
                "total_caducados": conteo_caducados,
                "total_por_vencer_60d": conteo_por_vencer,
                "total_vigentes": conteo_vigentes
            }
        }), 200


@insumos_bp.route("/api/insumos/alertas_caducidad", methods=["GET"])
def get_alertas_caducidad():
    """
    Retorna exclusivamente los reactivos vencidos o que vencen en los próximos 30 días
    para notificaciones de bioseguridad en el panel web y la app móvil en Flutter.
    Ordenados por urgencia (días restantes ascendente).
    """
    with get_db_context() as session:
        # Consultar reactivos activos con fecha de caducidad
        reactivos = (
            session.query(Insumo)
            .filter(Insumo.activo == True, Insumo.fecha_caducidad != None)
            .all()
        )

        alertas = []
        for ins in reactivos:
            dias = ins.dias_restantes
            if dias is not None and dias <= 30:  # Caducados o próximos a vencer en <= 30 días
                alertas.append({
                    "id": ins.id,
                    "codigo_sku": ins.codigo_sku,
                    "nombre": ins.nombre,
                    "tipo": ins.tipo,
                    "numero_lote": ins.numero_lote or "S/L",
                    "fecha_caducidad": ins.fecha_caducidad.isoformat(),
                    "dias_restantes": dias,
                    "estado_caducidad": ins.estado_caducidad,
                    "severidad": "CRITICA" if dias < 0 else ("ALTA" if dias <= 15 else "MEDIA"),
                    "mensaje": (
                        f"¡REACTIVO CADUCADO! Venció hace {abs(dias)} días ({ins.fecha_caducidad}). Retirar de inmediato."
                        if dias < 0
                        else f"Reactivo próximo a caducar en {dias} días ({ins.fecha_caducidad})."
                    ),
                    "stock_actual": float(ins.stock_actual or 0.0),
                    "unidad_medida": ins.unidad_medida,
                    "temperatura_almacen": ins.temperatura_almacen,
                    "zona": ins.zona.nombre_zona if ins.zona else "Sin zona"
                })

        # Ordenar por urgencia: los más vencidos primero (-15, -5, 0, 1, 15...)
        alertas.sort(key=lambda a: a["dias_restantes"])

        caducados_count = sum(1 for a in alertas if a["dias_restantes"] < 0)
        por_vencer_count = sum(1 for a in alertas if a["dias_restantes"] >= 0)

        return jsonify({
            "success": True,
            "total_alertas": len(alertas),
            "caducados_criticos": caducados_count,
            "proximos_a_vencer_30d": por_vencer_count,
            "alertas": alertas
        }), 200


@insumos_bp.route("/api/insumos/<int:insumo_id>", methods=["GET"])
def get_insumo_detalle(insumo_id: int):
    """Retorna la ficha técnica y trazabilidad completa de un insumo."""
    with get_db_context() as session:
        ins = session.get(Insumo, insumo_id)
        if not ins:
            return jsonify({"success": False, "error": "Insumo no encontrado"}), 404
        return jsonify({"success": True, "data": ins.to_dict()}), 200


# =============================================================================
# 2. ALTA, EDICIÓN Y BAJA DE INSUMOS CON CAMPOS DE TRAZABILIDAD
# =============================================================================

@insumos_bp.route("/api/insumos", methods=["POST"])
def registrar_insumo():
    """
    Registra un nuevo reactivo, instrumento o material de vidriería,
    incluyendo lote, fechas de caducidad, temperatura y MSDS.
    """
    body = request.get_json(silent=True) or request.form.to_dict() or {}

    sku = body.get("codigo_sku", "").strip()
    nombre = body.get("nombre", "").strip()
    tipo = body.get("tipo", "REACTIVO").strip().upper()
    stock_inicial = float(body.get("stock_actual", 0.0))
    unidad_medida = body.get("unidad_medida", "unidad").strip()
    id_zona_origen = body.get("id_zona_origen")
    id_aruco = body.get("id_aruco_asociado")

    # Campos de trazabilidad de lote y caducidad
    numero_lote = body.get("numero_lote", "").strip() or None
    fecha_ingreso_str = body.get("fecha_ingreso")
    fecha_caducidad_str = body.get("fecha_caducidad")
    fecha_apertura_str = body.get("fecha_apertura")
    temperatura_almacen = body.get("temperatura_almacen", "Ambiente").strip()
    hoja_seguridad_url = body.get("hoja_seguridad_url", "").strip() or None

    if not sku or not nombre:
        return jsonify({"success": False, "error": "El código SKU y el nombre son obligatorios"}), 400

    if tipo not in ("REACTIVO", "INSTRUMENTO_DIGITAL", "VIDRIERIA"):
        return jsonify({"success": False, "error": "Tipo inválido. Debe ser REACTIVO, INSTRUMENTO_DIGITAL o VIDRIERIA"}), 400

    id_zona_val = int(id_zona_origen) if id_zona_origen not in (None, "", "null") else None
    id_aruco_val = int(id_aruco) if id_aruco not in (None, "", "null") else None

    # Parsear fechas opcionales
    def parse_date(d_str):
        if not d_str:
            return None
        try:
            return date.fromisoformat(str(d_str).split("T")[0])
        except ValueError:
            return None

    dt_ingreso = parse_date(fecha_ingreso_str) or date.today()
    dt_caducidad = parse_date(fecha_caducidad_str)
    dt_apertura = parse_date(fecha_apertura_str)

    with get_db_context() as session:
        # Validar SKU único
        if session.query(Insumo).filter_by(codigo_sku=sku).first():
            return jsonify({"success": False, "error": f"Ya existe un insumo con SKU '{sku}'"}), 409

        # Si tiene ArUco asociado, verificar que no esté repetido
        if id_aruco_val is not None:
            if session.query(Insumo).filter_by(id_aruco_asociado=id_aruco_val).first():
                return jsonify({"success": False, "error": f"El marcador ArUco #{id_aruco_val} ya está asignado a otro equipo"}), 409

        nuevo_insumo = Insumo(
            codigo_sku=sku,
            nombre=nombre,
            tipo=tipo,
            stock_actual=stock_inicial,
            unidad_medida=unidad_medida,
            id_zona_origen=id_zona_val,
            id_aruco_asociado=id_aruco_val,
            numero_lote=numero_lote,
            fecha_ingreso=dt_ingreso,
            fecha_caducidad=dt_caducidad,
            fecha_apertura=dt_apertura,
            temperatura_almacen=temperatura_almacen,
            hoja_seguridad_url=hoja_seguridad_url,
            activo=True
        )
        session.add(nuevo_insumo)
        session.flush()

        # Registrar movimiento inicial de alta
        if stock_inicial > 0:
            mov = MovimientoInsumo(
                id_insumo=nuevo_insumo.id,
                id_usuario=None,
                tipo_movimiento="ENTRADA",
                cantidad=stock_inicial,
                motivo=f"Alta inicial en catálogo. Lote: {numero_lote or 'S/L'}"
            )
            session.add(mov)

        session.commit()
        insumo_dict = nuevo_insumo.to_dict()

    return jsonify({
        "success": True,
        "message": f"Insumo '{nombre}' registrado exitosamente (Lote: {numero_lote or 'S/L'}).",
        "data": insumo_dict
    }), 201


@insumos_bp.route("/api/insumos/<int:insumo_id>", methods=["PUT"])
def actualizar_insumo(insumo_id: int):
    """Actualiza datos de catálogo, lotes, caducidad o configuración fiduciaria."""
    body = request.get_json(silent=True) or request.form.to_dict() or {}

    with get_db_context() as session:
        ins = session.get(Insumo, insumo_id)
        if not ins:
            return jsonify({"success": False, "error": "Insumo no encontrado"}), 404

        if "nombre" in body and body["nombre"].strip():
            ins.nombre = body["nombre"].strip()
        if "tipo" in body and body["tipo"].strip().upper() in ("REACTIVO", "INSTRUMENTO_DIGITAL", "VIDRIERIA"):
            ins.tipo = body["tipo"].strip().upper()
        if "unidad_medida" in body and body["unidad_medida"].strip():
            ins.unidad_medida = body["unidad_medida"].strip()
        if "id_zona_origen" in body:
            z_val = body["id_zona_origen"]
            ins.id_zona_origen = int(z_val) if z_val not in (None, "", "null") else None
        if "id_aruco_asociado" in body:
            a_val = body["id_aruco_asociado"]
            ins.id_aruco_asociado = int(a_val) if a_val not in (None, "", "null") else None
        if "numero_lote" in body:
            ins.numero_lote = body["numero_lote"].strip() or None
        if "temperatura_almacen" in body and body["temperatura_almacen"].strip():
            ins.temperatura_almacen = body["temperatura_almacen"].strip()
        if "hoja_seguridad_url" in body:
            ins.hoja_seguridad_url = body["hoja_seguridad_url"].strip() or None
        if "fecha_caducidad" in body:
            fc_val = body["fecha_caducidad"]
            if fc_val:
                try:
                    ins.fecha_caducidad = date.fromisoformat(str(fc_val).split("T")[0])
                except ValueError:
                    pass
            else:
                ins.fecha_caducidad = None
        if "fecha_apertura" in body:
            fa_val = body["fecha_apertura"]
            if fa_val:
                try:
                    ins.fecha_apertura = date.fromisoformat(str(fa_val).split("T")[0])
                except ValueError:
                    pass
            else:
                ins.fecha_apertura = None
        if "activo" in body:
            ins.activo = bool(body["activo"])

        session.flush()
        data = ins.to_dict()

    return jsonify({
        "success": True,
        "message": "Insumo actualizado correctamente",
        "data": data
    }), 200


@insumos_bp.route("/api/insumos/<int:insumo_id>", methods=["DELETE"])
def eliminar_insumo(insumo_id: int):
    """Baja lógica de insumo para conservar auditoría y trazabilidad histórica."""
    with get_db_context() as session:
        ins = session.get(Insumo, insumo_id)
        if not ins:
            return jsonify({"success": False, "error": "Insumo no encontrado"}), 404
        ins.activo = False
        session.flush()

    return jsonify({
        "success": True,
        "message": f"Insumo #{insumo_id} desactivado del catálogo."
    }), 200


# =============================================================================
# 3. TRANSACCIONES DE INVENTARIO CON REGLA DE BIOSEGURIDAD POR CADUCIDAD
# =============================================================================

@insumos_bp.route("/api/insumos/movimiento", methods=["POST"])
def registrar_movimiento_inventario():
    """
    Registra una transacción de inventario: 'ENTRADA', 'SALIDA', 'USO_PRACTICA', 'MERMA'.
    
    REGLA DE NEGOCIO Y BIOSEGURIDAD (PROJECT_CONTEXT.md):
    - Si un insumo está CADUCADO (fecha_caducidad < hoy), se RECHAZA cualquier movimiento
      de 'SALIDA' o 'USO_PRACTICA' para proteger la salud y la integridad de las prácticas.
    - Se permite el movimiento de 'MERMA' (descarte formal por caducidad).
    - Si el insumo está 'POR_VENCER' (<= 60 días), se emite una advertencia al usuario.
    """
    body = request.get_json(silent=True) or request.form.to_dict() or {}

    id_insumo = body.get("id_insumo")
    id_usuario = body.get("id_usuario")
    tipo_movimiento = str(body.get("tipo_movimiento", "")).strip().upper()
    cantidad = float(body.get("cantidad", 0.0))
    motivo = body.get("motivo", "").strip()

    if not id_insumo or cantidad <= 0:
        return jsonify({"success": False, "error": "Debe especificar id_insumo y una cantidad positiva"}), 400

    if tipo_movimiento not in ("ENTRADA", "SALIDA", "USO_PRACTICA", "MERMA"):
        return jsonify({"success": False, "error": "Tipo de movimiento no válido. Use ENTRADA, SALIDA, USO_PRACTICA o MERMA"}), 400

    id_user_val = int(id_usuario) if id_usuario not in (None, "", "null") else None

    with get_db_context() as session:
        ins = session.get(Insumo, int(id_insumo))
        if not ins:
            return jsonify({"success": False, "error": f"Insumo #{id_insumo} no encontrado"}), 404

        if id_user_val:
            u_check = session.get(Usuario, id_user_val)
            if not u_check:
                id_user_val = None

        docente_auto_detectado = None
        if not id_user_val and tipo_movimiento == "USO_PRACTICA":
            try:
                from backend.routes.api_routes import obtener_docente_responsable_actual
                doc = obtener_docente_responsable_actual()
                if doc and doc.get("id"):
                    id_user_val = doc["id"]
                    docente_auto_detectado = doc
                    if not motivo:
                        motivo = f"Práctica supervisada por {doc['nombre_completo']} ({doc.get('rol', 'Docente')})"
                    elif doc["nombre_completo"] not in motivo:
                        motivo = f"{motivo} [Responsable detectado: {doc['nombre_completo']}]"
            except Exception:
                pass

        # =========================================================================
        # REGLA CRÍTICA DE CADUCIDAD
        # =========================================================================
        estado_caducidad = ins.estado_caducidad
        dias_rest = ins.dias_restantes

        if estado_caducidad == "CADUCADO" and tipo_movimiento in ("SALIDA", "USO_PRACTICA"):
            return jsonify({
                "success": False,
                "error": (
                    f"BLOQUEO DE BIOSEGURIDAD: El reactivo '{ins.nombre}' (Lote: {ins.numero_lote or 'S/L'}) "
                    f"está CADUCADO desde hace {abs(dias_rest)} días (venció el {ins.fecha_caducidad}). "
                    f"Por protocolo de bioseguridad, está estrictamente prohibido su despacho o uso en prácticas. "
                    f"Para darlo de baja, registre un movimiento de tipo 'MERMA'."
                ),
                "bloqueado_por_caducidad": True,
                "estado_caducidad": "CADUCADO",
                "dias_restantes": dias_rest,
                "insumo": ins.to_dict()
            }), 400

        stock_anterior = float(ins.stock_actual or 0.0)

        # Ajuste de existencias
        if tipo_movimiento == "ENTRADA":
            nuevo_stock = stock_anterior + cantidad
        else:
            if stock_anterior < cantidad:
                return jsonify({
                    "success": False,
                    "error": f"Stock insuficiente para {tipo_movimiento}. Stock actual: {stock_anterior}, solicitado: {cantidad}"
                }), 400
            nuevo_stock = stock_anterior - cantidad

        ins.stock_actual = nuevo_stock

        movimiento = MovimientoInsumo(
            id_insumo=ins.id,
            id_usuario=id_user_val,
            tipo_movimiento=tipo_movimiento,
            cantidad=cantidad,
            motivo=motivo or f"Registro de {tipo_movimiento.lower()}"
        )
        session.add(movimiento)
        session.flush()

        mov_dict = movimiento.to_dict()
        ins_dict = ins.to_dict()

    # Si está por vencer, emitir advertencia preventiva en la respuesta
    advertencia = None
    if estado_caducidad == "POR_VENCER" and tipo_movimiento in ("SALIDA", "USO_PRACTICA"):
        advertencia = (
            f"ADVERTENCIA DE CADUCIDAD: El reactivo '{ins_dict['nombre']}' vence en {dias_rest} días "
            f"({ins_dict['fecha_caducidad']}). Priorizar su uso antes del vencimiento."
        )

    res_json = {
        "success": True,
        "message": f"Movimiento de {tipo_movimiento} registrado exitosamente. Stock actualizado a {nuevo_stock} {ins_dict['unidad_medida']}.",
        "movimiento": mov_dict,
        "insumo": ins_dict
    }
    if advertencia:
        res_json["advertencia_caducidad"] = advertencia

    return jsonify(res_json), 201


@insumos_bp.route("/api/insumos/movimientos", methods=["GET"])
def get_movimientos_insumo():
    """Consulta el historial de movimientos de inventario con filtros."""
    id_insumo = request.args.get("id_insumo", type=int)
    tipo_mov = request.args.get("tipo", "").strip().upper()
    limite = min(int(request.args.get("limite", 100)), 500)

    with get_db_context() as session:
        query = session.query(MovimientoInsumo)
        if id_insumo:
            query = query.filter(MovimientoInsumo.id_insumo == id_insumo)
        if tipo_mov in ("ENTRADA", "SALIDA", "USO_PRACTICA", "MERMA"):
            query = query.filter(MovimientoInsumo.tipo_movimiento == tipo_mov)

        movs = query.order_by(MovimientoInsumo.fecha_hora.desc()).limit(limite).all()
        data = [m.to_dict() for m in movs]

        return jsonify({
            "success": True,
            "data": data,
            "total": len(data)
        }), 200


@insumos_bp.route("/api/insumos/vision_status", methods=["GET"])
def get_insumos_vision_status():
    """Retorna los instrumentos y frascos detectados en vivo por la cámara de supervisión."""
    estado = detector_insumos.obtener_estado_inventario_en_vivo()
    return jsonify(estado), 200
