"""Tests para utilidades de validación."""

import pytest
from utils.validators import (
    es_email_valido,
    normalizar_telefono,
    normalizar_nombre,
    normalizar_lead_data,
)


class TestEmailValidator:
    def test_email_valido(self):
        assert es_email_valido("user@example.com") is True

    def test_email_invalido(self):
        assert es_email_valido("no-es-email") is False
        assert es_email_valido("@dominio.com") is False
        assert es_email_valido("user@") is False

    def test_email_vacio(self):
        assert es_email_valido("") is False


class TestNormalizarNombre:
    def test_capitaliza_nombre(self):
        assert normalizar_nombre("juan garcía") == "Juan García"

    def test_none_retorna_none(self):
        assert normalizar_nombre(None) is None

    def test_elimina_espacios_extra(self):
        assert normalizar_nombre("  ana  ") == "Ana"


class TestNormalizarLeadData:
    def test_normaliza_email(self):
        data = normalizar_lead_data({"email": "USER@EXAMPLE.COM"})
        assert data["email"] == "user@example.com"

    def test_normaliza_nombre(self):
        data = normalizar_lead_data({"email": "a@b.com", "nombre": "juan"})
        assert data["nombre"] == "Juan"

    def test_preserva_campos_no_definidos(self):
        data = normalizar_lead_data({"email": "a@b.com", "cargo": "CTO"})
        assert data["cargo"] == "CTO"
