"""Validadores y utilidades de normalización de datos de leads."""

import re
import logging
from typing import Optional

logger = logging.getLogger(__name__)

EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$")
TELEFONO_REGEX = re.compile(r"^[\+\d\s\-\(\)]{7,20}$")


def es_email_valido(email: str) -> bool:
    return bool(EMAIL_REGEX.match(email.strip()))


def normalizar_telefono(telefono: Optional[str]) -> Optional[str]:
    if not telefono:
        return None
    limpio = re.sub(r"[\s\-\(\)]", "", telefono.strip())
    if TELEFONO_REGEX.match(telefono.strip()):
        return limpio
    logger.warning("Teléfono con formato no reconocido: %s", telefono)
    return telefono.strip()


def normalizar_nombre(nombre: Optional[str]) -> Optional[str]:
    if not nombre:
        return None
    return " ".join(part.capitalize() for part in nombre.strip().split())


def normalizar_empresa(empresa: Optional[str]) -> Optional[str]:
    if not empresa:
        return None
    return empresa.strip()


def normalizar_lead_data(data: dict) -> dict:
    """Normaliza un diccionario de datos de lead."""
    result = dict(data)
    if "email" in result:
        result["email"] = result["email"].lower().strip()
    if "nombre" in result:
        result["nombre"] = normalizar_nombre(result["nombre"])
    if "empresa" in result:
        result["empresa"] = normalizar_empresa(result["empresa"])
    if "telefono" in result:
        result["telefono"] = normalizar_telefono(result["telefono"])
    return result
