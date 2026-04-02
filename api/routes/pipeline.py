"""Endpoints individuales del pipeline — consumidos por n8n en cada etapa."""

import logging
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from core.database import get_db
from core.models import Lead, EstadoLead
from services.enrichment import EnrichmentService
from services.ai_classifier import AIClassifier
from services.email_service import EmailService
from services.crm_service import CRMService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/pipeline", tags=["pipeline"])

enrichment_service = EnrichmentService()
ai_classifier = AIClassifier()
email_service = EmailService()
crm_service = CRMService()


@router.post("/enrich/{lead_id}")
def enriquecer_lead(lead_id: UUID, db: Session = Depends(get_db)) -> dict:
    """Etapa 1: Enriquece el lead con datos inferidos desde email y cargo."""
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead no encontrado")

    lead.estado = EstadoLead.PROCESANDO

    datos = {
        "email": lead.email,
        "nombre": lead.nombre,
        "empresa": lead.empresa,
        "telefono": lead.telefono,
        "cargo": lead.cargo,
        "sitio_web": lead.sitio_web,
    }
    datos_enriquecidos = enrichment_service.enriquecer(datos)
    lead.datos_enriquecidos = datos_enriquecidos
    lead.estado = EstadoLead.ENRIQUECIDO

    if not lead.empresa and datos_enriquecidos.get("empresa_inferida"):
        lead.empresa = datos_enriquecidos["empresa_inferida"]

    db.commit()
    logger.info("Lead enriquecido: %s", lead_id)

    return {
        "lead_id": str(lead_id),
        "estado": lead.estado.value,
        "email": lead.email,
        "empresa": lead.empresa,
        "datos_enriquecidos": datos_enriquecidos,
    }


@router.post("/classify/{lead_id}")
def clasificar_lead(lead_id: UUID, db: Session = Depends(get_db)) -> dict:
    """Etapa 2: Clasifica el lead con IA (Claude). Retorna clasificación y score para el Switch de n8n."""
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead no encontrado")

    datos = {
        "email": lead.email,
        "nombre": lead.nombre,
        "empresa": lead.empresa,
        "cargo": lead.cargo,
        "telefono": lead.telefono,
        "fuente": lead.fuente.value if lead.fuente else None,
        **lead.datos_enriquecidos,
    }

    resultado = ai_classifier.clasificar(datos)

    lead.clasificacion = resultado.clasificacion
    lead.score = resultado.score
    lead.intencion = resultado.intencion
    lead.notas_ia = resultado.notas_ia
    lead.acciones_sugeridas = resultado.acciones_sugeridas
    lead.estado = EstadoLead.CLASIFICADO
    lead.procesado_at = datetime.utcnow()

    db.commit()
    logger.info("Lead clasificado: %s → %s (score=%.1f)", lead_id, resultado.clasificacion.value, resultado.score)

    return {
        "lead_id": str(lead_id),
        "clasificacion": resultado.clasificacion.value,
        "score": resultado.score,
        "intencion": resultado.intencion,
        "notas_ia": resultado.notas_ia,
        "acciones_sugeridas": resultado.acciones_sugeridas,
        "estado": lead.estado.value,
        "email": lead.email,
        "nombre": lead.nombre,
        "empresa": lead.empresa,
        "cargo": lead.cargo,
    }


@router.post("/actions/{lead_id}")
def ejecutar_acciones(lead_id: UUID, db: Session = Depends(get_db)) -> dict:
    """Etapa 3: Registra en CRM y envía email si procede. n8n gestiona las alertas Slack directamente."""
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead no encontrado")

    clasificacion = lead.clasificacion.value if lead.clasificacion else "cold"
    datos = {
        "email": lead.email,
        "nombre": lead.nombre,
        "empresa": lead.empresa,
        "cargo": lead.cargo,
        "fuente": lead.fuente.value if lead.fuente else None,
        "score": lead.score,
    }

    acciones_ejecutadas = []

    crm_id = crm_service.crear_contacto({**datos, "score": lead.score})
    if crm_id:
        acciones_ejecutadas.append("crm_contacto_creado")
        crm_service.actualizar_score(crm_id, lead.score, clasificacion)
        acciones_ejecutadas.append("crm_score_actualizado")

    if clasificacion == "hot":
        if email_service.notificar_lead_hot(datos, lead.score):
            acciones_ejecutadas.append("email_alerta_hot")

    lead.acciones_ejecutadas = acciones_ejecutadas
    lead.estado = EstadoLead.ACCIONADO

    db.commit()
    logger.info("Acciones ejecutadas para lead %s: %s", lead_id, acciones_ejecutadas)

    return {
        "lead_id": str(lead_id),
        "clasificacion": clasificacion,
        "score": lead.score,
        "acciones_ejecutadas": acciones_ejecutadas,
        "estado": lead.estado.value,
        "email": lead.email,
        "empresa": lead.empresa,
    }


@router.get("/status/{lead_id}")
def estado_pipeline(lead_id: UUID, db: Session = Depends(get_db)) -> dict:
    """Consulta el estado actual del pipeline para un lead."""
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead no encontrado")

    return {
        "lead_id": str(lead_id),
        "estado": lead.estado.value,
        "clasificacion": lead.clasificacion.value if lead.clasificacion else None,
        "score": lead.score,
        "acciones_ejecutadas": lead.acciones_ejecutadas or [],
        "procesado_at": lead.procesado_at.isoformat() if lead.procesado_at else None,
    }
