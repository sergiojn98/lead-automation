"""Servicio de integración con CRM (HubSpot)."""

import logging
from typing import Any, Optional

import requests

from utils.config import settings

logger = logging.getLogger(__name__)

HUBSPOT_API_BASE = "https://api.hubapi.com/crm/v3"


class CRMService:
    def __init__(self) -> None:
        self.api_key = settings.HUBSPOT_API_KEY
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        self.timeout = 15

    def _esta_configurado(self) -> bool:
        return bool(self.api_key)

    def crear_contacto(self, datos_lead: dict[str, Any]) -> Optional[str]:
        """Crea un contacto en HubSpot y retorna su ID."""
        if not self._esta_configurado():
            logger.warning("CRM no configurado. Contacto no creado para %s", datos_lead.get("email"))
            return None

        payload = {
            "properties": {
                "email": datos_lead.get("email"),
                "firstname": (datos_lead.get("nombre") or "").split()[0] if datos_lead.get("nombre") else "",
                "lastname": " ".join((datos_lead.get("nombre") or "").split()[1:]),
                "company": datos_lead.get("empresa", ""),
                "phone": datos_lead.get("telefono", ""),
                "jobtitle": datos_lead.get("cargo", ""),
                "website": datos_lead.get("sitio_web", ""),
                "hs_lead_status": "NEW",
            }
        }

        try:
            response = requests.post(
                f"{HUBSPOT_API_BASE}/objects/contacts",
                json=payload,
                headers=self.headers,
                timeout=self.timeout,
            )
            response.raise_for_status()
            contact_id = response.json()["id"]
            logger.info("Contacto creado en CRM: %s | id=%s", datos_lead.get("email"), contact_id)
            return contact_id

        except requests.HTTPError as exc:
            if exc.response is not None and exc.response.status_code == 409:
                logger.info("Contacto ya existe en CRM: %s", datos_lead.get("email"))
                return self._obtener_id_existente(datos_lead.get("email", ""))
            logger.error("Error HTTP al crear contacto en CRM: %s", exc)
            return None
        except requests.RequestException as exc:
            logger.error("Error de red al crear contacto en CRM: %s", exc)
            return None

    def _obtener_id_existente(self, email: str) -> Optional[str]:
        try:
            response = requests.get(
                f"{HUBSPOT_API_BASE}/objects/contacts/{email}",
                params={"idProperty": "email"},
                headers=self.headers,
                timeout=self.timeout,
            )
            response.raise_for_status()
            return response.json()["id"]
        except requests.RequestException:
            return None

    def actualizar_score(self, contact_id: str, score: float, clasificacion: str) -> bool:
        """Actualiza el score y clasificación de un contacto en CRM."""
        if not self._esta_configurado() or not contact_id:
            return False

        payload = {
            "properties": {
                "lead_score": str(int(score)),
                "lead_classification": clasificacion,
            }
        }

        try:
            response = requests.patch(
                f"{HUBSPOT_API_BASE}/objects/contacts/{contact_id}",
                json=payload,
                headers=self.headers,
                timeout=self.timeout,
            )
            response.raise_for_status()
            logger.info("Score actualizado en CRM: id=%s score=%.1f", contact_id, score)
            return True
        except requests.RequestException as exc:
            logger.error("Error al actualizar score en CRM: %s", exc)
            return False
