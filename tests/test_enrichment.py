"""Tests para el servicio de enriquecimiento de leads."""

import pytest
from services.enrichment import EnrichmentService


@pytest.fixture
def service():
    return EnrichmentService()


class TestEnrichmentService:
    def test_detecta_email_corporativo(self, service):
        datos = service.enriquecer({"email": "juan@empresa.com"})
        assert datos["email_corporativo"] is True
        assert datos["dominio_email"] == "empresa.com"

    def test_detecta_email_generico(self, service):
        datos = service.enriquecer({"email": "user@gmail.com"})
        assert datos["email_corporativo"] is False

    def test_infiere_empresa_desde_dominio(self, service):
        datos = service.enriquecer({"email": "ana@techcorp.com"})
        assert "empresa_inferida" in datos

    def test_detecta_cargo_decisor(self, service):
        datos = service.enriquecer({"email": "a@b.com", "cargo": "CEO"})
        assert datos["es_decisor"] is True
        assert datos["perfil_cargo"] == "decisor"

    def test_detecta_cargo_tecnico(self, service):
        datos = service.enriquecer({"email": "a@b.com", "cargo": "Senior Engineer"})
        assert datos["perfil_cargo"] == "tecnico"
        assert datos["es_decisor"] is False

    def test_completitud_plena(self, service):
        datos = service.enriquecer({
            "email": "a@corp.com",
            "nombre": "Ana",
            "empresa": "Corp",
            "telefono": "+34600",
            "cargo": "CEO",
            "sitio_web": "https://corp.com",
        })
        assert datos["completitud"] == 1.0

    def test_completitud_parcial(self, service):
        datos = service.enriquecer({"email": "a@corp.com"})
        assert 0.0 < datos["completitud"] < 1.0
