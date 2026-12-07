"""
Modelos ORM de SQLAlchemy para la capa OLTP del Laboratorio de Agronomía (E9)
"""

from datetime import date, datetime
from sqlalchemy import Column, Integer, String, Boolean, ForeignKey, DateTime, Date, Float, func, Text
from sqlalchemy.orm import relationship
from backend.database import Base


class Rol(Base):
    """
    Rol y niveles de acceso a zonas del laboratorio:
    - Verde_Teoria (libre tránsito)
    - Amarilla_Suelos (técnica)
    - Roja_Microbiologia (bioseguridad y reactivos tóxicos)
    """
    __tablename__ = "roles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    nombre = Column(String(50), unique=True, nullable=False)  # Admin, Docente, Alumno Agronomía, Laboratorista
    permiso_zona_verde = Column(Boolean, default=True, nullable=False)
    permiso_zona_amarilla = Column(Boolean, default=False, nullable=False)
    permiso_zona_roja = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    usuarios = relationship("Usuario", back_populates="rol", cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "nombre": self.nombre,
            "permiso_zona_verde": self.permiso_zona_verde,
            "permiso_zona_amarilla": self.permiso_zona_amarilla,
            "permiso_zona_roja": self.permiso_zona_roja,
            "total_usuarios": len(self.usuarios) if self.usuarios is not None else 0
        }


class Usuario(Base):
    """
    Personal del laboratorio registrado para control biométrico y perimetral.
    """
    __tablename__ = "usuarios"

    id = Column(Integer, primary_key=True, autoincrement=True)
    matricula = Column(String(50), unique=True, nullable=False)
    nombre_completo = Column(String(150), nullable=False)
    correo = Column(String(150), unique=True, nullable=False)
    id_rol = Column(Integer, ForeignKey("roles.id", ondelete="RESTRICT"), nullable=False)
    foto_referencia_url = Column(String(255), nullable=True)  # URL pública estática
    foto_path = Column(String(255), nullable=True)            # Ruta absoluta en el servidor
    vector_facial = Column(Text, nullable=True)               # Embedding facial JSON (128 floats SFace)
    password_hash = Column(String(255), nullable=True)        # Hash seguro de contraseña (Werkzeug)
    activo = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    rol = relationship("Rol", back_populates="usuarios")
    accesos = relationship("BitacoraAcceso", back_populates="usuario", cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "matricula": self.matricula,
            "nombre_completo": self.nombre_completo,
            "correo": self.correo,
            "id_rol": self.id_rol,
            "rol_nombre": self.rol.nombre if self.rol else None,
            "foto_referencia_url": self.foto_referencia_url,
            "foto_path": self.foto_path,
            "tiene_biometria": bool(self.vector_facial),
            "tiene_password": bool(self.password_hash),
            "activo": self.activo,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }


class Camara(Base):
    """
    Cámaras IP Tapo C200 o genéricas RTSP para monitoreo en vivo y visión artificial.
    Clasificación por función:
    - ACCESO_PUERTA (Reconocimiento facial y control de acceso)
    - SUPERVISION_LABORATORIO (Colorimetría de mesas y ArUco)
    """
    __tablename__ = "camaras"

    id = Column(Integer, primary_key=True, autoincrement=True)
    nombre = Column(String(100), nullable=False)
    ip_camara = Column(String(50), nullable=False)
    puerto = Column(Integer, default=554, nullable=False)
    usuario_rtsp = Column(String(100), nullable=False)
    password_rtsp = Column(String(100), nullable=False)
    tipo_stream = Column(String(20), default="stream2", nullable=False)  # stream1 (alta) / stream2 (baja)
    ubicacion_zona = Column(String(50), default="Verde_Teoria", nullable=False)  # Verde_Teoria, Amarilla_Suelos, Roja_Microbiologia
    funcion = Column(String(30), default="ACCESO_PUERTA", nullable=False)  # ACCESO_PUERTA o SUPERVISION_LABORATORIO
    activa = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    accesos = relationship("BitacoraAcceso", back_populates="camara", cascade="all, delete-orphan")

    def get_rtsp_url(self) -> str:
        """Construye la URL RTSP completa para la captura de video."""
        return f"rtsp://{self.usuario_rtsp}:{self.password_rtsp}@{self.ip_camara}:{self.puerto}/{self.tipo_stream}"

    def to_dict(self, include_credentials: bool = False) -> dict:
        data = {
            "id": self.id,
            "nombre": self.nombre,
            "ip_camara": self.ip_camara,
            "puerto": self.puerto,
            "usuario_rtsp": self.usuario_rtsp,
            "tipo_stream": self.tipo_stream,
            "ubicacion_zona": self.ubicacion_zona,
            "funcion": self.funcion,
            "activa": self.activa,
            "rtsp_url": self.get_rtsp_url(),
            "created_at": self.created_at.isoformat() if self.created_at else None
        }
        if include_credentials:
            data["usuario_rtsp"] = self.usuario_rtsp
            data["password_rtsp"] = self.password_rtsp
        return data


class BitacoraAcceso(Base):
    """
    Registro transaccional de eventos biométricos de acceso detectados en puerta.
    """
    __tablename__ = "bitacora_accesos"

    id = Column(Integer, primary_key=True, autoincrement=True)
    id_usuario = Column(Integer, ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True)
    id_camara = Column(Integer, ForeignKey("camaras.id", ondelete="CASCADE"), nullable=False)
    tipo_evento = Column(String(30), nullable=False)  # 'ENTRADA', 'SALIDA', 'ACCESO_DENEGADO'
    fecha_hora = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    nivel_confianza = Column(Float, nullable=True)
    track_id = Column(Integer, nullable=True)
    captura_path = Column(String(255), nullable=True)

    usuario = relationship("Usuario", back_populates="accesos")
    camara = relationship("Camara", back_populates="accesos")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "id_usuario": self.id_usuario,
            "matricula": self.usuario.matricula if self.usuario else None,
            "nombre_usuario": self.usuario.nombre_completo if self.usuario else "Desconocido",
            "rol_usuario": self.usuario.rol.nombre if (self.usuario and self.usuario.rol) else "Intruso",
            "correo_usuario": self.usuario.correo if self.usuario else None,
            "foto_referencia_url": self.usuario.foto_referencia_url if self.usuario else None,
            "captura_url": self.captura_path,
            "track_id": self.track_id,
            "id_camara": self.id_camara,
            "nombre_camara": self.camara.nombre if self.camara else None,
            "tipo_evento": self.tipo_evento,
            "fecha_hora": self.fecha_hora.isoformat() if self.fecha_hora else None,
            "nivel_confianza": round(self.nivel_confianza, 1) if self.nivel_confianza is not None else 0.0
        }


class Zona(Base):
    """
    Zonas del laboratorio delimitadas por marcadores ArUco (DICT_4X4_50):
    - Verde_Teoria (IDs 1-10)
    - Amarilla_Suelos (IDs 11-20)
    - Roja_Microbiologia (IDs 21-30)
    """
    __tablename__ = "zonas"

    id_zona = Column(Integer, primary_key=True, autoincrement=True)
    nombre_zona = Column(String(100), nullable=False)
    codigo_color = Column(String(50), nullable=False)
    id_aruco_ancla = Column(Integer, unique=True, nullable=False)
    nivel_riesgo = Column(String(20), nullable=False)
    aforo_maximo = Column(Integer, default=10, nullable=False)
    requiere_acreditacion = Column(Boolean, default=False, nullable=False)
    descripcion = Column(Text, nullable=True)
    activo = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    alertas = relationship("AlertaSeguridad", back_populates="zona", cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        return {
            "id": self.id_zona,
            "id_zona": self.id_zona,
            "nombre_zona": self.nombre_zona,
            "codigo_color": self.codigo_color,
            "id_aruco_ancla": self.id_aruco_ancla,
            "nivel_riesgo": self.nivel_riesgo,
            "aforo_maximo": self.aforo_maximo,
            "requiere_acreditacion": self.requiere_acreditacion,
            "descripcion": self.descripcion,
            "activo": self.activo
        }


class AlertaSeguridad(Base):
    """
    Incidentes de seguridad perimetral, intrusiones en Zona Roja y sabotaje ArUco.
    """
    __tablename__ = "alertas_seguridad"

    id_alerta = Column(Integer, primary_key=True, autoincrement=True)
    tipo_alerta = Column(String(50), nullable=False)
    nivel_severidad = Column(String(20), nullable=False)
    id_zona = Column(Integer, ForeignKey("zonas.id_zona", ondelete="SET NULL"), nullable=True)
    id_usuario = Column(Integer, ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True)
    id_camara = Column(String(50), default="CAM_02_AREAS", nullable=False)
    timestamp_alerta = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    descripcion = Column(Text, nullable=False)
    evidencia_foto_path = Column(String(255), nullable=True)
    resuelta = Column(Boolean, default=False, nullable=False)
    atendida_por = Column(Integer, ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True)
    fecha_resolucion = Column(DateTime(timezone=True), nullable=True)
    notas_resolucion = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    zona = relationship("Zona", back_populates="alertas")
    usuario = relationship("Usuario", foreign_keys=[id_usuario])

    def to_dict(self) -> dict:
        return {
            "id": self.id_alerta,
            "id_alerta": self.id_alerta,
            "tipo_incidente": self.tipo_alerta,
            "tipo_alerta": self.tipo_alerta,
            "nivel_severidad": self.nivel_severidad,
            "id_zona": self.id_zona,
            "nombre_zona": self.zona.nombre_zona if self.zona else "Zona Desconocida",
            "codigo_color": self.zona.codigo_color if self.zona else None,
            "id_usuario": self.id_usuario if self.id_usuario else "Desconocido",
            "nombre_usuario": self.usuario.nombre_completo if self.usuario else "Desconocido",
            "id_camara": self.id_camara,
            "timestamp": self.timestamp_alerta.strftime("%Y-%m-%d %H:%M:%S") if self.timestamp_alerta else None,
            "timestamp_iso": self.timestamp_alerta.isoformat() if self.timestamp_alerta else None,
            "descripcion": self.descripcion,
            "evidencia_foto_path": self.evidencia_foto_path,
            "resuelta": self.resuelta
        }


class Insumo(Base):
    """
    Catálogo de reactivos, instrumentos de precisión y vidriería del laboratorio.
    Tipos: 'REACTIVO', 'INSTRUMENTO_DIGITAL', 'VIDRIERIA'.
    Para instrumentos críticos (IDs >= 40), id_aruco_asociado vincula la marca fiduciaria.
    """
    __tablename__ = "insumos"

    id = Column(Integer, primary_key=True, autoincrement=True)
    codigo_sku = Column(String(50), unique=True, nullable=False)
    nombre = Column(String(150), nullable=False)
    tipo = Column(String(50), nullable=False)  # 'REACTIVO', 'INSTRUMENTO_DIGITAL', 'VIDRIERIA'
    stock_actual = Column(Float, default=0.0, nullable=False)
    unidad_medida = Column(String(20), default="unidad", nullable=False)  # 'ml', 'g', 'unidad', 'frasco'
    id_zona_origen = Column(Integer, ForeignKey("zonas.id_zona", ondelete="SET NULL"), nullable=True)
    id_aruco_asociado = Column(Integer, unique=True, nullable=True)  # Marcador ArUco (ej: 40 para Medidor pH)
    
    # Trazabilidad de Lotes y Caducidades Críticas (Regla 4.2 PROJECT_CONTEXT.md)
    numero_lote = Column(String(50), nullable=True)
    fecha_ingreso = Column(Date, server_default=func.current_date(), nullable=True)
    fecha_caducidad = Column(Date, nullable=True)
    fecha_apertura = Column(Date, nullable=True)
    temperatura_almacen = Column(String(50), default="Ambiente", nullable=True)  # 'Ambiente', 'Refrigeración 2-8°C', 'Congelación'
    hoja_seguridad_url = Column(String(255), nullable=True)  # Enlace MSDS / FDS
    
    activo = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    zona = relationship("Zona")
    movimientos = relationship("MovimientoInsumo", back_populates="insumo", cascade="all, delete-orphan")

    @property
    def dias_restantes(self) -> int | None:
        """
        Días restantes para la fecha de caducidad.
        Retorna un número negativo si ya caducó, o None si no aplica fecha de caducidad.
        """
        if not self.fecha_caducidad:
            return None
        fc = self.fecha_caducidad
        if isinstance(fc, datetime):
            fc = fc.date()
        return (fc - date.today()).days

    @property
    def estado_caducidad(self) -> str:
        """
        Regla de Negocio (Semaforización de Reactivos):
        - CADUCADO: dias < 0 (Bloqueo preventivo de despacho)
        - POR_VENCER: 0 <= dias <= 60 (Alerta preventiva)
        - VIGENTE: dias > 60 o sin caducidad (Instrumentos / vidriería)
        """
        dias = self.dias_restantes
        if dias is None:
            return "VIGENTE"
        if dias < 0:
            return "CADUCADO"
        elif dias <= 60:
            return "POR_VENCER"
        else:
            return "VIGENTE"

    def to_dict(self) -> dict:
        fc_str = self.fecha_caducidad.isoformat() if self.fecha_caducidad else None
        fi_str = self.fecha_ingreso.isoformat() if self.fecha_ingreso else None
        fa_str = self.fecha_apertura.isoformat() if self.fecha_apertura else None

        return {
            "id": self.id,
            "codigo_sku": self.codigo_sku,
            "nombre": self.nombre,
            "tipo": self.tipo,
            "stock_actual": round(float(self.stock_actual), 2) if self.stock_actual is not None else 0.0,
            "unidad_medida": self.unidad_medida,
            "id_zona_origen": self.id_zona_origen,
            "nombre_zona": self.zona.nombre_zona if self.zona else "Sin zona asignada",
            "codigo_color_zona": self.zona.codigo_color if self.zona else None,
            "id_aruco_asociado": self.id_aruco_asociado,
            "numero_lote": self.numero_lote or "S/L",
            "fecha_ingreso": fi_str,
            "fecha_caducidad": fc_str,
            "fecha_apertura": fa_str,
            "temperatura_almacen": self.temperatura_almacen or "Ambiente",
            "hoja_seguridad_url": self.hoja_seguridad_url,
            "dias_restantes": self.dias_restantes,
            "estado_caducidad": self.estado_caducidad,
            "activo": self.activo,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }


class MovimientoInsumo(Base):
    """
    Histórico y trazabilidad de movimientos de inventario:
    Tipos: 'ENTRADA', 'SALIDA', 'USO_PRACTICA', 'MERMA'.
    """
    __tablename__ = "movimientos_insumo"

    id = Column(Integer, primary_key=True, autoincrement=True)
    id_insumo = Column(Integer, ForeignKey("insumos.id", ondelete="CASCADE"), nullable=False)
    id_usuario = Column(Integer, ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True)
    tipo_movimiento = Column(String(30), nullable=False)  # 'ENTRADA', 'SALIDA', 'USO_PRACTICA', 'MERMA'
    cantidad = Column(Float, nullable=False)
    fecha_hora = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    motivo = Column(Text, nullable=True)

    insumo = relationship("Insumo", back_populates="movimientos")
    usuario = relationship("Usuario")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "id_insumo": self.id_insumo,
            "nombre_insumo": self.insumo.nombre if self.insumo else "Insumo Desconocido",
            "codigo_sku": self.insumo.codigo_sku if self.insumo else None,
            "tipo_insumo": self.insumo.tipo if self.insumo else None,
            "unidad_medida": self.insumo.unidad_medida if self.insumo else "unidad",
            "id_usuario": self.id_usuario,
            "nombre_usuario": self.usuario.nombre_completo if self.usuario else "Sistema / Anónimo",
            "tipo_movimiento": self.tipo_movimiento,
            "cantidad": round(float(self.cantidad), 2) if self.cantidad is not None else 0.0,
            "fecha_hora": self.fecha_hora.isoformat() if self.fecha_hora else None,
            "fecha_formateada": self.fecha_hora.strftime("%Y-%m-%d %H:%M:%S") if self.fecha_hora else None,
            "motivo": self.motivo or ""
        }


class ConfigAruco(Base):
    """
    Configuración dinámica por marcador ArUco (DICT_4X4_50, IDs 0..49):
    permite personalizar zona asignada, color del polígono, medida física (cm)
    y tamaño/expansión de zona en visión por computadora.
    """
    __tablename__ = "config_aruco"

    id = Column(Integer, primary_key=True, autoincrement=True)
    marker_id = Column(Integer, unique=True, nullable=False)
    etiqueta = Column(String(120), nullable=False)
    zona_codigo = Column(String(50), nullable=False, default="Verde_Teoria")
    color_hex = Column(String(16), nullable=False, default="#10b981")
    es_critica = Column(Boolean, default=False, nullable=False)
    medida_cm = Column(Float, default=10.0, nullable=False)
    escala_zona = Column(Float, default=4.8, nullable=False)
    factor_ancho = Column(Float, default=1.15, nullable=False)
    factor_alto = Column(Float, default=1.10, nullable=False)
    activo = Column(Boolean, default=True, nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "marker_id": self.marker_id,
            "etiqueta": self.etiqueta,
            "zona_codigo": self.zona_codigo,
            "color_hex": self.color_hex,
            "es_critica": bool(self.es_critica),
            "medida_cm": round(float(self.medida_cm or 10.0), 2),
            "escala_zona": round(float(self.escala_zona or 4.8), 2),
            "factor_ancho": round(float(self.factor_ancho or 1.15), 2),
            "factor_alto": round(float(self.factor_alto or 1.10), 2),
            "activo": bool(self.activo),
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }



