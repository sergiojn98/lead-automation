# Explicación completa del sistema Lead Automation

## 1. Visión general

Lead Automation es un sistema backend que automatiza todo el ciclo de vida de un lead comercial: desde que entra al sistema hasta que se ejecutan acciones concretas sobre él (enviar email, registrarlo en un CRM, alertar al equipo de ventas).

El problema que resuelve es el siguiente: los equipos de ventas reciben leads de múltiples fuentes (formularios web, ficheros CSV, integraciones externas) y tienen que procesarlos manualmente — evaluar si son interesantes, registrarlos en el CRM, contactar con ellos. Este proceso es lento, inconsistente y no escala. Lead Automation lo hace de forma automática, inteligente y auditable.

### Flujo de extremo a extremo

```
[Entrada del lead]
   ├── API REST         →  POST /leads/
   ├── CSV Upload       →  POST /leads/upload-csv
   └── Webhook externo  →  POST /webhooks/lead
           │
           ▼
   [PostgreSQL] — el lead queda almacenado con estado "nuevo"
           │
           │  trigger HTTP (utils/n8n_trigger.py)
           ▼
   [n8n — orquestador visual]
           │
           ├── POST /pipeline/enrich/{id}    → Enriquecimiento
           ├── POST /pipeline/classify/{id}  → Clasificación con IA (Claude)
           └── POST /pipeline/actions/{id}   → Acciones automáticas
                       │
               [Switch por clasificación]
                ├── HOT  → CRM + Email + Slack 🔥
                ├── WARM → CRM
                └── COLD → (log)
```

---

## 2. Arquitectura por capas

El sistema está organizado en capas con responsabilidades bien separadas:

| Capa | Directorio | Responsabilidad |
|------|-----------|-----------------|
| API | `api/` | Recibir peticiones HTTP, validar datos, responder |
| Dominio / Servicios | `services/` | Lógica de negocio: IA, email, CRM, Slack |
| Persistencia | `core/` | Modelos de base de datos, esquemas Pydantic, conexión |
| Orquestación | `n8n/workflows/` | Encadenamiento visual de pasos del pipeline |
| Infraestructura | `docker-compose.yml`, `docker/` | Contenedores y servicios |
| Utilidades | `utils/` | Configuración, logging, validación, trigger n8n |
| Tests | `tests/` | Verificación automática de cada capa |
| CI/CD | `.github/workflows/` | Automatización de lint, tests y build en cada push |

---

## 3. Tecnologías y su rol

### 3.1 FastAPI + Uvicorn

**FastAPI** es el framework web que expone todos los endpoints HTTP del sistema. Es el punto de entrada para cualquier interacción con la API.

Se eligió FastAPI por tres razones principales:

1. **Rendimiento**: basado en Starlette y ASGI, es uno de los frameworks Python más rápidos disponibles.
2. **Validación automática**: integra Pydantic de forma nativa, lo que significa que valida los cuerpos de las peticiones sin código adicional.
3. **Documentación automática**: genera Swagger UI en `/docs` y ReDoc en `/redoc` a partir de los tipos Python, sin configuración extra.

**Uvicorn** es el servidor ASGI que ejecuta FastAPI en producción. Es asíncrono, ligero y compatible con el estándar ASGI de Python. Se lanza con:

```bash
uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
```

La aplicación FastAPI (`api/main.py`) se configura con:
- **Lifespan**: función que se ejecuta al arrancar para verificar la conexión a la base de datos.
- **CORS middleware**: permite peticiones desde cualquier origen (configurable para producción).
- **Tres routers**: `leads`, `webhooks` y `pipeline`, cada uno en su propio archivo.

Los endpoints del sistema son:

| Método | Ruta | Función |
|--------|------|---------|
| GET | `/health` | Health check |
| POST | `/leads/` | Crear lead individual |
| GET | `/leads/` | Listar leads con paginación |
| GET | `/leads/{id}` | Obtener un lead |
| PUT | `/leads/{id}` | Actualizar lead |
| DELETE | `/leads/{id}` | Eliminar lead |
| POST | `/leads/upload-csv` | Subir CSV de leads |
| POST | `/webhooks/lead` | Webhook externo autenticado |
| POST | `/pipeline/enrich/{id}` | Enriquecer lead |
| POST | `/pipeline/classify/{id}` | Clasificar lead con IA |
| POST | `/pipeline/actions/{id}` | Ejecutar acciones |
| GET | `/pipeline/status/{id}` | Consultar estado del pipeline |

---

### 3.2 PostgreSQL + SQLAlchemy + Alembic

**PostgreSQL** es la base de datos relacional donde se persisten todos los leads. Se eligió PostgreSQL por su robustez, soporte de UUIDs nativo, tipos avanzados (JSONB, arrays) y su excelente ecosistema de herramientas.

**SQLAlchemy** es el ORM (Object-Relational Mapper) de Python que permite interactuar con la base de datos usando clases Python en lugar de SQL crudo. El modelo principal (`core/models.py`) define la tabla `leads` con los siguientes campos:

- `id`: UUID generado automáticamente (no secuencial, evita enumeración)
- `email`: campo único, normalizado a minúsculas
- `nombre`, `empresa`, `telefono`, `cargo`: datos del lead
- `fuente`: enum que indica cómo llegó el lead (`api`, `csv`, `webhook`, `manual`)
- `estado`: máquina de estados del pipeline (`nuevo` → `procesando` → `enriquecido` → `clasificado` → `accionado` → `error`)
- `clasificacion`: resultado de la IA (`hot`, `warm`, `cold`)
- `score`: puntuación 0-100 asignada por Claude
- `intencion`: texto libre con la intención detectada
- `empresa_inferida`: empresa inferida del email si no se proporcionó
- `completitud`: porcentaje de campos completados (0.0 a 1.0)
- `pipeline_iniciado_en`, `pipeline_completado_en`: timestamps del proceso

SQLAlchemy gestiona el connection pool automáticamente (`pool_pre_ping=True` para detectar conexiones caídas). Expone dos patrones de uso:
- `get_db_session()`: context manager para uso fuera de FastAPI
- `get_db()`: generador para inyección de dependencias en FastAPI

**Alembic** es la herramienta de migraciones de base de datos. Permite evolucionar el esquema de la base de datos de forma controlada y versionada. Cada migración es un archivo Python con dos funciones: `upgrade()` y `downgrade()`. Se usa así:

```bash
# Crear una nueva migración basada en los cambios al modelo
alembic revision --autogenerate -m "add campo nuevo"

# Aplicar todas las migraciones pendientes
alembic upgrade head

# Deshacer la última migración
alembic downgrade -1
```

Esto permite que el esquema de la base de datos esté siempre sincronizado con el código, sin modificar manualmente las tablas.

---

### 3.3 Pydantic + pydantic-settings

**Pydantic** es la librería de validación y serialización de datos. En este proyecto tiene dos usos principales:

**1. Schemas de la API** (`core/schemas.py`): definen qué datos acepta y devuelve cada endpoint.

- `LeadCreate`: datos mínimos para crear un lead (solo `email` es obligatorio)
- `LeadUpdate`: todos los campos opcionales para actualizaciones parciales
- `LeadResponse`: representación completa del lead para respuestas de la API
- `ClasificacionIA`: estructura de la respuesta de Claude (clasificacion, score, intencion, razonamiento)
- `WebhookLeadPayload`: payload del webhook externo

Cuando FastAPI recibe una petición, Pydantic valida automáticamente el cuerpo JSON contra el schema correspondiente. Si los datos no son válidos, devuelve un error 422 con detalles precisos sin necesidad de código de validación manual.

**2. Gestión de configuración** (`utils/config.py`): `pydantic-settings` extiende Pydantic para leer variables de entorno automáticamente.

```python
class Settings(BaseSettings):
    anthropic_api_key: str
    database_url: str
    n8n_pipeline_webhook_url: Optional[str] = None
    smtp_host: Optional[str] = None
    ...

    model_config = SettingsConfigDict(env_file=".env")
```

Al usar `@lru_cache` sobre la función `get_settings()`, la configuración se carga una sola vez y se reutiliza en toda la aplicación, evitando lecturas repetidas del sistema de archivos.

---

### 3.4 Anthropic Claude API

**Claude** (modelo `claude-haiku-4-5-20251001`) es la IA que clasifica cada lead. Se eligió Haiku por su velocidad y bajo coste, siendo ideal para clasificaciones en tiempo real.

El servicio de clasificación (`services/ai_classifier.py`) construye un prompt estructurado con todos los datos disponibles del lead y solicita a Claude que devuelva un JSON con:

```json
{
  "clasificacion": "hot",
  "score": 87,
  "intencion": "Alta intención de compra — CTO de empresa tecnológica buscando solución enterprise",
  "razonamiento": "Cargo directivo, empresa del sector tech, email corporativo..."
}
```

Claude evalúa factores como:
- **Cargo**: un CTO o CEO tiene más peso que un estudiante
- **Empresa**: empresa reconocida vs. email genérico
- **Completitud del perfil**: más datos = más contexto = mejor clasificación
- **Fuente**: un lead de un formulario específico puede indicar más intención

Las clasificaciones son:
- **HOT** (score 70-100): lead de alta prioridad, se activan todas las acciones
- **WARM** (score 40-69): interés moderado, se registra en CRM
- **COLD** (score 0-39): baja prioridad, solo se registra

El cliente Anthropic se inicializa con la API key de la variable de entorno y usa la API de mensajes con temperatura 0.3 para respuestas consistentes pero no completamente deterministas.

---

### 3.5 n8n (orquestador visual de workflows)

**n8n** es el sistema de orquestación que encadena los pasos del pipeline. Es una herramienta low-code/no-code con interfaz visual que permite crear workflows como grafos de nodos conectados.

#### Por qué n8n en lugar de Celery

El sistema originalmente usaba Celery (con Redis como broker de mensajes). Se migró a n8n por las siguientes razones:

1. **Visibilidad**: n8n muestra cada ejecución del workflow con todos los inputs/outputs de cada nodo, lo que facilita el debugging enormemente.
2. **Sin Redis**: n8n no necesita un broker de mensajes adicional, reduce la infraestructura.
3. **Modificable sin código**: los workflows se pueden ajustar desde la UI sin tocar Python.
4. **Reintentos visuales**: se puede reintentar cualquier ejecución fallida desde la UI.
5. **Integraciones nativas**: n8n tiene nodos nativos para Slack, Gmail, HubSpot, etc., que no requieren código.

#### Cómo funciona la integración

Cuando se crea un lead en la API, `utils/n8n_trigger.py` hace un POST HTTP al webhook de n8n:

```python
requests.post(
    settings.n8n_pipeline_webhook_url,
    json={"lead_id": str(lead_id)},
    timeout=5
)
```

n8n recibe este disparo y ejecuta el workflow `lead_pipeline.json`, que encadena:

1. **Nodo Webhook** — recibe el `lead_id`
2. **Nodo Set** — extrae y expone el `lead_id` como variable
3. **HTTP Request** — `POST /pipeline/enrich/{lead_id}` → enriquece el lead
4. **HTTP Request** — `POST /pipeline/classify/{lead_id}` → clasifica con IA
5. **Nodo Switch** — bifurca según `clasificacion` (hot/warm/cold)
6. **HTTP Request** — `POST /pipeline/actions/{lead_id}` → ejecuta acciones
7. **Nodo Slack** — alerta si es HOT (usando el nodo nativo de Slack en n8n)

Los workflows están en `n8n/workflows/` como ficheros JSON importables desde la UI de n8n.

#### Variables de entorno en n8n

n8n puede acceder a variables de entorno en expresiones usando la sintaxis `$env.VARIABLE_NAME`. En `docker-compose.yml` se expone `API_BASE_URL=http://api:8000` para que todos los nodos HTTP apunten a la API interna.

---

### 3.6 Docker + Docker Compose

**Docker** empaqueta cada servicio en un contenedor aislado con todas sus dependencias, garantizando que el sistema funciona igual en cualquier entorno (desarrollo, staging, producción).

**Docker Compose** orquesta los tres contenedores del sistema y gestiona sus dependencias:

```yaml
services:
  postgres:   # Base de datos
  api:        # FastAPI — depende de postgres (espera health check)
  n8n:        # Orquestador — depende de api
```

Puntos importantes de la configuración:

- **Health check de postgres**: el contenedor de la API no arranca hasta que PostgreSQL responde al comando `pg_isready`. Esto evita errores de conexión en el arranque.
- **Volúmenes persistentes**: `postgres_data` y `n8n_data` persisten entre reinicios de contenedores.
- **Red interna**: los contenedores se comunican por nombre de servicio (`api`, `postgres`, `n8n`) en lugar de IPs. Por eso `API_BASE_URL=http://api:8000` funciona.
- **Bind mount de código**: `./:/app` monta el código local en el contenedor de la API, permitiendo el hot-reload en desarrollo.

El `Dockerfile` (`docker/Dockerfile`) construye la imagen de la API: instala dependencias de `requirements.txt` y configura el comando de arranque.

---

### 3.7 GitHub Actions (CI/CD)

**GitHub Actions** automatiza tres trabajos en cada push o pull request al repositorio:

**Job 1: Lint** — ejecuta `ruff check .` para verificar que el código cumple los estándares de estilo. Falla si hay errores de linting, impidiendo que código mal formateado llegue a main.

**Job 2: Test** — ejecuta `pytest` con una base de datos SQLite en memoria (no necesita PostgreSQL real). Los tests son rápidos y no tienen dependencias externas.

**Job 3: Docker Build** — construye la imagen Docker para verificar que el `Dockerfile` es válido y que todas las dependencias se instalan correctamente.

El fichero de configuración está en `.github/workflows/ci.yml`. Esta pipeline garantiza que cualquier cambio al repositorio pasa por tres validaciones automáticas antes de poder mergearse.

---

### 3.8 pytest + httpx

**pytest** es el framework de testing de Python. El proyecto tiene tests en cuatro áreas:

- `tests/test_api.py`: tests de integración de los endpoints HTTP
- `tests/test_classifier.py`: tests unitarios del clasificador de IA (con mocks de la API de Anthropic)
- `tests/test_enrichment.py`: tests unitarios del servicio de enriquecimiento
- `tests/test_validators.py`: tests unitarios de los validadores

**httpx** es el cliente HTTP que usa FastAPI's `TestClient` internamente para hacer peticiones a la API en los tests sin necesitar un servidor real levantado.

El fichero `tests/conftest.py` configura:
- Base de datos SQLite en memoria (`:memory:`) para tests rápidos sin PostgreSQL
- Override de la dependencia `get_db` de FastAPI para usar la DB de test
- Fixtures reutilizables (`test_lead`, `client`, etc.)

---

### 3.9 ruff

**ruff** es un linter de Python escrito en Rust, extremadamente rápido (10-100x más rápido que flake8). Verifica:
- Errores de sintaxis y bugs comunes (reglas `E`, `F`)
- Imports no utilizados
- Variables no utilizadas
- Convenciones de estilo PEP 8

Se ejecuta con `ruff check .` y puede autoformatear con `ruff format .`. Está integrado en el pipeline de CI para bloquear código que no cumpla los estándares.

---

### 3.10 SMTP (Email)

**SMTP** es el protocolo estándar para envío de emails. El servicio `services/email_service.py` usa la librería `smtplib` de Python (incluida en la librería estándar) para enviar emails via STARTTLS.

Se activa solo para leads HOT y envía:
- Un email al equipo de ventas notificando el nuevo lead caliente
- Incluye nombre, empresa, cargo y la clasificación de IA

La configuración se hace via variables de entorno (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`). Si no están configuradas, el servicio simplemente logea un warning y continúa sin enviar email — degradación graceful.

---

### 3.11 HubSpot CRM

**HubSpot** es uno de los CRMs más populares del mercado. El servicio `services/crm_service.py` integra con la API v3 de HubSpot para crear o actualizar contactos.

Cuando se ejecutan las acciones del pipeline, si el lead es HOT o WARM, se crea un contacto en HubSpot con todos los datos del lead más la clasificación de IA como propiedad personalizada.

La integración usa la API REST de HubSpot con autenticación por Bearer token (`HUBSPOT_API_KEY`). Si la API key no está configurada, el servicio se salta silenciosamente la integración con CRM.

---

### 3.12 Slack Incoming Webhooks

**Slack** es la plataforma de comunicación de equipos. Las alertas de Slack se envían de dos formas:

1. **Desde n8n**: el workflow `lead_pipeline.json` tiene un nodo Slack nativo que envía un mensaje directamente a un canal cuando el lead es HOT. Usa la variable `$env.SLACK_WEBHOOK_URL` configurada en Docker Compose.

2. **Desde Python**: `services/alert_service.py` puede enviar alertas via Incoming Webhook (POST HTTP a una URL de Slack) como fallback o para alertas adicionales.

Los Incoming Webhooks de Slack son URLs que aceptan JSON con el formato `{"text": "mensaje"}`. No requieren autenticación porque la URL en sí es el secreto — quien tenga la URL puede publicar en el canal configurado.

---

## 4. Flujo detallado paso a paso

### Escenario: Un lead llega via API

**Paso 1 — Ingesta**

```
POST /leads/
{
  "email": "cto@techcorp.com",
  "nombre": "Ana García",
  "empresa": "TechCorp",
  "cargo": "CTO"
}
```

FastAPI recibe la petición. Pydantic valida el cuerpo y normaliza el email (minúsculas). Se llama a `validators.py` para normalizar el teléfono si existe.

**Paso 2 — Persistencia**

El lead se guarda en PostgreSQL con estado `nuevo` mediante SQLAlchemy. Se genera un UUID automáticamente como ID.

**Paso 3 — Disparo del pipeline**

`utils/n8n_trigger.py` hace un POST HTTP al webhook de n8n con el `lead_id`. Si n8n no está disponible o la URL no está configurada, se logea un warning y la petición de API responde igualmente con 201 Created.

**Paso 4 — n8n recibe el trigger**

El workflow `lead_pipeline.json` en n8n se activa. El nodo Webhook recibe el `lead_id` y lo expone para los nodos siguientes.

**Paso 5 — Enriquecimiento**

n8n llama a `POST /pipeline/enrich/{lead_id}`. El endpoint (`api/routes/pipeline.py`) invoca `services/enrichment.py`:

- Si el lead no tiene empresa, intenta inferirla del dominio del email (`techcorp.com` → `TechCorp`)
- Categoriza el cargo (`CTO` → directivo → alta puntuación implícita)
- Calcula la `completitud` (qué porcentaje de campos están rellenos)
- Actualiza el estado a `enriquecido` en la base de datos

**Paso 6 — Clasificación con IA**

n8n llama a `POST /pipeline/classify/{lead_id}`. El endpoint invoca `services/ai_classifier.py`:

- Construye un prompt con todos los datos del lead
- Llama a Claude (claude-haiku-4-5-20251001) via la API de Anthropic
- Claude devuelve clasificación, score, intención y razonamiento
- Se guarda en el lead: `clasificacion=hot`, `score=87`, `intencion="Alta intención..."`
- El estado pasa a `clasificado`

**Paso 7 — Switch en n8n**

El nodo Switch de n8n lee el campo `clasificacion` de la respuesta del paso anterior y bifurca la ejecución:
- `hot` → rama HOT
- `warm` → rama WARM
- `cold` → rama COLD

**Paso 8 — Acciones**

n8n llama a `POST /pipeline/actions/{lead_id}`. El endpoint invoca los servicios según la clasificación:

- **HOT**: CRM (crear contacto en HubSpot) + Email (notificar a ventas)
- **WARM**: CRM (crear contacto en HubSpot)
- **COLD**: solo registro en logs

**Paso 9 — Alerta Slack (solo HOT)**

El nodo Slack nativo de n8n envía un mensaje al canal configurado:

```
🔥 Nuevo lead HOT: Ana García (CTO en TechCorp)
Score: 87/100
Intención: Alta intención de compra...
```

**Paso 10 — Finalización**

El estado del lead se actualiza a `accionado` con timestamp de `pipeline_completado_en`. El ciclo está completo.

---

## 5. Estructura de archivos

```
lead-automation/
│
├── api/                          # Capa de presentación (HTTP)
│   ├── main.py                   # App FastAPI: routers, middleware, lifespan
│   └── routes/
│       ├── leads.py              # CRUD de leads + subida de CSV
│       ├── webhooks.py           # Webhook externo con autenticación por API key
│       └── pipeline.py           # Endpoints consumidos por n8n
│
├── core/                         # Núcleo del dominio
│   ├── models.py                 # Modelo SQLAlchemy Lead + enums de estado
│   ├── schemas.py                # Schemas Pydantic para validación y serialización
│   └── database.py               # Engine, sesiones y dependencias FastAPI
│
├── services/                     # Servicios de negocio
│   ├── ai_classifier.py          # Integración con Claude para clasificar leads
│   ├── enrichment.py             # Inferencia de empresa, categorización de cargo
│   ├── email_service.py          # Envío de emails via SMTP
│   ├── crm_service.py            # Integración con HubSpot API v3
│   └── alert_service.py          # Alertas via Slack Incoming Webhook
│
├── utils/                        # Utilidades transversales
│   ├── config.py                 # Variables de entorno con pydantic-settings
│   ├── logger.py                 # Logger con salida JSON estructurada
│   ├── validators.py             # Normalización de email, teléfono, nombre
│   └── n8n_trigger.py            # Disparo HTTP hacia webhooks de n8n
│
├── n8n/
│   └── workflows/
│       ├── lead_pipeline.json    # Workflow principal: enrich → classify → actions
│       └── csv_import.json       # Workflow de importación masiva de CSV
│
├── workflows/                    # Stubs que documentan la migración de Celery
│   ├── celery_app.py             # [Vacío] Celery reemplazado por n8n
│   └── lead_pipeline.py          # [Vacío] Pipeline ahora en n8n
│
├── tests/
│   ├── conftest.py               # Fixtures: DB SQLite en memoria, cliente de test
│   ├── test_api.py               # Tests de integración de endpoints
│   ├── test_classifier.py        # Tests unitarios del clasificador (mocks)
│   ├── test_enrichment.py        # Tests unitarios del enriquecimiento
│   └── test_validators.py        # Tests unitarios de validadores
│
├── alembic/                      # Migraciones de base de datos
│   ├── env.py
│   └── versions/                 # Una carpeta con cada migración
│
├── scripts/
│   └── import_csv.py             # CLI alternativo para importar CSV sin n8n
│
├── docker/
│   └── Dockerfile                # Imagen Docker de la API
│
├── .github/
│   └── workflows/
│       └── ci.yml                # Pipeline CI: lint → test → docker build
│
├── docker-compose.yml            # Orquestación de contenedores (api + n8n + postgres)
├── .env.example                  # Plantilla de variables de entorno
├── requirements.txt              # Dependencias Python
├── alembic.ini                   # Configuración de Alembic
└── README.md                     # Documentación del proyecto
```

---

## 6. Pipeline de IA en detalle

El clasificador de IA es el corazón inteligente del sistema. Funciona así:

### Construcción del prompt

```python
prompt = f"""
Analiza este lead y clasifícalo.

Datos del lead:
- Email: {lead.email}
- Nombre: {lead.nombre or 'No disponible'}
- Empresa: {lead.empresa or lead.empresa_inferida or 'No disponible'}
- Cargo: {lead.cargo or 'No disponible'}
- Completitud del perfil: {lead.completitud:.0%}

Clasifica como:
- hot: alta probabilidad de conversión (score 70-100)
- warm: interés moderado (score 40-69)
- cold: baja probabilidad (score 0-39)

Responde SOLO con JSON válido:
{{"clasificacion": "hot|warm|cold", "score": 0-100, "intencion": "...", "razonamiento": "..."}}
"""
```

### Parámetros de la llamada

- **Modelo**: `claude-haiku-4-5-20251001` — rápido y económico para clasificaciones en tiempo real
- **Max tokens**: 500 — suficiente para el JSON de respuesta
- **Temperatura**: 0.3 — respuestas consistentes con algo de variabilidad

### Parseo de la respuesta

Claude devuelve el JSON como string. El servicio lo parsea con `json.loads()` y lo valida con el schema Pydantic `ClasificacionIA`. Si Claude devuelve JSON malformado (raro pero posible), el endpoint devuelve un error 500 y n8n puede reintentar.

### Criterios de clasificación que usa Claude

Claude infiere múltiples señales de los datos:
- **Cargo**: roles C-level (CEO, CTO, COO) → hot; roles técnicos medios → warm; roles junior → cold
- **Empresa**: empresa conocida o dominio corporativo → +puntos; Gmail/Hotmail → -puntos
- **Completitud**: perfil completo indica más interés real
- **Empresa inferida vs. declarada**: si se proporcionó empresa explícitamente indica más intención

---

## 7. Workflows n8n en detalle

### lead_pipeline.json — Pipeline principal

```
[Webhook]           → Recibe {lead_id} desde la API Python
    ↓
[Set lead_id]       → Extrae lead_id del body para usarlo en nodos posteriores
    ↓
[Enriquecer]        → HTTP POST http://api:8000/pipeline/enrich/{lead_id}
    ↓
[Clasificar]        → HTTP POST http://api:8000/pipeline/classify/{lead_id}
    ↓
[Switch]            → Lee $.body.clasificacion
    ├── hot  → [Acciones HOT] → HTTP POST /pipeline/actions/{id}
    │              ↓
    │          [Slack 🔥]   → Mensaje al canal de ventas
    ├── warm → [Acciones WARM] → HTTP POST /pipeline/actions/{id}
    └── cold → [Log COLD]  → Nodo de solo logging
```

Cada nodo HTTP en n8n muestra el request y response completo en el historial de ejecuciones, lo que facilita depurar problemas.

### csv_import.json — Importación masiva

```
[Webhook]           → Recibe {leads: [{...}, ...]}
    ↓
[Separar Leads]     → Split en items individuales
    ↓
[Filtrar email]     → Descarta items sin email válido
    ↓
[Crear Lead]        → HTTP POST /leads/ para cada item
    ↓
[Filtrar duplicados]→ Descarta respuestas 409 (email duplicado)
    ↓
[Agregar]           → Recoge todos los resultados
    ↓
[Resumen]           → Calcula stats (creados, duplicados, errores)
    ↓
[Slack 📄]          → Envía resumen al canal de importaciones
```

Este workflow permite importar cientos de leads en paralelo desde n8n, con reporte automático de resultados.

---

## 8. Variables de entorno y configuración

Todas las variables se definen en `.env` (basado en `.env.example`) y se cargan automáticamente via pydantic-settings.

| Variable | Requerida | Uso |
|----------|-----------|-----|
| `ANTHROPIC_API_KEY` | **Sí** | Autenticación con la API de Claude |
| `DATABASE_URL` | **Sí** | Conexión a PostgreSQL |
| `N8N_ENCRYPTION_KEY` | **Sí** | Cifra credenciales almacenadas en n8n |
| `API_SECRET_KEY` | **Sí** | Autenticación del webhook externo (`x-api-key`) |
| `N8N_PIPELINE_WEBHOOK_URL` | Recomendada | URL del webhook de n8n para el pipeline |
| `N8N_CSV_WEBHOOK_URL` | No | URL del webhook de n8n para importación CSV |
| `SMTP_HOST/USER/PASSWORD` | No | Envío de emails (si no se configura, se omite) |
| `SMTP_PORT` | No | Puerto SMTP (por defecto 587) |
| `EMAIL_FROM` | No | Dirección remitente |
| `EMAIL_NOTIFICACION_DESTINO` | No | Destinatario de notificaciones |
| `HUBSPOT_API_KEY` | No | Integración CRM (si no se configura, se omite) |
| `HUBSPOT_PORTAL_ID` | No | ID del portal HubSpot |
| `SLACK_WEBHOOK_URL` | No | Alertas Slack (usado por n8n y por Python) |
| `APP_ENV` | No | Entorno (`development`/`production`) |
| `LOG_LEVEL` | No | Nivel de logging (por defecto `INFO`) |

El sistema está diseñado para degradación graceful: si una integración opcional no está configurada (HubSpot, SMTP, Slack), simplemente se omite esa acción y continúa con las demás.

---

## 9. Tests y calidad de código

### Estrategia de testing

El proyecto tiene tres niveles de tests:

**Tests unitarios** — prueban funciones aisladas con mocks:
- `test_classifier.py`: mockea `anthropic.Anthropic` para no gastar tokens en tests
- `test_enrichment.py`: prueba la lógica de inferencia de empresa y cargo
- `test_validators.py`: prueba normalización de emails, teléfonos y nombres

**Tests de integración** — prueban los endpoints HTTP contra una DB real (SQLite en memoria):
- `test_api.py`: crea leads, actualiza, elimina, prueba paginación, prueba CSV upload

### Configuración de tests (`conftest.py`)

```python
# Base de datos SQLite en memoria — rápida, sin dependencias externas
engine = create_engine("sqlite:///:memory:")

# Override de la dependencia de FastAPI para usar la DB de test
app.dependency_overrides[get_db] = override_get_db
```

### Ejecución de tests

```bash
pytest                    # Todos los tests
pytest tests/test_api.py  # Solo tests de API
pytest -v                 # Verbose (muestra nombre de cada test)
pytest --cov=.            # Con cobertura de código
```

### Ruff (linting)

```bash
ruff check .              # Verificar errores
ruff check . --fix        # Corregir automáticamente los que se pueden
ruff format .             # Formatear el código
```

---

## 10. Logging estructurado

El sistema usa logging en formato JSON (`utils/logger.py`) en lugar de texto plano. Cada log incluye:

```json
{
  "timestamp": "2026-03-28T10:23:45.123Z",
  "level": "INFO",
  "logger": "api.routes.leads",
  "message": "Lead creado exitosamente",
  "lead_id": "550e8400-e29b-41d4-a716-446655440000",
  "email": "cto@techcorp.com"
}
```

El formato JSON facilita la ingesta en herramientas como Datadog, CloudWatch, ELK Stack o cualquier sistema de observabilidad que consuma logs estructurados.

---

## Resumen

| Componente | Tecnología | Por qué |
|-----------|-----------|---------|
| API REST | FastAPI | Velocidad, validación automática, Swagger |
| Base de datos | PostgreSQL | Robustez, UUIDs, fiabilidad |
| ORM | SQLAlchemy | Abstracción de DB, migrations |
| Migraciones | Alembic | Control de versiones del esquema |
| Validación | Pydantic | Type safety, serialización automática |
| Configuración | pydantic-settings | Variables de entorno tipadas |
| IA | Claude (Anthropic) | Clasificación contextual precisa |
| Orquestación | n8n | Visibilidad, sin Redis, editable sin código |
| Contenedores | Docker Compose | Reproducibilidad, aislamiento |
| CI/CD | GitHub Actions | Automatización de calidad |
| Testing | pytest + httpx | Tests rápidos, sin servidor real |
| Linting | ruff | 100x más rápido que flake8 |
| Email | smtplib (SMTP) | Notificaciones, librería estándar Python |
| CRM | HubSpot API v3 | Integración con el CRM más popular |
| Alertas | Slack Webhooks | Notificaciones en tiempo real al equipo |
