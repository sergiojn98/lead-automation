# Lead Automation System

Sistema de gestión inteligente de leads con clasificación por IA, enriquecimiento automático y orquestación visual mediante **n8n**.

## Arquitectura

```
Entrada de leads
  ├── REST API     →  POST /leads/
  ├── CSV Upload   →  POST /leads/upload-csv
  └── Webhook ext. →  POST /webhooks/lead
          │
          ▼
    PostgreSQL (almacenamiento)
          │
          │  trigger HTTP
          ▼
    ┌──────────────────────────────────────────────┐
    │             n8n  (orquestador visual)         │
    │                                              │
    │  [Webhook] → [Set lead_id]                   │
    │      → [POST /pipeline/enrich/{id}]           │
    │      → [POST /pipeline/classify/{id}]         │
    │      → [Switch: hot / warm / cold]            │
    │           ├── hot  → [Acciones] → [Slack 🔥]  │
    │           ├── warm → [Acciones]               │
    │           └── cold → [Acciones]               │
    └──────────────────────────────────────────────┘
          │
          ▼
    Acciones automáticas
      ├── CRM HubSpot
      ├── Email SMTP
      └── Slack (vía n8n nativo)
```

## Stack tecnológico

| Capa | Tecnología |
|------|-----------|
| API | FastAPI + Uvicorn |
| Orquestación | **n8n** (workflows JSON) |
| Base de datos | PostgreSQL + SQLAlchemy |
| Migraciones | Alembic |
| IA | Anthropic Claude (claude-haiku) |
| Contenedores | Docker + Docker Compose |
| CI/CD | GitHub Actions |
| Tests | pytest |
| Linting | ruff |

## Workflows n8n

Los workflows están en [`n8n/workflows/`](n8n/workflows/) e importables directamente desde la UI de n8n.

### `lead_pipeline.json` — Pipeline principal

```
[Webhook] → [Extraer lead_id] → [Enriquecer] → [Clasificar con IA]
                                                       │
                                               [Switch clasificación]
                                                ├── hot  → [Acciones HOT] → [Slack 🔥]
                                                ├── warm → [Acciones WARM]
                                                ├── cold → [Acciones COLD]
                                                └── (fallback) → [Log sin clasificación]
```

Variables de entorno que usa n8n:
- `API_BASE_URL` — URL interna de la API (`http://api:8000`)
- `SLACK_WEBHOOK_URL` — Webhook de Slack para alertas HOT

### `csv_import.json` — Importación masiva

```
[Webhook] → [Separar Leads] → [Filtrar email válido]
         → [Crear Lead en API] → [Filtrar duplicados]
         → [Agregar Resultados] → [Resumen] → [Slack 📄]
```

Recibe: `POST /webhook/csv-import` con body `{ "leads": [{...}, ...] }`

## Endpoints del pipeline (consumidos por n8n)

| Endpoint | Descripción |
|----------|-------------|
| `POST /pipeline/enrich/{id}` | Enriquece el lead (infiere empresa, perfil, completitud) |
| `POST /pipeline/classify/{id}` | Clasifica con IA → devuelve `clasificacion`, `score`, `intencion` |
| `POST /pipeline/actions/{id}` | Ejecuta acciones (CRM + email si HOT) |
| `GET  /pipeline/status/{id}` | Consulta estado actual del pipeline |

## Inicio rápido

### Requisitos

- Docker y Docker Compose
- API Key de Anthropic

### 1. Configurar variables de entorno

```bash
cp .env.example .env
# Editar .env — obligatorio: ANTHROPIC_API_KEY
```

### 2. Levantar servicios

```bash
docker compose up -d
```

Servicios disponibles:
- **API + Swagger**: http://localhost:8000/docs
- **n8n editor visual**: http://localhost:5678

### 3. Configurar workflows en n8n

1. Abrir http://localhost:5678
2. Menú → **Workflows** → **Import from file**
3. Importar `n8n/workflows/lead_pipeline.json`
4. Importar `n8n/workflows/csv_import.json`
5. Activar cada workflow (toggle **Active**)
6. Copiar la **Webhook URL** del nodo "Webhook — Nuevo Lead"
7. Añadirla a `.env` como `N8N_PIPELINE_WEBHOOK_URL`
8. Reiniciar la API: `docker compose restart api`

### 4. Verificar

```bash
# Health check de la API
curl http://localhost:8000/health

# Crear un lead de prueba
curl -X POST http://localhost:8000/leads/ \
  -H "Content-Type: application/json" \
  -d '{"email": "cto@empresa.com", "nombre": "Ana García", "empresa": "TechCorp", "cargo": "CTO"}'
```

En n8n verás la ejecución del pipeline en tiempo real.

## Uso

### Crear lead via API

```bash
curl -X POST http://localhost:8000/leads/ \
  -H "Content-Type: application/json" \
  -d '{
    "email": "cto@empresa.com",
    "nombre": "Ana García",
    "empresa": "TechCorp",
    "cargo": "CTO",
    "fuente": "api"
  }'
```

### Subir CSV

```bash
curl -X POST http://localhost:8000/leads/upload-csv \
  -F "file=@leads.csv"
```

Formato CSV:
```csv
email,nombre,empresa,telefono,cargo
ana@corp.com,Ana García,Corp SL,+34600000000,CTO
```

### Webhook externo

```bash
curl -X POST http://localhost:8000/webhooks/lead \
  -H "Content-Type: application/json" \
  -H "x-api-key: tu-api-secret-key" \
  -d '{"email": "lead@empresa.com", "nombre": "Carlos Ruiz", "origen": "formulario-web"}'
```

### Importar CSV via n8n

```bash
curl -X POST http://localhost:5678/webhook/csv-import \
  -H "Content-Type: application/json" \
  -d '{
    "leads": [
      {"email": "cto@corp.com", "nombre": "Marta López", "empresa": "Corp", "cargo": "CTO"},
      {"email": "dev@startup.io", "nombre": "Luis Pérez", "empresa": "Startup", "cargo": "Engineer"}
    ]
  }'
```

## Desarrollo local

```bash
pip install -r requirements.txt

# API
uvicorn api.main:app --reload

# n8n (vía Docker)
docker compose up n8n postgres -d

# Tests
pytest

# Lint
ruff check .
```

## Variables de entorno

| Variable | Requerida | Descripción |
|----------|-----------|-------------|
| `ANTHROPIC_API_KEY` | **Sí** | API key de Anthropic |
| `DATABASE_URL` | Sí | URL de PostgreSQL |
| `N8N_PIPELINE_WEBHOOK_URL` | Sí* | URL del webhook n8n para el pipeline |
| `N8N_CSV_WEBHOOK_URL` | No | URL del webhook n8n para importación CSV |
| `N8N_ENCRYPTION_KEY` | Sí | Clave de cifrado de credenciales n8n |
| `SMTP_HOST` / `SMTP_USER` / `SMTP_PASSWORD` | No | Email SMTP |
| `HUBSPOT_API_KEY` | No | CRM HubSpot |
| `SLACK_WEBHOOK_URL` | No | Alertas Slack (usado por n8n) |
| `API_SECRET_KEY` | Sí | Clave para autenticación de webhooks externos |

> *Sin `N8N_PIPELINE_WEBHOOK_URL` los leads se crean pero no se procesan automáticamente. El pipeline puede ejecutarse manualmente llamando a los endpoints `/pipeline/*`.

## Migraciones de base de datos

```bash
alembic revision --autogenerate -m "descripcion"
alembic upgrade head
alembic downgrade -1
```

## Estructura del proyecto

```
lead-automation/
├── api/
│   ├── main.py              # FastAPI app
│   └── routes/
│       ├── leads.py         # CRUD leads + CSV upload
│       ├── webhooks.py      # Webhook externo
│       └── pipeline.py      # Endpoints del pipeline (consumidos por n8n)
├── core/
│   ├── models.py            # SQLAlchemy models
│   ├── schemas.py           # Pydantic schemas
│   └── database.py          # Conexión DB
├── services/
│   ├── ai_classifier.py     # Claude — clasificación IA
│   ├── enrichment.py        # Enriquecimiento de leads
│   ├── email_service.py     # SMTP
│   ├── crm_service.py       # HubSpot
│   └── alert_service.py     # Slack
├── n8n/
│   └── workflows/
│       ├── lead_pipeline.json   # ← Pipeline principal en n8n
│       └── csv_import.json      # ← Importación CSV en n8n
├── utils/
│   ├── config.py            # Variables de entorno
│   ├── logger.py            # Logging estructurado JSON
│   ├── validators.py        # Normalización de datos
│   └── n8n_trigger.py       # Trigger HTTP hacia n8n
├── scripts/
│   └── import_csv.py        # CLI para importar CSV directo
├── tests/
├── alembic/
├── docker/Dockerfile
├── docker-compose.yml
├── .env.example
└── requirements.txt
```
