"""Modelos SQLAlchemy para la gestión de leads."""

import enum
from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, DateTime, Enum, JSON, Text
from sqlalchemy.dialects.postgresql import UUID
import uuid

from core.database import Base


class FuenteLead(str, enum.Enum):
    WEB = "web"
    API = "api"
    CSV = "csv"
    WEBHOOK = "webhook"


class EstadoLead(str, enum.Enum):
    NUEVO = "nuevo"
    PROCESANDO = "procesando"
    ENRIQUECIDO = "enriquecido"
    CLASIFICADO = "clasificado"
    ACCIONADO = "accionado"
    ERROR = "error"


class ClasificacionLead(str, enum.Enum):
    HOT = "hot"
    WARM = "warm"
    COLD = "cold"
    DESCARTADO = "descartado"


class Lead(Base):
    __tablename__ = "leads"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), nullable=False, index=True)
    nombre = Column(String(255))
    empresa = Column(String(255))
    telefono = Column(String(50))
    cargo = Column(String(255))
    sitio_web = Column(String(500))

    fuente = Column(Enum(FuenteLead), nullable=False, default=FuenteLead.API)
    estado = Column(Enum(EstadoLead), nullable=False, default=EstadoLead.NUEVO)
    clasificacion = Column(Enum(ClasificacionLead))

    score = Column(Float, default=0.0)
    intencion = Column(String(500))
    notas_ia = Column(Text)
    acciones_sugeridas = Column(JSON, default=list)
    acciones_ejecutadas = Column(JSON, default=list)

    datos_enriquecidos = Column(JSON, default=dict)
    metadata_fuente = Column(JSON, default=dict)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    procesado_at = Column(DateTime)

    def __repr__(self) -> str:
        return f"<Lead id={self.id} email={self.email} estado={self.estado}>"
