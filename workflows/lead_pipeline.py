"""
NOTA: El pipeline de procesamiento de leads está orquestado por n8n.

Los workflows de n8n se encuentran en: n8n/workflows/
  - lead_pipeline.json  → pipeline principal (enriquecer → clasificar → acciones)
  - csv_import.json     → importación masiva desde CSV

Los endpoints que n8n consume están en: api/routes/pipeline.py
  POST /pipeline/enrich/{lead_id}   → Etapa 1: Enriquecimiento
  POST /pipeline/classify/{lead_id} → Etapa 2: Clasificación IA
  POST /pipeline/actions/{lead_id}  → Etapa 3: Acciones (CRM, email)

El trigger hacia n8n se realiza desde: utils/n8n_trigger.py
"""
