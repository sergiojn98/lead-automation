"""Servicio de clasificación de leads usando la API de OpenAI."""

import json
import logging
from typing import Any

from openai import OpenAI, APIError

from core.schemas import ClasificacionIA
from core.models import ClasificacionLead
from utils.config import settings

logger = logging.getLogger(__name__)

PROMPT_CLASIFICACION = """Eres un experto en análisis y cualificación de leads B2B.
Analiza el siguiente lead y devuelve una clasificación estructurada.

Datos del lead:
{datos_lead}

Criterios de clasificación:
- HOT (score 70-100): Alta intención de compra, empresa relevante, cargo decisor, datos completos
- WARM (score 40-69): Interés moderado, potencial de conversión, requiere nurturing
- COLD (score 0-39): Baja intención, datos incompletos, o fuera del perfil ideal

Responde ÚNICAMENTE con un JSON válido con esta estructura exacta:
{{
  "clasificacion": "hot" | "warm" | "cold" | "descartado",
  "score": <número entre 0 y 100>,
  "intencion": "<descripción breve de la intención detectada>",
  "notas_ia": "<análisis detallado del lead en 2-3 frases>",
  "acciones_sugeridas": ["<acción 1>", "<acción 2>", ...]
}}"""


class AIClassifier:
    def __init__(self) -> None:
        self.client = OpenAI(api_key=settings.OPENAI_API_KEY)
        self.model = "gpt-4o-mini"

    def clasificar(self, datos_lead: dict[str, Any]) -> ClasificacionIA:
        """Clasifica un lead usando ChatGPT y retorna un resultado estructurado."""
        datos_formateados = json.dumps(datos_lead, ensure_ascii=False, indent=2)
        prompt = PROMPT_CLASIFICACION.format(datos_lead=datos_formateados)

        logger.info("Clasificando lead con IA: %s", datos_lead.get("email"))

        try:
            respuesta = self.client.chat.completions.create(
                model=self.model,
                max_tokens=1024,
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"},
            )

            contenido = respuesta.choices[0].message.content
            if not contenido:
                finish_reason = respuesta.choices[0].finish_reason
                raise ValueError(f"Respuesta vacía de OpenAI (finish_reason: {finish_reason})")
            resultado_dict = json.loads(contenido)

            clasificacion = ClasificacionIA(
                clasificacion=ClasificacionLead(resultado_dict["clasificacion"]),
                score=float(resultado_dict["score"]),
                intencion=resultado_dict["intencion"],
                notas_ia=resultado_dict["notas_ia"],
                acciones_sugeridas=resultado_dict.get("acciones_sugeridas", []),
            )

            logger.info(
                "Lead %s clasificado como %s (score: %.1f)",
                datos_lead.get("email"),
                clasificacion.clasificacion,
                clasificacion.score,
            )
            return clasificacion

        except json.JSONDecodeError as exc:
            logger.error("Error al parsear respuesta de IA: %s", exc)
            raise
        except APIError as exc:
            logger.error("Error en API de OpenAI: %s", exc)
            raise
