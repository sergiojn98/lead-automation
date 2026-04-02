"""Servicio de alertas via Slack y webhooks genéricos."""

import logging
from typing import Any

import requests

from utils.config import settings

logger = logging.getLogger(__name__)


class AlertService:
    def __init__(self) -> None:
        self.slack_webhook_url = settings.SLACK_WEBHOOK_URL
        self.timeout = 10

    def enviar_slack(self, mensaje: str, datos_extra: dict[str, Any] | None = None) -> bool:
        """Envía un mensaje a Slack via incoming webhook."""
        if not self.slack_webhook_url:
            logger.warning("Slack no configurado. Alerta no enviada.")
            return False

        payload: dict[str, Any] = {"text": mensaje}

        if datos_extra:
            fields = [
                {"title": k, "value": str(v), "short": True}
                for k, v in datos_extra.items()
            ]
            payload["attachments"] = [{"fields": fields, "color": self._color_por_tipo(datos_extra)}]

        try:
            response = requests.post(
                self.slack_webhook_url,
                json=payload,
                timeout=self.timeout,
            )
            response.raise_for_status()
            logger.info("Alerta Slack enviada: %s", mensaje[:80])
            return True
        except requests.RequestException as exc:
            logger.error("Error al enviar alerta a Slack: %s", exc)
            return False

    def alertar_lead_hot(self, datos_lead: dict[str, Any], score: float) -> bool:
        mensaje = f":fire: *Lead HOT* detectado | Score: {score:.0f}/100"
        datos_extra = {
            "Email": datos_lead.get("email", "N/A"),
            "Empresa": datos_lead.get("empresa", "N/A"),
            "Cargo": datos_lead.get("cargo", "N/A"),
            "Fuente": datos_lead.get("fuente", "N/A"),
        }
        return self.enviar_slack(mensaje, datos_extra)

    def alertar_error_pipeline(self, lead_id: str, error: str) -> bool:
        mensaje = f":x: Error en pipeline de lead `{lead_id}`: {error}"
        return self.enviar_slack(mensaje)

    def _color_por_tipo(self, datos: dict) -> str:
        clasificacion = datos.get("clasificacion", "")
        colores = {"hot": "#ff4444", "warm": "#ffaa00", "cold": "#4444ff"}
        return colores.get(str(clasificacion).lower(), "#cccccc")
