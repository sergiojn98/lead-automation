"""Utilidad para disparar workflows de n8n via webhook."""

import logging
import requests

from utils.config import settings

logger = logging.getLogger(__name__)


def trigger_pipeline(lead_id: str) -> bool:
    """Envía el lead_id a n8n para iniciar el pipeline de procesamiento.

    Si N8N_PIPELINE_WEBHOOK_URL no está configurada, el sistema sigue
    funcionando pero el lead queda en estado NUEVO sin procesar.
    """
    if not settings.N8N_PIPELINE_WEBHOOK_URL:
        logger.warning(
            "N8N_PIPELINE_WEBHOOK_URL no configurada — lead %s no procesado automáticamente",
            lead_id,
        )
        return False

    try:
        response = requests.post(
            settings.N8N_PIPELINE_WEBHOOK_URL,
            json={"lead_id": lead_id},
            timeout=10,
        )
        response.raise_for_status()
        logger.info("Pipeline n8n disparado para lead: %s", lead_id)
        return True
    except requests.RequestException as exc:
        logger.error("Error al disparar pipeline n8n para lead %s: %s", lead_id, exc)
        return False


def trigger_csv_import(leads: list[dict]) -> bool:
    """Envía un lote de leads al workflow n8n de importación CSV."""
    if not settings.N8N_CSV_WEBHOOK_URL:
        logger.warning("N8N_CSV_WEBHOOK_URL no configurada")
        return False

    try:
        response = requests.post(
            settings.N8N_CSV_WEBHOOK_URL,
            json={"leads": leads},
            timeout=30,
        )
        response.raise_for_status()
        logger.info("Importación CSV enviada a n8n: %d leads", len(leads))
        return True
    except requests.RequestException as exc:
        logger.error("Error al enviar CSV a n8n: %s", exc)
        return False
