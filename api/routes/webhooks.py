"""Endpoints para recepción de leads via webhook."""

import logging

from fastapi import APIRouter, Depends, HTTPException, Header, status
from sqlalchemy.orm import Session

from core.database import get_db
from core.models import Lead, FuenteLead
from core.schemas import WebhookLeadPayload, LeadResponse
from utils.config import settings
from utils.validators import normalizar_lead_data
from utils.n8n_trigger import trigger_pipeline

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/webhooks", tags=["webhooks"])


def _verificar_api_key(x_api_key: str = Header(...)) -> str:
    if x_api_key != settings.API_SECRET_KEY:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key inválida",
        )
    return x_api_key


@router.post("/lead", response_model=LeadResponse, status_code=status.HTTP_201_CREATED)
def recibir_webhook_lead(
    payload: WebhookLeadPayload,
    db: Session = Depends(get_db),
    _: str = Depends(_verificar_api_key),
) -> Lead:
    """Recibe un lead via webhook de sistemas externos."""
    email = payload.email.lower().strip()

    existente = db.query(Lead).filter(Lead.email == email).first()
    if existente:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Lead ya registrado. ID: {existente.id}",
        )

    datos = normalizar_lead_data({
        "email": email,
        "nombre": payload.nombre,
        "empresa": payload.empresa,
        "telefono": payload.telefono,
        "cargo": payload.cargo,
        "fuente": FuenteLead.WEBHOOK,
        "metadata_fuente": {"origen": payload.origen, **payload.datos_extra},
    })

    lead = Lead(**datos)
    db.add(lead)
    db.commit()
    db.refresh(lead)

    trigger_pipeline(str(lead.id))
    logger.info("Lead recibido via webhook: %s | origen=%s", lead.id, payload.origen)
    return lead
