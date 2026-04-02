"""Tests unitarios para el servicio de clasificación IA."""

from unittest.mock import MagicMock, patch
import pytest

from core.models import ClasificacionLead
from core.schemas import ClasificacionIA
from services.ai_classifier import AIClassifier


@pytest.fixture
def classifier():
    with patch("services.ai_classifier.OpenAI"):
        return AIClassifier()


@pytest.fixture
def respuesta_ia_hot():
    return '{"clasificacion":"hot","score":85,"intencion":"Alta intención de compra","notas_ia":"Lead decisor con empresa relevante","acciones_sugeridas":["Contactar en 24h","Enviar demo"]}'


@pytest.fixture
def respuesta_ia_cold():
    return '{"clasificacion":"cold","score":20,"intencion":"Baja intención detectada","notas_ia":"Datos incompletos, sin empresa corporativa","acciones_sugeridas":["Añadir a nurturing"]}'


def _mock_respuesta(contenido: str):
    mock_msg = MagicMock()
    mock_msg.choices = [MagicMock(message=MagicMock(content=contenido))]
    return mock_msg


class TestAIClassifier:
    def test_clasifica_lead_hot(self, classifier, respuesta_ia_hot):
        classifier.client.chat.completions.create.return_value = _mock_respuesta(respuesta_ia_hot)

        resultado = classifier.clasificar({"email": "cto@empresa.com", "cargo": "CTO"})

        assert isinstance(resultado, ClasificacionIA)
        assert resultado.clasificacion == ClasificacionLead.HOT
        assert resultado.score == 85.0
        assert len(resultado.acciones_sugeridas) == 2

    def test_clasifica_lead_cold(self, classifier, respuesta_ia_cold):
        classifier.client.chat.completions.create.return_value = _mock_respuesta(respuesta_ia_cold)

        resultado = classifier.clasificar({"email": "user@gmail.com"})

        assert resultado.clasificacion == ClasificacionLead.COLD
        assert resultado.score == 20.0

    def test_score_dentro_de_rango(self, classifier, respuesta_ia_hot):
        classifier.client.chat.completions.create.return_value = _mock_respuesta(respuesta_ia_hot)
        resultado = classifier.clasificar({"email": "test@corp.com"})
        assert 0.0 <= resultado.score <= 100.0

    def test_error_json_invalido(self, classifier):
        classifier.client.chat.completions.create.return_value = _mock_respuesta("respuesta no json")

        with pytest.raises(Exception):
            classifier.clasificar({"email": "test@corp.com"})
