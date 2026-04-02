"""Schemas Pydantic para validación y serialización de leads."""

from datetime import datetime
from typing import Optional, List, Dict, Any
from uuid import UUID
from pydantic import BaseModel, EmailStr, Field, field_validator

from core.models import FuenteLead, EstadoLead, ClasificacionLead


class LeadBase(BaseModel):
    email: EmailStr
    nombre: Optional[str] = None
    empresa: Optional[str] = None
    telefono: Optional[str] = None
    cargo: Optional[str] = None
    sitio_web: Optional[str] = None
    metadata_fuente: Optional[Dict[str, Any]] = Field(default_factory=dict)


class LeadCreate(LeadBase):
    fuente: FuenteLead = FuenteLead.API

    @field_validator("email")
    @classmethod
    def normalizar_email(cls, v: str) -> str:
        return v.lower().strip()


class LeadUpdate(BaseModel):
    nombre: Optional[str] = None
    empresa: Optional[str] = None
    telefono: Optional[str] = None
    cargo: Optional[str] = None
    estado: Optional[EstadoLead] = None


class ClasificacionIA(BaseModel):
    clasificacion: ClasificacionLead
    score: float = Field(ge=0.0, le=100.0)
    intencion: str
    notas_ia: str
    acciones_sugeridas: List[str] = Field(default_factory=list)


class LeadResponse(LeadBase):
    id: UUID
    fuente: FuenteLead
    estado: EstadoLead
    clasificacion: Optional[ClasificacionLead] = None
    score: float
    intencion: Optional[str] = None
    notas_ia: Optional[str] = None
    acciones_sugeridas: List[str] = Field(default_factory=list)
    acciones_ejecutadas: List[str] = Field(default_factory=list)
    datos_enriquecidos: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: Optional[datetime] = None
    procesado_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class LeadListResponse(BaseModel):
    total: int
    leads: List[LeadResponse]


class WebhookLeadPayload(BaseModel):
    email: EmailStr
    nombre: Optional[str] = None
    empresa: Optional[str] = None
    telefono: Optional[str] = None
    cargo: Optional[str] = None
    origen: Optional[str] = None
    datos_extra: Optional[Dict[str, Any]] = Field(default_factory=dict)
