# HU — Finalización de Reporte con Evidencia

**Versión:** 1.0  
**Fecha:** 2026-02-22  
**Estado:** ✅ Backend implementado y probado  
**Rama:** `main` — commit `feat: finalizar reporte con evidencia`

---

## 1. Historia de Usuario

> **Como operador**, quiero marcar un reporte como **"finalizado"** con evidencia (fotos antes/después, comentarios) para cerrar el ciclo, documentar la resolución y permitir que el ciudadano reciba confirmación.

### Criterios de Aceptación

| # | Criterio | Estado Backend |
|---|---|---|
| CA-1 | Solo disponible para reportes en estado `en_ejecucion` | ✅ |
| CA-2 | Al menos 1 foto de evidencia **o** comentario ≥10 caracteres | ✅ |
| CA-3 | Cambio automático a estado `finalizado` | ✅ |
| CA-4 | Notificación al ciudadano: *"Tu reporte #XXX ha sido finalizado"* | ✅ |
| CA-5 | Registro de evidencias con timestamp por foto | ✅ |
| CA-6 | Comentario adicional opcional | ✅ |
| CA-7 | Bloqueo de cambios posteriores (solo lectura) | ✅ |

---

## 2. Arquitectura Implementada (Backend)

### 2.1 Base de Datos — Nueva tabla `evidencias_finales`

```sql
CREATE TABLE IF NOT EXISTS evidencias_finales (
    id                    SERIAL PRIMARY KEY,
    incidencia_id         INTEGER NOT NULL REFERENCES incidencias(id) ON DELETE CASCADE,
    foto_url              VARCHAR(500),           -- URL de la foto de evidencia
    comentario            TEXT,                   -- Descripción de la acción realizada
    subido_por_usuario_id INTEGER REFERENCES usuarios(id) ON DELETE SET NULL,
    timestamp             TIMESTAMP NOT NULL DEFAULT NOW(),
    created_at            TIMESTAMP DEFAULT NOW(),
    -- Constraint: al menos foto_url o comentario debe estar presente
    CONSTRAINT chk_evidencia_no_vacia CHECK (foto_url IS NOT NULL OR comentario IS NOT NULL)
);
```

**Relación:** `incidencias` 1 → N `evidencias_finales`  
Una incidencia puede tener múltiples evidencias (una fila por foto).

### 2.2 Flujo de Estado

```
emitido → recibido → validado → en_ejecucion → FINALIZADO ✅
                                                     ↑
                                          POST /finalizar
                                          (solo desde aquí)
```

Una vez en `finalizado` → **bloqueado**, no se aceptan más cambios.

### 2.3 Archivos Modificados

| Archivo | Cambio |
|---|---|
| `app/models.py` | Nuevo modelo `EvidenciaFinal` + relación en `Incidencia.evidencias` |
| `app/schemas/incidencias.py` | `FinalizarConEvidenciaRequest`, `EvidenciaFinalResponse`, `IncidenciaFinalizadaResponse` |
| `app/services/incidencia_service.py` | Método `IncidenciaService.finalizar_con_evidencia()` |
| `app/services/notificacion_service.py` | Método `NotificacionService.notificar_incidencia_finalizada()` |
| `app/routers/incidencias.py` | `POST /{id}/finalizar` + `GET /{id}/evidencias` |
| `migrations/009_evidencias_finales.sql` | Migración aplicada en Neon DB ✅ |

---

## 3. API Reference

### 3.1 `POST /api/incidencias/{id}/finalizar`

Finaliza un reporte con evidencia fotográfica y/o comentario.

**URL:** `POST /api/incidencias/{incidencia_id}/finalizar`  
**Auth:** Bearer Token (admin u operador)  
**Content-Type:** `application/json`

#### Request Body

```json
{
  "foto_urls": [
    "/fotos_incidencias/evidencia_antes_abc123.jpg",
    "/fotos_incidencias/evidencia_despues_def456.jpg"
  ],
  "comentario": "Se removió el animal muerto y se sanitizó el área con cal viva.",
  "usuario_id": 1
}
```

| Campo | Tipo | Requerido | Descripción |
|---|---|---|---|
| `foto_urls` | `string[]` | Condicional | Lista de URLs de fotos. Requerido si no hay comentario |
| `comentario` | `string` | Condicional | Texto ≥10 chars. Requerido si no hay fotos |
| `usuario_id` | `integer` | Opcional | ID del operador que finaliza |

> **Regla:** Se requiere `foto_urls` con al menos 1 elemento **O** `comentario` con ≥10 caracteres. Si ambos están presentes, se guardan juntos.

#### Response 200 — Éxito

```json
{
  "incidencia_id": 135,
  "estado": "finalizado",
  "tipo": "zona_critica",
  "zona": "oriental",
  "evidencias_registradas": 2,
  "comentario_final": "Se removió el animal muerto y se sanitizó el área con cal viva.",
  "fecha_finalizacion": "2026-02-22T17:53:23.728647",
  "notificacion_ciudadano": "✅ Tu reporte #135 ha sido finalizado – gracias por tu colaboración. El problema de Zona Critica en la zona ORIENTAL ha sido atendido por el equipo municipal de EPAGAL.",
  "mensaje": "✅ Reporte #135 finalizado correctamente. 2 evidencia(s) registrada(s). No se permiten cambios posteriores."
}
```

#### Errores Posibles

| Código | Causa |
|---|---|
| `400` | Estado diferente a `en_ejecucion` |
| `400` | Sin fotos ni comentario |
| `400` | Ya finalizado — bloqueo de solo lectura |
| `404` | Incidencia no encontrada |
| `422` | Body inválido (validación Pydantic) |

---

### 3.2 `GET /api/incidencias/{id}/evidencias`

Lista todas las evidencias registradas al finalizar una incidencia.

**URL:** `GET /api/incidencias/{incidencia_id}/evidencias`  
**Auth:** Bearer Token  
**Content-Type:** `application/json`

#### Response 200

```json
[
  {
    "id": 1,
    "incidencia_id": 135,
    "foto_url": "/fotos_incidencias/evidencia_antes_abc123.jpg",
    "comentario": "Se removió el animal muerto y se sanitizó el área.",
    "subido_por_usuario_id": 1,
    "timestamp": "2026-02-22T17:53:23.728647",
    "created_at": "2026-02-22T17:53:23.728647"
  },
  {
    "id": 2,
    "incidencia_id": 135,
    "foto_url": "/fotos_incidencias/evidencia_despues_def456.jpg",
    "comentario": null,
    "subido_por_usuario_id": 1,
    "timestamp": "2026-02-22T17:53:23.728647",
    "created_at": "2026-02-22T17:53:23.728647"
  }
]
```

---

### 3.3 `POST /api/incidencias/foto`

Sube una foto al servidor y retorna la URL para usar en `foto_urls`.

**URL:** `POST /api/incidencias/foto`  
**Content-Type:** `multipart/form-data`  
**Campo:** `file` (imagen JPEG, PNG o WEBP, máx 5 MB)

#### Response 201

```json
{
  "foto_url": "/fotos_incidencias/a1b2c3d4e5f6.jpg",
  "nombre_archivo": "a1b2c3d4e5f6.jpg",
  "tamanio_bytes": 204800,
  "tipo_contenido": "image/jpeg",
  "mensaje": "Foto subida correctamente. Use 'foto_url' al registrar la incidencia."
}
```

---

## 4. Flujo Completo para el Frontend

### 4.1 Flujo Recomendado — Con Cámara

```
Operador abre pantalla del reporte
        ↓
  Verificar estado == "en_ejecucion"
  (si no → mostrar mensaje de bloqueo)
        ↓
  [Opcional] Tomar foto "antes" con cámara
        ↓
  POST /api/incidencias/foto  (multipart)
  ← Recibe: foto_url_antes
        ↓
  Operador realiza la tarea de campo
        ↓
  [Opcional] Tomar foto "después" con cámara
        ↓
  POST /api/incidencias/foto  (multipart)
  ← Recibe: foto_url_despues
        ↓
  Operador escribe comentario
        ↓
  POST /api/incidencias/{id}/finalizar
  Body: { foto_urls: [...], comentario: "...", usuario_id: X }
        ↓
  ← Response: { estado: "finalizado", mensaje: "...", notificacion_ciudadano: "..." }
        ↓
  Mostrar pantalla de éxito con notificación al ciudadano
  Deshabilitar todos los botones de edición
```

### 4.2 Flujo Alternativo — Solo Comentario (sin foto)

```
POST /api/incidencias/{id}/finalizar
Body: {
  "comentario": "No aplica evidencia fotográfica. Se atendió el área.",
  "usuario_id": 1
}
```

---

## 5. Guía de Implementación Frontend

### 5.1 Pantalla: Detalle de Incidencia

**Mostrar cuando `estado === "en_ejecucion"`:**
- Botón principal: **"Finalizar con Evidencia"**
- El botón NO debe aparecer en otros estados

**Mostrar cuando `estado === "finalizado"`:**
- Badge verde: `✅ FINALIZADO`
- Sección de evidencias (fotos + comentario)
- Texto: *"Este reporte está cerrado. No se permiten cambios."*
- Todos los campos en **modo solo lectura**

### 5.2 Pantalla: Formulario de Finalización

```
┌─────────────────────────────────────────┐
│  Finalizar Reporte #135                 │
│─────────────────────────────────────────│
│  📷 Fotos de Evidencia                  │
│  ┌──────┐ ┌──────┐ ┌──────┐            │
│  │ Foto │ │ Foto │ │  +   │            │
│  │antes │ │después│ │Agregar│           │
│  └──────┘ └──────┘ └──────┘            │
│  (Al menos 1 foto recomendada)          │
│─────────────────────────────────────────│
│  📝 Comentario de Cierre                │
│  ┌───────────────────────────────────┐  │
│  │ Describa la acción realizada...   │  │
│  │ (mínimo 10 caracteres)            │  │
│  └───────────────────────────────────┘  │
│─────────────────────────────────────────│
│  ⚠️ Una vez finalizado no se pueden     │
│     hacer cambios adicionales.          │
│─────────────────────────────────────────│
│  [Cancelar]        [✅ Finalizar Reporte]│
└─────────────────────────────────────────┘
```

### 5.3 Pantalla: Evidencias Guardadas

```
┌─────────────────────────────────────────┐
│  Evidencias del Reporte #135            │
│  Finalizado: 22/02/2026 17:53           │
│─────────────────────────────────────────│
│  📷 Foto 1 — 22/02/2026 17:53:23       │
│  ┌─────────────────────────────────┐   │
│  │  [imagen: evidencia_antes.jpg]  │   │
│  └─────────────────────────────────┘   │
│  💬 "Se removió el animal muerto..."   │
│─────────────────────────────────────────│
│  📷 Foto 2 — 22/02/2026 17:53:23       │
│  ┌─────────────────────────────────┐   │
│  │  [imagen: evidencia_después.jpg]│   │
│  └─────────────────────────────────┘   │
└─────────────────────────────────────────┘
```

### 5.4 Validaciones en el Frontend

```javascript
// Antes de llamar al endpoint
function validarFormulario(fotoUrls, comentario) {
  const tieneFotos = fotoUrls && fotoUrls.length > 0;
  const tieneComentario = comentario && comentario.trim().length >= 10;
  
  if (!tieneFotos && !tieneComentario) {
    return "Se requiere al menos una foto o un comentario (mínimo 10 caracteres)";
  }
  return null; // válido
}

// Bloquear si ya está finalizado
function puedeEditar(incidencia) {
  return incidencia.estado === "en_ejecucion";
}
```

### 5.5 Llamadas a la API (ejemplo JavaScript)

```javascript
// 1. Subir foto antes de finalizar
async function subirFoto(file) {
  const formData = new FormData();
  formData.append("file", file);
  const res = await fetch("/api/incidencias/foto", {
    method: "POST",
    body: formData,
    headers: { Authorization: `Bearer ${token}` }
  });
  const data = await res.json();
  return data.foto_url; // "/fotos_incidencias/abc123.jpg"
}

// 2. Finalizar el reporte
async function finalizarReporte(incidenciaId, fotoUrls, comentario, usuarioId) {
  const res = await fetch(`/api/incidencias/${incidenciaId}/finalizar`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`
    },
    body: JSON.stringify({
      foto_urls: fotoUrls,   // array de URLs o null
      comentario: comentario, // string o null
      usuario_id: usuarioId
    })
  });

  if (res.status === 400) {
    const err = await res.json();
    throw new Error(err.detail); // mostrar al usuario
  }
  return await res.json();
}

// 3. Obtener evidencias guardadas
async function obtenerEvidencias(incidenciaId) {
  const res = await fetch(`/api/incidencias/${incidenciaId}/evidencias`, {
    headers: { Authorization: `Bearer ${token}` }
  });
  return await res.json(); // array de EvidenciaFinalResponse
}
```

---

## 6. Mensajes de Notificación al Ciudadano

El backend genera automáticamente el mensaje. El frontend puede mostrarlo como confirmación:

```
✅ Tu reporte #135 ha sido finalizado – gracias por tu colaboración.
El problema de Zona Critica en la zona ORIENTAL ha sido atendido
por el equipo municipal de EPAGAL.
```

**Canal de entrega (futuro):** Push notification vía Firebase / SMS vía Twilio  
**Canal actual:** Log del servidor + campo `notificacion_ciudadano` en el response.

---

## 7. Pruebas Realizadas

| Test | Escenario | Resultado |
|---|---|---|
| T-1 | Finalizar con 2 fotos + comentario | ✅ `200 OK`, 2 evidencias |
| T-2 | Finalizar la misma incidencia por segunda vez | ✅ `400` "ya fue finalizada" |
| T-3 | Finalizar sin fotos ni comentario | ✅ `400` "se requiere al menos..." |
| T-4 | Finalizar con solo comentario (sin fotos) | ✅ `200 OK`, 1 evidencia |
| T-5 | GET evidencias de incidencia finalizada | ✅ `200 OK`, lista con timestamps |

---

## 8. Notas para el Equipo Frontend

1. **Subida de fotos en dos pasos:** Primero `POST /foto` por cada imagen → obtener URL → luego `POST /finalizar` con el array de URLs.
2. **El campo `foto_urls` es un array**, no una sola string.
3. **El bloqueo es del backend:** Aunque el frontend deshabilite el botón, el backend rechaza cualquier intento sobre una incidencia ya finalizada.
4. **Estado de la incidencia:** Consultarlo antes de mostrar el formulario con `GET /api/incidencias/{id}`.
5. **Imágenes servidas:** Las fotos subidas están disponibles en `http://servidor/fotos_incidencias/{nombre}` vía el servidor estático de FastAPI.
