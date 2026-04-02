"""Servicio de enriquecimiento de datos de leads."""

import logging
import re
from typing import Any

import requests

from utils.config import settings

logger = logging.getLogger(__name__)

# Dominios corporativos comunes que no aportan info de empresa
DOMINIOS_GENERICOS = {
    "gmail.com", "yahoo.com", "hotmail.com", "outlook.com",
    "icloud.com", "protonmail.com", "live.com",
}


class EnrichmentService:
    def __init__(self) -> None:
        self.timeout = 10

    def enriquecer(self, datos_lead: dict[str, Any]) -> dict[str, Any]:
        """Enriquece un lead con datos adicionales inferidos y externos."""
        enriquecido: dict[str, Any] = {}

        enriquecido.update(self._inferir_desde_email(datos_lead.get("email", "")))
        enriquecido.update(self._inferir_desde_cargo(datos_lead.get("cargo", "")))
        enriquecido["completitud"] = self._calcular_completitud(datos_lead)

        logger.info(
            "Lead enriquecido: %s | completitud=%.0f%%",
            datos_lead.get("email"),
            enriquecido["completitud"] * 100,
        )
        return enriquecido

    def _inferir_desde_email(self, email: str) -> dict[str, Any]:
        resultado: dict[str, Any] = {}
        if not email or "@" not in email:
            return resultado

        dominio = email.split("@")[1].lower()
        resultado["dominio_email"] = dominio
        resultado["email_corporativo"] = dominio not in DOMINIOS_GENERICOS

        if resultado["email_corporativo"]:
            nombre_empresa = dominio.split(".")[0].replace("-", " ").title()
            resultado["empresa_inferida"] = nombre_empresa
            resultado["sitio_web_inferido"] = f"https://www.{dominio}"

        return resultado

    def _inferir_desde_cargo(self, cargo: str) -> dict[str, Any]:
        if not cargo:
            return {}

        cargo_lower = cargo.lower()
        cargos_decisores = {"ceo", "cto", "cfo", "director", "vp", "chief", "founder", "owner", "presidente"}
        cargos_tecnicos = {"engineer", "developer", "dev", "arquitecto", "tech lead", "ingeniero"}
        cargos_ventas = {"sales", "comercial", "ventas", "account", "business development"}

        perfil = "otro"
        es_decisor = any(c in cargo_lower for c in cargos_decisores)
        if es_decisor:
            perfil = "decisor"
        elif any(c in cargo_lower for c in cargos_tecnicos):
            perfil = "tecnico"
        elif any(c in cargo_lower for c in cargos_ventas):
            perfil = "ventas"

        return {"perfil_cargo": perfil, "es_decisor": es_decisor}

    def _calcular_completitud(self, datos: dict[str, Any]) -> float:
        campos = ["email", "nombre", "empresa", "telefono", "cargo", "sitio_web"]
        rellenos = sum(1 for c in campos if datos.get(c))
        return round(rellenos / len(campos), 2)
