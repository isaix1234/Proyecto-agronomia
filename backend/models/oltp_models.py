"""
Modelos ORM de SQLAlchemy para la capa OLTP del Laboratorio de Agronomía (E9)
"""

from sqlalchemy import Column, Integer, String, Boolean, ForeignKey, DateTime, Float, func, Text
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

    usuario = relationship("Usuario", back_populates="accesos")
    camara = relationship("Camara", back_populates="accesos")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "id_usuario": self.id_usuario,
            "nombre_usuario": self.usuario.nombre_completo if self.usuario else "Desconocido",
            "rol_usuario": self.usuario.rol.nombre if (self.usuario and self.usuario.rol) else "Intruso",
            "id_camara": self.id_camara,
            "nombre_camara": self.camara.nombre if self.camara else None,
            "tipo_evento": self.tipo_evento,
            "fecha_hora": self.fecha_hora.isoformat() if self.fecha_hora else None,
            "nivel_confianza": round(self.nivel_confianza, 1) if self.nivel_confianza is not None else 0.0
        }
