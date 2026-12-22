# CRCE — Centro Regional de Coordinación de Emergencias

Trabajo Práctico Integrador de Paradigmas de Programación V (FIE). API HTTP en capas sobre FastAPI y MongoDB, con el modelo de dominio orientado a objetos en Python.

## Estructura

```
app/
  main.py               arranque de la API, routers y manejador central de errores
  dependencies.py       inyección de services, repositorios y usuario (Depends)
  internal/             conexión a Mongo, reloj, identificadores, seguridad, carga inicial, errores HTTP
  comun/                catálogos y errores compartidos (TipoSituacion, Gravedad, CrceError)
  identidad/            cuentas, sesiones e inicio de sesión (domain, schemas, service, repository, router)
  gui/                  interfaz gráfica: router y plantillas HTML (Jinja2)
  avisos/               domain, schemas, service, repository, router
  emergencias/          domain, schemas, service, repository, router (incluye misiones)
  recursos/             domain, schemas, service, repository, router (unidades y catálogo)
  bitacora/             domain, schemas, service (registro e historial), repository, router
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

La interfaz gráfica queda en http://localhost:8000/gui y la documentación interactiva de la API en http://localhost:8000/docs.
`docker compose down -v` borra también el volumen, es decir, todos los datos: al volver a levantar, la API carga de nuevo las cuentas y las unidades de demostración.

## Correr la API fuera de Docker

```bash
uv sync
cp .env.example .env             # en Windows: copy .env.example .env
docker compose up -d db          # solo MongoDB
uv run fastapi dev app/main.py   # API con recarga automática
```

Para probar sin MongoDB, poné `CRCE_REPOSITORIOS=memoria` en el `.env`: la API usa los repositorios en memoria y los datos se pierden al reiniciarla.

El `.env` tiene que incluir `CRCE_CLAVE_DEMO` (la contraseña de las cuentas de demo). Si lo copiaste antes de la etapa 4, volvé a copiarlo desde `.env.example`; sin esa variable la API no arranca.

## Tests

```bash
uv run pytest
```

Incluye los tests del dominio (reglas e invariantes, escenarios PV) y los de los services, que usan repositorios en memoria y no necesitan MongoDB. Cada test de services arranca con las unidades de demostración cargadas y relee el estado desde los repositorios, así comprueba lo que efectivamente quedó guardado. `tests/test_gui.py` recorre la interfaz gráfica como lo haría un navegador, incluido el escenario completo de PV19.

## Interfaz gráfica

Páginas HTML generadas en el servidor con plantillas Jinja2 (incluido en `fastapi[standard]`): formularios y listados, sin JavaScript. La interfaz usa los mismos services que la API, así que las reglas de negocio y los permisos se verifican en un solo lugar. Para entrar: http://localhost:8000/gui, con las cuentas de demostración.

- Cada perfil ve en el menú solo sus opciones y entra a su página de inicio: el reportante a sus avisos, el operador a los avisos pendientes, el responsable a las unidades, el jefe a su unidad y el supervisor a las emergencias.
- Los estados se muestran con colores (pendiente, asignada, en ejecución, finalizada, cancelada; libre, reservada; habilitada, en mantenimiento).
- Si una operación no puede completarse, la página vuelve a mostrarse con el motivo de negocio (por ejemplo, cada requisito que la unidad no cumple). Una página fuera del perfil muestra el motivo del rechazo.
- La sesión viaja en una cookie `HttpOnly` con el mismo token de `POST /sesion`. **Salir** la cierra.
- Las fechas se muestran en hora de Argentina (UTC-3); el sistema las guarda en UTC.

### Guion para la demostración de PV19

Con los datos recién cargados (si hace falta, `docker compose down -v` y `docker compose up -d`):

1. **R1 (reportante):** registra un aviso de inundación en Barrio Costanero, gravedad alta, y agrega una nota.
2. **O1 (operador):** en *Avisos pendientes* abre el aviso y lo acepta: se crea la emergencia. Crea una misión de rescate e intenta asignarle **U2**: se rechaza porque U2 tiene un solo rescatista.
3. **RR1 (responsable):** en *Unidades → U2* agrega a **P8 Hugo** (rescatista libre).
4. **O1:** vuelve a la misión y asigna U2: queda *Asignada* y U2 pasa a *Reservada*.
5. **J2 (jefe de U2):** en *Mi unidad* ve la misión, la inicia, registra una novedad y la finaliza con resultado satisfactorio.
6. **S1 (supervisora):** en *Emergencias* abre la emergencia, la cierra y consulta *Ver el historial de esta emergencia*.
7. **R1:** abre su aviso y ve el estado de la emergencia (cerrada), sin misiones ni recursos.

Los casos negativos están cubiertos por la colección Bruno.

## Colección Bruno

Bruno es un cliente para probar APIs: cada solicitud (método, URL, cuerpo y verificaciones de la respuesta) se guarda como un archivo `.bru` dentro de `bruno/`, así que la colección queda versionada junto al código.

1. Con la API levantada, abrí Bruno y elegí **Open Collection** → carpeta `bruno/`.
2. Arriba a la derecha seleccioná el entorno **local** (`baseUrl = http://localhost:8000`).
3. Click derecho sobre la colección → **Run** para correr todas las solicitudes en orden.

La colección parte de las unidades de demostración tal como se cargan al arrancar. Si antes usaste la interfaz y dejaste misiones en curso o unidades modificadas (por ejemplo, después de ensayar PV19), reiniciá los datos con `docker compose down -v` y `docker compose up -d`.

La carpeta `00 Sesion` inicia sesión con cada usuario de demo y guarda su token (`tokenR1`, `tokenO1`, etc.); el resto de las solicitudes lo envía como `Authorization: Bearer`. Los tokens viven mientras Bruno está abierto: para correr una carpeta suelta después de reabrirlo, corré antes `00 Sesion`.

Desde la terminal también se puede correr con Bruno CLI:

```bash
cd bruno
npx @usebruno/cli run --env local -r
```

Las carpetas siguen el orden de los escenarios e incluyen los casos de error esperados (401, 403, 404, 409 y 422):

| Carpeta | Escenarios |
|---|---|
| 00 Sesion | CU-23: inicio y cierre de sesión, credenciales inválidas |
| 01 Avisos | PV01 |
| 02 Evaluacion | PV02 |
| 03 Emergencias y misiones | PV03, PV04 |
| 04 Compatibilidad situacion-mision | PV05 |
| 05 Recursos | consultas, catálogo y composición de unidades |
| 06 Evacuacion capacidad y exclusividad | PV06, PV10, PV15 |
| 07 Rescate ejecucion y rechazo | PV07, PV11, PV12, PV13, PV14, PV15, PV18 |
| 08 Equipamiento y cancelacion | PV09, PV14, PV15 |
| 09 Asistencia sanitaria | PV08 |
| 10 Cierre de emergencia | PV16 |
| 11 Supervision e historial | CU-21, PV17 |

La colección se puede correr varias veces seguidas sobre la misma base: cada misión termina cancelada o finalizada y las carpetas devuelven las unidades a su composición inicial (por ejemplo, Hugo vuelve a quedar libre al final de la carpeta 07).

## Autenticación y usuarios de demostración

Cada usuario tiene su cuenta con contraseña. Para operar, primero se inicia sesión y después cada solicitud envía el token recibido:

```bash
curl -X POST http://localhost:8000/sesion -d "username=O1&password=crce2026"
# {"access_token": "...", "token_type": "bearer", "vence": "...", "usuario": {...}}
curl http://localhost:8000/emergencias/abiertas -H "Authorization: Bearer <access_token>"
```

En http://localhost:8000/docs, el botón **Authorize** pide usuario y contraseña y agrega el token a todas las pruebas.

Al arrancar, la API crea las cuentas de demo que falten (carga inicial reproducible). Todas usan la contraseña de la variable `CRCE_CLAVE_DEMO`, que en `docker-compose.yaml` y `.env.example` es **`crce2026`**. La contraseña se fija al crear la cuenta: si se cambia la variable, las cuentas ya creadas conservan la anterior (`docker compose down -v` las vuelve a crear).

| Usuario | Nombre | Perfil |
|---|---|---|
| R1 | Ana Reportante | Reportante |
| R2 | Beto Reportante | Reportante |
| O1 | Luis Operador | Operador |
| RR1 | Marta Responsable | Responsable de recursos |
| J1 | Bruno Jefe | Jefe de unidad U1 (personal P1) |
| J2 | Dani Jefe | Jefe de unidad U2 (personal P4) |
| S1 | Sofia Supervisora | Supervisor |

Cómo se protege:

- La contraseña se guarda solo como hash PBKDF2-HMAC-SHA256 (600.000 iteraciones, sal aleatoria por cuenta), calculado con la librería estándar de Python (`hashlib`).
- Usuario inexistente, contraseña incorrecta y cuenta deshabilitada responden lo mismo (401 `Usuario o contrasena incorrectos`), con el mismo tiempo de cálculo: la respuesta no revela qué cuentas existen.
- El token es un valor aleatorio de 32 bytes. En la base se guarda su huella SHA-256, no el token. La sesión vence a las 8 horas (Mongo borra las vencidas con un índice TTL) y `DELETE /sesion` la cierra antes.
- El perfil y el vínculo del jefe con su personal salen de la cuenta guardada en el servidor; el cliente no puede elegirlos.

## Unidades de demostración

Al arrancar, la API carga también bases, personal, vehículos, equipamiento y seis unidades (solo si todavía no existen). Están armadas para que cada escenario PV tenga una unidad apta y otra que no:

| Unidad | Base | Jefe | Dotación (competencia) | Vehículo | Equipamiento |
|---|---|---|---|---|---|
| U1 | B1 Base Norte | P1 Bruno (conducción) | P2 Carla, P3 Dario (rescate) | V1 rescate | EQ1 rescate |
| U2 | B2 Base Sur | P4 Dani (conducción) | P5 Eva (rescate) | V2 rescate | EQ2 rescate |
| U3 | B1 Base Norte | P6 Fede (conducción) | P7 Gabi (evacuación) | V3 transporte, 6 personas | — |
| U4 | B2 Base Sur | P9 Ines (conducción) | P10 Juan (evacuación) | V4 transporte, 12 personas | — |
| U5 | B1 Base Norte | P11 Karen (conducción) | P12 Leo (primeros auxilios) | V5 ambulancia | EQ5 sanitario |
| U6 | B2 Base Sur | P13 Mara (conducción) | P14 Nico (primeros auxilios) | V6 transporte, 10 personas | EQ6 sanitario |

Quedan libres, para componer unidades: P8 Hugo (rescate), V7 (rescate) y EQ7 (rescate).

El compromiso de una unidad (Libre, Reservada o EnEjecucion) no se guarda: se deriva de la misión activa que la tiene asignada. Por eso el repositorio de recursos, al leer una unidad, le pide al de emergencias su misión activa.

## Operaciones disponibles

| Método y ruta | Caso de uso | Perfil |
|---|---|---|
| `POST /sesion` | CU-23 iniciar sesión (formulario `username`, `password`) | Todos, sin token |
| `GET /sesion` | datos del usuario de la sesión | Todos |
| `DELETE /sesion` | cerrar la sesión | Todos |
| `POST /avisos` | CU-01 registrar aviso | Reportante |
| `GET /avisos` | CU-03 listar avisos (propios; `?estado=Pendiente` para el operador) | Reportante, Operador, Supervisor |
| `GET /avisos/{id}` | CU-03 detalle del aviso | Reportante dueño, Operador, Supervisor |
| `POST /avisos/{id}/notas` | CU-02 agregar nota | Reportante dueño |
| `POST /avisos/{id}/aceptacion` | CU-05 aceptar aviso (crea la emergencia) | Operador |
| `POST /avisos/{id}/descarte` | CU-06 descartar aviso | Operador |
| `GET /avisos/{id}/emergencia` | CU-04 vista restringida de la emergencia propia | Reportante dueño |
| `GET /emergencias/abiertas` | CU-07 emergencias abiertas por prioridad | Operador, Supervisor |
| `GET /emergencias?estado=ABIERTA\|CERRADA` | CU-21 todas las emergencias: abiertas por prioridad y después cerradas | Supervisor |
| `POST /emergencias/{id}/cierre` | CU-20 cerrar emergencia | Supervisor |
| `GET /emergencias/{id}` | detalle con misiones | Operador, Supervisor |
| `POST /emergencias/{id}/misiones` | CU-08 crear misión | Operador |
| `GET /misiones?estado=&unidad_id=` | CU-21 todas las misiones, con filtros opcionales | Operador, Supervisor |
| `GET /misiones/{id}` | detalle de la misión | Operador, Supervisor, Jefe de la unidad asignada |
| `POST /misiones/{id}/asignacion` | CU-09 asignar unidad | Operador |
| `POST /misiones/{id}/reasignacion` | CU-10 reasignar unidad | Operador |
| `POST /misiones/{id}/cancelacion` | CU-11 cancelar misión | Operador |
| `GET /mi-unidad/misiones` | CU-12 misiones activas de la unidad propia | Jefe de unidad |
| `POST /misiones/{id}/inicio` | CU-13 iniciar misión | Jefe de la unidad asignada |
| `POST /misiones/{id}/rechazo` | CU-14 rechazar misión con justificación | Jefe de la unidad asignada |
| `POST /misiones/{id}/novedades` | CU-15 registrar novedad | Jefe de la unidad asignada |
| `POST /misiones/{id}/finalizacion` | CU-16 finalizar misión | Jefe de la unidad asignada |
| `GET /unidades`, `GET /unidades/{id}` | consulta de unidades con su compromiso | Operador, Responsable, Supervisor |
| `GET /mi-unidad` | unidad propia | Jefe de unidad |
| `POST /unidades` | CU-17 crear unidad con recursos libres | Responsable |
| `POST /unidades/{id}/integrantes`, `DELETE /unidades/{id}/integrantes/{personal_id}` | CU-17 agregar o retirar integrante | Responsable |
| `PUT /unidades/{id}/vehiculo` | CU-17 reemplazar vehículo | Responsable |
| `POST /unidades/{id}/equipamiento`, `DELETE /unidades/{id}/equipamiento/{equipo_id}` | CU-17 agregar o retirar equipamiento | Responsable |
| `PUT /unidades/{id}/condicion` | CU-18 cambiar condición de servicio | Responsable |
| `GET` y `POST /bases`, `/personal`, `/vehiculos`, `/equipamiento` | CU-19 catálogo de recursos | Responsable (consulta también Supervisor) |
| `POST /personal/{id}/competencias`, `DELETE /personal/{id}/competencias/{competencia}` | CU-19 competencias | Responsable |
| `PUT /vehiculos/{id}/estado`, `PUT /equipamiento/{id}/estado` | CU-19 estado operativo | Responsable |
| `GET /historial?recurso_id=&operacion=&desde=&hasta=` | CU-22 historial de operaciones | Supervisor, Operador, Jefe de unidad |

Cada operación que cambia el estado queda registrada en la bitácora (colección `bitacora`), recién después de que el dominio la acepta. Una asignación o un cambio que el dominio rechaza no deja nada guardado ni registrado (PV18).

Las unidades comprometidas (reservadas o en ejecución) no admiten cambios de composición, de condición ni de estado de sus recursos (PV14); la API responde 409 con `UnidadComprometidaError`.

## Cierre e historial

Una emergencia se cierra solo cuando todas sus misiones están finalizadas o canceladas y al menos una terminó con resultado `SATISFACTORIO` (PV16). Si no, responde 409 con `EmergenciaNoCerrableError` y el motivo; la emergencia sigue abierta y admite nuevas misiones. Una vez cerrada, no admite misiones nuevas ni un segundo cierre (`EmergenciaCerradaError`).

`GET /historial` devuelve los registros en orden cronológico, con actor, fecha y hora, operación, recursos afectados, cambios, motivo y resultado. Todos los filtros son opcionales y se combinan:

- `recurso_id`: registros que afectan a ese recurso. Con el identificador de una emergencia se obtiene su historia completa, porque cada operación sobre una misión registra también su emergencia.
- `operacion`: por ejemplo `REASIGNAR_MISION` (no distingue mayúsculas).
- `desde` y `hasta`: fechas ISO, como `2026-12-01T09:00:00`. Sin zona horaria se toman como UTC.

Cada perfil ve una parte distinta: el supervisor ve todo; el operador, las operaciones sobre avisos, emergencias y misiones (no la administración de recursos); el jefe, las actuaciones sobre misiones de su unidad. Un registro fuera del alcance no da error: simplemente no aparece. Los registros solo se agregan; ninguna operación los modifica ni los borra (PV17).

## Errores

Todos los errores de negocio pasan por un único traductor a HTTP (`app/internal/errores_http.py`) y responden `{"detail": "<motivo>", "error": "<tipo de error>"}`.

| Código | Cuándo |
|---|---|
| 401 | credenciales incorrectas, falta el token, o la sesión venció o se cerró (la respuesta incluye `WWW-Authenticate: Bearer`) |
| 403 | el perfil no puede hacer la operación, o el recurso pertenece a otro usuario |
| 404 | el recurso no existe (un aviso ajeno también se informa como inexistente) |
| 409 | la regla de negocio no lo permite en el estado actual (aviso ya evaluado, misión incompatible, transición inválida, unidad comprometida o no apta). Si la unidad no cumple los requisitos de la misión, la respuesta agrega `motivos` con cada requisito que falta |
| 422 | datos inválidos o fuera de catálogo |
