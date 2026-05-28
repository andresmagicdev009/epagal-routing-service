# EPAGAL Backend — Sistema de Gestión de Incidencias

API REST para la gestión de reportes ciudadanos de residuos, rutas de recolección optimizadas y tracking GPS en tiempo real. Desarrollado para la Empresa Pública de Agua y Gestión Ambiental de Latacunga (EPAGAL).

**Stack:** FastAPI · PostgreSQL + PostGIS · OSRM · Docker · Render

---

## Tabla de Contenidos

- [Arquitectura](#arquitectura)
- [Requisitos](#requisitos)
- [Instalación y Ejecución](#instalación-y-ejecución)
- [Variables de Entorno](#variables-de-entorno)
- [Módulos y Endpoints](#módulos-y-endpoints)
- [Flujo de Estados](#flujo-de-estados)
- [Algoritmos Clave](#algoritmos-clave)
- [Autenticación](#autenticación)
- [CI/CD y DevSecOps](#cicd-y-devsecops)
- [Testing](#testing)

---

## Arquitectura

```
app/
├── main.py              # FastAPI app, middlewares, lifecycle
├── database.py          # SQLAlchemy + Neon PostgreSQL
├── models.py            # Modelos ORM (PostGIS habilitado)
├── routers/             # Endpoints por dominio
│   ├── auth.py          # JWT login/logout
│   ├── incidencias.py   # Reportes ciudadanos
│   ├── rutas.py         # Rutas optimizadas + navegación
│   ├── conductores.py   # Gestión de conductores
│   ├── tracking.py      # GPS en tiempo real (WebSocket)
│   ├── geofencing.py    # Validación de zonas geográficas
│   ├── horarios.py      # Horarios de recolección por sector
│   ├── operadores.py    # Gestión de operadores municipales
│   ├── notifications.py # Notificaciones a ciudadanos
│   ├── reports.py       # Reportes y estadísticas
│   └── tasks.py         # Tareas asíncronas
└── services/            # Lógica de negocio
    ├── incidencia_service.py   # Validación, estados, evidencias
    ├── ruta_service.py         # DBSCAN + OR-Tools + OSRM
    ├── conductor_service.py    # Asignaciones, disponibilidad
    ├── geofencing_service.py   # Validación GPS por zonas
    ├── notificacion_service.py # Envío de notificaciones
    ├── auth_service.py         # Hashing, JWT
    └── scheduler_service.py    # APScheduler periódico
```

La ciudad se divide en dos zonas operativas: **oriental** y **occidental**. Cada zona tiene su propio ciclo de incidencias, rutas y conductores asignados.

---

## Requisitos

- Python 3.11+
- PostgreSQL con extensión PostGIS
- OSRM running en `http://localhost:5000` (o configurar `OSRM_URL`)
- Docker y Docker Compose (opcional, recomendado)

---

## Instalación y Ejecución

### Con Docker (recomendado)

```bash
# Copiar y editar variables de entorno
cp .env.example .env

# Levantar todos los servicios
docker-compose up -d

# Ver logs
docker-compose logs -f backend
```

El backend queda disponible en `http://localhost:9000`.

### Sin Docker (desarrollo local)

```bash
# Crear y activar entorno virtual
python -m venv venv
venv\Scripts\activate        # Windows
source venv/bin/activate     # Linux/macOS

# Instalar dependencias
pip install -r requirements.txt

# Ejecutar migraciones
alembic upgrade head

# Levantar servidor
uvicorn app.main:app --reload --port 8081
```

---

## Variables de Entorno

| Variable | Descripción | Requerido |
|----------|-------------|-----------|
| `DB_URL` o `DATABASE_URL` | URL de conexión PostgreSQL | Sí |
| `JWT_SECRET` | Clave secreta para firmar tokens JWT | Sí |
| `OSRM_URL` | URL del servicio OSRM | No (default: `http://osrm:5000`) |
| `RABBITMQ_URL` | URL de RabbitMQ para mensajería | No |
| `PORT` | Puerto del servidor | No (default: `8081`) |
| `ENVIRONMENT` | `development` / `production` | No (default: `development`) |

---

## Módulos y Endpoints

### Documentación interactiva

- Swagger UI: `GET /docs`
- ReDoc: `GET /redoc`
- Dashboard web: `GET /dashboard/`

---

### Autenticación — `/api/auth`

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| `POST` | `/api/auth/login` | Login con usuario y contraseña. Retorna JWT (8h). Rate limit: 5/min |
| `POST` | `/api/auth/login/form` | Login OAuth2 (compatible con Swagger UI) |
| `GET` | `/api/auth/me` | Datos del usuario autenticado actual |
| `POST` | `/api/auth/logout` | Cierre de sesión (eliminar token en el cliente) |
| `GET` | `/api/auth/verify-token` | Verificar validez del token JWT |

**Usuarios de prueba:**

| Usuario | Contraseña | Rol |
|---------|-----------|-----|
| `admin` | `admin123` | Administrador |
| `conductor1` | `conductor123` | Conductor — Zona Oriental |
| `conductor2` | `conductor123` | Conductor — Zona Occidental |

---

### Incidencias — `/api/incidencias`

Gestión del ciclo de vida completo de reportes ciudadanos de residuos.

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| `GET` | `/api/incidencias/` | Listar incidencias (filtros: `estado`, `zona`, `skip`, `limit`) |
| `POST` | `/api/incidencias/` | Crear incidencia. Auto-detecta zona por coordenadas GPS y asigna gravedad según tipo |
| `GET` | `/api/incidencias/stats` | Estadísticas por estado, zona y tipo |
| `GET` | `/api/incidencias/umbrales` | Gravedad acumulada por zona vs. umbral configurado |
| `GET` | `/api/incidencias/{id}` | Obtener incidencia por ID |
| `PATCH` | `/api/incidencias/{id}` | Actualizar campos de una incidencia |
| `DELETE` | `/api/incidencias/{id}` | Eliminar incidencia |
| `POST` | `/api/incidencias/{id}/validate` | Validar incidencia (recibido → validado). Si se supera el umbral de gravedad, genera ruta automáticamente |
| `POST` | `/api/incidencias/{id}/finalizar` | Finalizar con evidencia fotográfica. Requiere foto o comentario ≥10 chars. Notifica al ciudadano |
| `GET` | `/api/incidencias/{id}/evidencias` | Listar evidencias fotográficas de una incidencia finalizada |
| `POST` | `/api/incidencias/foto` | Subir foto (JPEG/PNG/WEBP, máx. 5 MB). Retorna URL para usar en `foto_url` |

**Tipos de incidencia y gravedad:**

| Tipo | Gravedad | Tiempo estimado respuesta |
|------|----------|--------------------------|
| `acopio` | 1 | 24 horas |
| `zona_critica` | 3 | 4 horas |
| `animal_muerto` | 5 | 8 horas |

**Detección automática de zona:** la zona (oriental/occidental) se determina según las coordenadas GPS enviadas al crear la incidencia.

---

### Rutas — `/api/rutas`

Generación, asignación y navegación de rutas optimizadas de recolección.

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| `POST` | `/api/rutas/generar/{zona}` | Generar ruta manualmente para una zona (`oriental`/`occidental`) |
| `POST` | `/api/rutas/trigger-agrupacion` | Ejecutar agrupación DBSCAN manual para ambas zonas |
| `GET` | `/api/rutas/scheduler/estado` | Estado del scheduler periódico de agrupación |
| `POST` | `/api/rutas/scheduler/reprogramar` | Cambiar intervalo del scheduler (1–1440 minutos) |
| `GET` | `/api/rutas/{id}` | Obtener ruta con puntos y polyline (Google Maps format) |
| `GET` | `/api/rutas/{id}/detalles` | Detalles completos: ruta + incidencias + puntos |
| `GET` | `/api/rutas/{id}/navegacion` | Estado de navegación en tiempo real: siguiente punto, progreso, incidencias completadas |
| `GET` | `/api/rutas/{id}/direcciones` | Instrucciones turn-by-turn desde GPS actual hasta punto destino (OSRM) |
| `POST` | `/api/rutas/{id}/incidencia/{inc_id}/completar` | Marcar incidencia como completada durante la ruta |
| `PATCH` | `/api/rutas/{id}/estado` | Actualizar estado de ruta (`planeada`/`asignada`/`en_ejecucion`/`completada`) |
| `GET` | `/api/rutas/zona/{zona}` | Listar rutas de una zona con asignaciones |
| `GET` | `/api/rutas/historial/estado` | Historial filtrado por estado y zona (paginado) |
| `GET` | `/api/rutas/calendario/activas` | Rutas agrupadas por fecha para vista calendario en app móvil |

**Estructura de una ruta:** `depósito → [incidencias ordenadas] → botadero`. Cada punto incluye llegada estimada, tiempo de servicio y carga acumulada.

---

### Conductores — `/api/conductores`

Gestión de conductores y sus asignaciones a rutas.

| Método | Endpoint | Acceso | Descripción |
|--------|----------|--------|-------------|
| `POST` | `/api/conductores/` | Admin | Registrar conductor (crea usuario automáticamente) |
| `GET` | `/api/conductores/` | Auth | Listar conductores (filtros: `estado`, `zona`) |
| `GET` | `/api/conductores/disponibles` | Auth | Conductores disponibles para asignación |
| `GET` | `/api/conductores/{id}` | Auth | Datos de un conductor |
| `PATCH` | `/api/conductores/{id}` | Admin | Actualizar datos del conductor |
| `GET` | `/api/conductores/mis-rutas/actual` | Conductor | Ruta actualmente en ejecución |
| `GET` | `/api/conductores/mis-rutas/todas` | Conductor | Historial completo de rutas con estadísticas |
| `POST` | `/api/conductores/iniciar-ruta` | Conductor | Iniciar una ruta asignada |
| `POST` | `/api/conductores/finalizar-ruta` | Conductor | Finalizar ruta en ejecución |
| `GET` | `/api/conductores/me/estadisticas` | Conductor | Stats propias: rutas completadas, incidencias atendidas, tiempo promedio |
| `GET` | `/api/conductores/{id}/rutas/activas` | Auth | Rutas activas de un conductor específico |
| `POST` | `/api/conductores/asignaciones/` | Admin | Asignar conductor a ruta |
| `GET` | `/api/conductores/asignaciones/` | Admin | Listar todas las asignaciones |
| `GET` | `/api/conductores/asignaciones/ruta/{id}` | Auth | Asignaciones de una ruta |
| `GET` | `/api/conductores/asignaciones/conductor/{id}` | Auth | Asignaciones de un conductor |

**Estados del conductor:** `disponible` → `ocupado` → `disponible`

---

### Tracking GPS — `/api/tracking`

Transmisión y consulta de posiciones GPS de los camiones recolectores en tiempo real.

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| `POST` | `/api/tracking/update` | Enviar actualización de posición GPS (lat, lon, velocidad) |
| `GET` | `/api/tracking/activos` | Listar todos los camiones con tracking activo |
| `GET` | `/api/tracking/ejecucion/{id}` | Última posición de una ejecución específica |
| `WebSocket` | `/api/tracking/ws/{ejecucion_id}` | Stream en tiempo real de posiciones para una ejecución |

El WebSocket transmite actualizaciones a todos los clientes suscritos a una ejecución en tiempo real.

---

### Geofencing — `/api/geofencing`

Validación de posiciones GPS dentro de zonas geográficas configurables.

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| `POST` | `/api/geofencing/validar` | Validar si una posición GPS está dentro de la zona asignada |
| `GET` | `/api/geofencing/alertas` | Listar alertas de salida de zona (filtros: conductor, tipo, estado) |
| `PATCH` | `/api/geofencing/alertas/{id}` | Actualizar estado de alerta |
| `GET` | `/api/geofencing/config` | Obtener configuración de zonas |
| `PATCH` | `/api/geofencing/config/{id}` | Actualizar configuración de zona |
| `GET` | `/api/geofencing/estadisticas` | Estadísticas de cumplimiento por conductor |
| `GET` | `/api/geofencing/reporte-mensual` | Reporte de seguridad mensual |
| `WebSocket` | `/api/geofencing/ws/alertas` | Notificaciones en tiempo real de violaciones de geofence |

**Tipos de alerta:** `fuera_zona`, `velocidad_excesiva`, `parada_no_autorizada`
**Severidad:** `baja`, `media`, `alta`, `critica`

---

### Horarios — `/api/horarios`

Gestión de horarios de recolección por sectores geográficos.

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| `POST` | `/api/horarios/sectores/` | Crear sector con polígono geoespacial |
| `GET` | `/api/horarios/sectores/` | Listar sectores |
| `POST` | `/api/horarios/` | Crear horario para un sector (día de semana, hora, frecuencia) |
| `GET` | `/api/horarios/` | Listar horarios (filtros: sector, día, conductor) |
| `PATCH` | `/api/horarios/{id}` | Actualizar horario |
| `GET` | `/api/horarios/calendario/semana` | Vista semanal del calendario de recolección |
| `POST` | `/api/horarios/ejecuciones/iniciar` | Iniciar ejecución de horario con GPS |
| `POST` | `/api/horarios/ejecuciones/{id}/finalizar` | Finalizar ejecución con reporte |
| `POST` | `/api/horarios/ejecuciones/{id}/tracking` | Registrar punto GPS durante ejecución |
| `POST` | `/api/horarios/suspensiones/` | Crear suspensión temporal de horario |
| `GET` | `/api/horarios/estadisticas/` | Estadísticas de cumplimiento de horarios |

---

### Operadores — `/api/operadores`

Gestión del personal operativo municipal.

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| `GET` | `/api/operadores/` | Listar operadores |
| `POST` | `/api/operadores/` | Crear operador |
| `GET` | `/api/operadores/{id}` | Obtener operador |
| `PATCH` | `/api/operadores/{id}` | Actualizar operador |
| `DELETE` | `/api/operadores/{id}` | Eliminar operador |

---

### Notificaciones — `/api/notifications`

Sistema de notificaciones a ciudadanos sobre el estado de sus reportes.

Notificaciones automáticas se envían cuando una incidencia es finalizada: `"Tu reporte #XXX ha sido finalizado"`.

---

### Reportes — `/api/reports`

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| `GET` | `/api/reports/statistics/` | Estadísticas de incidencias y rutas por rango de fechas y zona |

---

### Endpoints globales

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| `GET` | `/` | Info básica de la API y versión |
| `GET` | `/health` | Health check: estado de BD, OSRM y API |
| `GET` | `/dashboard/` | Dashboard web estático |
| `GET` | `/fotos_incidencias/{archivo}` | Servir fotos subidas por ciudadanos |

---

## Flujo de Estados

### Incidencia

```
emitido ──► recibido ──► validado ──► en_ejecucion ──► finalizado
                                  └──────────────────► rechazado
```

- **emitido**: ciudadano reporta desde la app móvil
- **recibido**: operador municipal recibe el reporte
- **validado**: operador valida la incidencia; si la gravedad acumulada de la zona supera el umbral configurado, se genera una ruta automáticamente
- **en_ejecucion**: el camión está en camino
- **finalizado**: atendido, con evidencia fotográfica registrada
- **rechazado**: incidencia descartada

### Ruta

```
planeada ──► asignada ──► en_ejecucion ──► completada
```

- **planeada**: generada por DBSCAN, sin conductor asignado
- **asignada**: conductor y camión asignados
- **en_ejecucion**: conductor inició el viaje
- **completada**: todas las incidencias atendidas

---

## Algoritmos Clave

### Agrupación automática de incidencias (DBSCAN)

El scheduler (`APScheduler`) ejecuta periódicamente el proceso de agrupación:

1. Obtiene incidencias en estado `validado` por zona
2. Aplica **DBSCAN** (scikit-learn) con distancia euclidiana para agrupar por proximidad geográfica
3. Calcula el **centroide** del grupo como punto central de referencia
4. Genera una ruta con estado `planeada` lista para asignar conductor

El intervalo es configurable en tiempo de ejecución via `POST /api/rutas/scheduler/reprogramar`.

### Optimización de rutas (OR-Tools + OSRM)

Para cada grupo de incidencias:

1. **OR-Tools** (Google) resuelve el problema de ruteo de vehículos con ventanas de tiempo (VRPTW)
2. **OSRM** calcula distancias y tiempos reales sobre la red vial
3. La ruta resultante incluye: depósito de salida → incidencias ordenadas → botadero

### Navegación turn-by-turn

`GET /api/rutas/{id}/direcciones` consume la API de OSRM con `steps=true` para obtener instrucciones granulares (gira a la izquierda, continúa recto, etc.) desde la posición GPS actual del conductor hasta el siguiente punto de la ruta. Si OSRM no está disponible, retorna distancia en línea recta como fallback.

---

## Autenticación

Todos los endpoints (excepto `/`, `/health`, y la creación pública de incidencias) requieren token JWT en el header:

```
Authorization: Bearer <token>
```

**Roles:**
- `admin`: acceso completo, gestión de conductores y asignaciones
- `conductor`: acceso a sus rutas, puede iniciar/finalizar viajes y enviar tracking GPS

**Seguridad aplicada:**
- Rate limiting global: 200 req/min por IP
- Rate limiting en login: 5 intentos/min (anti fuerza bruta)
- Security headers OWASP: `X-Content-Type-Options`, `X-Frame-Options`, `X-XSS-Protection`, `Referrer-Policy`
- CORS configurado para orígenes confiables

---

## CI/CD y DevSecOps

El pipeline en `.github/workflows/` tiene dos etapas:

**1. DevSecOps Pipeline** (debe pasar primero)
- Análisis estático de seguridad (SAST)
- Escaneo de dependencias
- Tests automáticos

**2. Deploy to Render** (se ejecuta solo si DevSecOps pasa)

```
Security Gate → Build Docker Image → Push Docker Hub → Deploy Render → Health Check
```

- Imagen Docker: `mrengineer09/epagal-backend-routing:latest`
- Plataforma: `linux/amd64`
- Deploy target: Render (free tier, región Oregon)
- URL producción: `https://epagal-backend-routing-latest.onrender.com`

Secrets requeridos en GitHub: `DOCKER_USERNAME`, `DOCKER_PASSWORD`, `RENDER_API_KEY`, `RENDER_SERVICE_ID`

---

## Testing

```bash
# Correr todos los tests
pytest

# Con cobertura
pytest --cov=app --cov-report=html

# Solo tests de un módulo
pytest tests/test_clustering.py
pytest tests/test_schemas_incidencias.py
```

El proyecto usa **pytest-bdd** para escenarios en formato Gherkin (directorio `features/`).

```bash
# Dentro de Docker
docker-compose exec backend pytest
```

**Dependencias de testing:** `pytest`, `pytest-bdd`, `pytest-asyncio`, `httpx`, `faker`, `freezegun`
