"""Endpoints REST para gestión de leads."""

import csv
import io
import logging
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, status
from sqlalchemy.orm import Session

from core.database import get_db
from core.models import Lead, FuenteLead, EstadoLead, ClasificacionLead
from core.schemas import LeadCreate, LeadUpdate, LeadResponse, LeadListResponse
from utils.validators import normalizar_lead_data, es_email_valido
from utils.n8n_trigger import trigger_pipeline

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/leads", tags=["leads"])


@router.post("/", response_model=LeadResponse, status_code=status.HTTP_201_CREATED)
def crear_lead(payload: LeadCreate, db: Session = Depends(get_db)) -> Lead:
    """Crea un nuevo lead e inicia el pipeline de procesamiento."""
    existente = db.query(Lead).filter(Lead.email == payload.email).first()
    if existente:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Lead con email {payload.email} ya existe. ID: {existente.id}",
        )

    datos = normalizar_lead_data(payload.model_dump())
    lead = Lead(**datos)
    db.add(lead)
    db.commit()
    db.refresh(lead)

    trigger_pipeline(str(lead.id))
    logger.info("Lead creado y pipeline iniciado: %s", lead.id)
    return lead


@router.get("/", response_model=LeadListResponse)
def listar_leads(
    estado: Optional[EstadoLead] = Query(None),
    clasificacion: Optional[ClasificacionLead] = Query(None),
    fuente: Optional[FuenteLead] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
) -> dict:
    """Lista leads con filtros opcionales y paginación."""
    query = db.query(Lead)

    if estado:
        query = query.filter(Lead.estado == estado)
    if clasificacion:
        query = query.filter(Lead.clasificacion == clasificacion)
    if fuente:
        query = query.filter(Lead.fuente == fuente)

    total = query.count()
    leads = query.order_by(Lead.created_at.desc()).offset(skip).limit(limit).all()

    return {"total": total, "leads": leads}


@router.get("/{lead_id}", response_model=LeadResponse)
def obtener_lead(lead_id: UUID, db: Session = Depends(get_db)) -> Lead:
    """Obtiene el detalle de un lead por su ID."""
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead no encontrado")
    return lead


@router.patch("/{lead_id}", response_model=LeadResponse)
def actualizar_lead(lead_id: UUID, payload: LeadUpdate, db: Session = Depends(get_db)) -> Lead:
    """Actualiza datos de un lead existente."""
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead no encontrado")

    for campo, valor in payload.model_dump(exclude_none=True).items():
        setattr(lead, campo, valor)

    db.commit()
    db.refresh(lead)
    return lead


@router.delete("/{lead_id}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar_lead(lead_id: UUID, db: Session = Depends(get_db)) -> None:
    """Elimina un lead del sistema."""
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead no encontrado")
    db.delete(lead)
    db.commit()
    logger.info("Lead eliminado: %s", lead_id)


@router.post("/upload-csv", status_code=status.HTTP_202_ACCEPTED)
async def importar_csv(file: UploadFile = File(...), db: Session = Depends(get_db)) -> dict:
    """Importa leads desde un archivo CSV e inicia el pipeline para cada uno."""
    if not file.filename or not file.filename.endswith(".csv"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Solo se aceptan archivos .csv")

    contenido = await file.read()
    texto = contenido.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(texto))

    creados, duplicados, errores = 0, 0, 0

    for fila in reader:
        email = fila.get("email", "").strip().lower()
        if not email or not es_email_valido(email):
            errores += 1
            continue

        existente = db.query(Lead).filter(Lead.email == email).first()
        if existente:
            duplicados += 1
            continue

        datos = normalizar_lead_data({
            "email": email,
            "nombre": fila.get("nombre") or fila.get("name"),
            "empresa": fila.get("empresa") or fila.get("company"),
            "telefono": fila.get("telefono") or fila.get("phone"),
            "cargo": fila.get("cargo") or fila.get("job_title"),
            "fuente": FuenteLead.CSV,
        })

        lead = Lead(**datos)
        db.add(lead)
        db.flush()
        trigger_pipeline(str(lead.id))
        creados += 1

    db.commit()
    logger.info("CSV importado: creados=%d duplicados=%d errores=%d", creados, duplicados, errores)

    return {"creados": creados, "duplicados": duplicados, "errores": errores}
