"""Tests de integración para los endpoints de la API."""

from unittest.mock import patch, MagicMock

import pytest


class TestCrearLead:
    def test_crear_lead_exitoso(self, client, lead_datos_validos):
        with patch("api.routes.leads.iniciar_pipeline"):
            response = client.post("/leads/", json=lead_datos_validos)

        assert response.status_code == 201
        data = response.json()
        assert data["email"] == "test@empresa.com"
        assert data["estado"] == "nuevo"
        assert data["score"] == 0.0

    def test_crear_lead_email_duplicado(self, client, lead_datos_validos):
        with patch("api.routes.leads.iniciar_pipeline"):
            client.post("/leads/", json=lead_datos_validos)
            response = client.post("/leads/", json=lead_datos_validos)

        assert response.status_code == 409

    def test_crear_lead_email_invalido(self, client):
        with patch("api.routes.leads.iniciar_pipeline"):
            response = client.post("/leads/", json={"email": "no-es-un-email"})

        assert response.status_code == 422

    def test_normaliza_email_a_minusculas(self, client, lead_datos_validos):
        datos = {**lead_datos_validos, "email": "TEST@EMPRESA.COM"}
        with patch("api.routes.leads.iniciar_pipeline"):
            response = client.post("/leads/", json=datos)

        assert response.status_code == 201
        assert response.json()["email"] == "test@empresa.com"


class TestListarLeads:
    def test_listar_vacio(self, client):
        response = client.get("/leads/")
        assert response.status_code == 200
        assert response.json()["total"] == 0

    def test_listar_con_leads(self, client, lead_datos_validos):
        with patch("api.routes.leads.iniciar_pipeline"):
            client.post("/leads/", json=lead_datos_validos)

        response = client.get("/leads/")
        assert response.status_code == 200
        assert response.json()["total"] == 1

    def test_filtrar_por_fuente(self, client, lead_datos_validos):
        with patch("api.routes.leads.iniciar_pipeline"):
            client.post("/leads/", json=lead_datos_validos)

        response = client.get("/leads/?fuente=csv")
        assert response.json()["total"] == 0

        response = client.get("/leads/?fuente=api")
        assert response.json()["total"] == 1


class TestHealthCheck:
    def test_health(self, client):
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"
