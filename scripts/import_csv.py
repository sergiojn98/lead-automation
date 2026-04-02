"""Script CLI para importar leads desde un archivo CSV."""

import csv
import logging
import sys
from pathlib import Path

# Añadir raíz del proyecto al path
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.database import get_db_session
from core.models import Lead, FuenteLead
from utils.logger import configurar_logging
from utils.validators import normalizar_lead_data, es_email_valido
from workflows.lead_pipeline import iniciar_pipeline

configurar_logging()
logger = logging.getLogger(__name__)

CAMPOS_POSIBLES = {
    "email": ["email", "e-mail", "correo"],
    "nombre": ["nombre", "name", "full_name"],
    "empresa": ["empresa", "company", "organization"],
    "telefono": ["telefono", "phone", "tel"],
    "cargo": ["cargo", "job_title", "position", "title"],
}


def _mapear_fila(fila: dict) -> dict:
    """Mapea una fila CSV a campos normalizados."""
    resultado = {}
    fila_lower = {k.lower().strip(): v for k, v in fila.items()}
    for campo, aliases in CAMPOS_POSIBLES.items():
        for alias in aliases:
            if alias in fila_lower and fila_lower[alias]:
                resultado[campo] = fila_lower[alias].strip()
                break
    return resultado


def importar_csv(ruta_archivo: str, iniciar_workflows: bool = True) -> dict:
    """Importa leads desde CSV a la base de datos."""
    ruta = Path(ruta_archivo)
    if not ruta.exists():
        logger.error("Archivo no encontrado: %s", ruta_archivo)
        sys.exit(1)

    creados, duplicados, errores = 0, 0, 0

    logger.info("Iniciando importación desde: %s", ruta_archivo)

    with open(ruta, encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)

        with get_db_session() as db:
            for numero_fila, fila in enumerate(reader, start=2):
                datos = _mapear_fila(fila)
                email = datos.get("email", "").lower()

                if not email or not es_email_valido(email):
                    logger.warning("Fila %d: email inválido o ausente", numero_fila)
                    errores += 1
                    continue

                existente = db.query(Lead).filter(Lead.email == email).first()
                if existente:
                    duplicados += 1
                    continue

                datos_normalizados = normalizar_lead_data({**datos, "fuente": FuenteLead.CSV})
                lead = Lead(**datos_normalizados)
                db.add(lead)
                db.flush()

                if iniciar_workflows:
                    iniciar_pipeline(str(lead.id))

                creados += 1
                if creados % 100 == 0:
                    logger.info("Progreso: %d leads creados...", creados)

    resumen = {"creados": creados, "duplicados": duplicados, "errores": errores}
    logger.info("Importación completada: %s", resumen)
    return resumen


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python import_csv.py <ruta_archivo.csv> [--sin-pipeline]")
        sys.exit(1)

    ruta = sys.argv[1]
    sin_pipeline = "--sin-pipeline" in sys.argv
    importar_csv(ruta, iniciar_workflows=not sin_pipeline)
