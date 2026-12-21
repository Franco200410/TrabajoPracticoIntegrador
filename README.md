# CRCE — Centro Regional de Coordinación de Emergencias

Trabajo Práctico Integrador de Paradigmas de Programación V (FIE). API HTTP en capas sobre FastAPI y MongoDB, con el modelo de dominio orientado a objetos en Python.

## Estructura

```
app/
  main.py               arranque de la API, routers y manejador central de errores
  dependencies.py       inyección de services, repositorios y usuario (Depends)
  internal/             conexión a Mongo, reloj, identificadores, carga inicial, errores HTTP
  comun/                catálogos y errores compartidos (TipoSituacion, Gravedad, CrceError)
  identidad/            usuario autenticado y cuentas de demostración
  avisos/               domain, schemas, service, repository, router
  emergencias/          domain, schemas, service, repository, router (incluye misiones)
  recursos/             domain (la API de recursos llega en la etapa 2)
  bitacora/             domain, service (registro de operaciones), repository
tests/                  tests del dominio y de los services (sin MongoDB)
bruno/                  colección de solicitudes de prueba
```

Cada capa tiene un solo motivo de cambio: el **router** traduce HTTP, el **service** ejecuta el caso de uso, el **domain** protege las reglas y el **repository** convierte entre objetos de dominio y documentos de Mongo. El dominio no importa FastAPI, Pydantic ni PyMongo.

## Requisitos

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (incluye Docker Compose)
- [uv](https://docs.astral.sh/uv/) para correr los tests y la API fuera de Docker
- [Bruno](https://www.usebruno.com/) para la colección de pruebas

## Levantar todo con Docker

```bash
docker compose up --build -d     # construye la API y levanta API + MongoDB
docker compose ps                # ambos servicios deben figurar corriendo
docker compose logs -f api db    # para diagnosticar si algo falla
docker compose down              # detiene todo y conserva los datos (volumen mongo-data)
```

La documentación interactiva queda en http://localhost:8000/docs.
`docker compose down -v` borra también el volumen, es decir, todos los datos.

## Correr la API fuera de Docker

```bash
uv sync
cp .env.example .env             # en Windows: copy .env.example .env
docker compose up -d db          # solo MongoDB
uv run fastapi dev app/main.py   # API con recarga automática
```

Para probar sin MongoDB, poné `CRCE_REPOSITORIOS=memoria` en el `.env`: la API usa los repositorios en memoria y los datos se pierden al reiniciarla.

## Tests

```bash
uv run pytest
```

Incluye los tests del dominio (reglas e invariantes, escenarios PV) y los de los services, que usan repositorios en memoria y no necesitan MongoDB.

## Colección Bruno

Bruno es un cliente para probar APIs: cada solicitud (método, URL, cuerpo y verificaciones de la respuesta) se guarda como un archivo `.bru` dentro de `bruno/`, así que la colección queda versionada junto al código.

1. Con la API levantada, abrí Bruno y elegí **Open Collection** → carpeta `bruno/`.
2. Arriba a la derecha seleccioná el entorno **local** (`baseUrl = http://localhost:8000`).
3. Click derecho sobre la colección → **Run** para correr todas las solicitudes en orden.

Desde la terminal también se puede correr con Bruno CLI:

```bash
cd bruno
npx @usebruno/cli run --env local -r
```

Las carpetas siguen el orden de los escenarios: avisos (PV01), evaluación (PV02), emergencias y misiones (PV03, PV04) y compatibilidad situación–misión (PV05). Incluyen los casos de error esperados (401, 403, 404, 409 y 422).

## Usuarios de demostración

Mientras no esté incorporada la autenticación, cada solicitud identifica al usuario con el encabezado `X-Usuario`. El cliente envía solo el identificador; el perfil sale de la cuenta guardada en el servidor (se carga al arrancar la API).

| X-Usuario | Nombre | Perfil |
|---|---|---|
| R1 | Ana Reportante | Reportante |
| R2 | Beto Reportante | Reportante |
| O1 | Luis Operador | Operador |
| RR1 | Marta Responsable | Responsable de recursos |
| J1 | Bruno Jefe | Jefe de unidad (personal P1) |
| J2 | Dani Jefe | Jefe de unidad (personal P4) |
| S1 | Sofia Supervisora | Supervisor |

## Operaciones disponibles (etapa 1)

| Método y ruta | Caso de uso | Perfil |
|---|---|---|
| `POST /avisos` | CU-01 registrar aviso | Reportante |
| `GET /avisos` | CU-03 listar avisos (propios; `?estado=Pendiente` para el operador) | Reportante, Operador, Supervisor |
| `GET /avisos/{id}` | CU-03 detalle del aviso | Reportante dueño, Operador, Supervisor |
| `POST /avisos/{id}/notas` | CU-02 agregar nota | Reportante dueño |
| `POST /avisos/{id}/aceptacion` | CU-05 aceptar aviso (crea la emergencia) | Operador |
| `POST /avisos/{id}/descarte` | CU-06 descartar aviso | Operador |
| `GET /avisos/{id}/emergencia` | CU-04 vista restringida de la emergencia propia | Reportante dueño |
| `GET /emergencias/abiertas` | CU-07 emergencias abiertas por prioridad | Operador, Supervisor |
| `GET /emergencias/{id}` | detalle con misiones | Operador, Supervisor |
| `POST /emergencias/{id}/misiones` | CU-08 crear misión | Operador |
| `GET /misiones/{id}` | detalle de la misión | Operador, Supervisor |
| `POST /misiones/{id}/cancelacion` | CU-11 cancelar misión | Operador |

Cada operación que cambia el estado queda registrada en la bitácora (colección `bitacora`), recién después de que el dominio la acepta.

## Errores

Todos los errores de negocio pasan por un único traductor a HTTP (`app/internal/errores_http.py`) y responden `{"detail": "<motivo>", "error": "<tipo de error>"}`.

| Código | Cuándo |
|---|---|
| 401 | falta el encabezado `X-Usuario` o el usuario no existe |
| 403 | el perfil no puede hacer la operación, o el recurso pertenece a otro usuario |
| 404 | el recurso no existe (un aviso ajeno también se informa como inexistente) |
| 409 | la regla de negocio no lo permite en el estado actual (aviso ya evaluado, misión incompatible, transición inválida) |
| 422 | datos inválidos o fuera de catálogo |
