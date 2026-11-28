# Informacion Importante
- Nuevo readme modificado
- Proyecto Ordenado
- Issues a cargo de Thomas

---

## 🌓 Estrategia de Rollout: Modo Oscuro (Dark Mode) en Dashboard

Implementación progresiva dividida en 3 tickets para entrega continua y bajo riesgo:

### 📋 Ticket 1: Variables CSS / Tema Oscuro y Lógica Raíz
- **Definición de diseño:** Variables CSS (`--bg-primary`, `--bg-surface`, `--text-primary`, etc.) en `:root` y `:root[data-theme="dark"]` en [`styles.css`](file:///c:/TDSW/Miweb/styles.css).
- **Lógica raíz:** Cambio de atributo `data-theme` en [`app.js`](file:///c:/TDSW/Miweb/app.js).
- **Feature Flag:** `dark_mode_enabled: false` (0% rollout, botón oculto).

### 📋 Ticket 2: Toggle Visible para Canary Rollout (10%)
- **Rollout Canario:** Evaluación determinista basada en el percentil del usuario (`cohortPercentile < 10%`).
- **Visibilidad:** Botón toggle visible solo para el grupo experimental del 10%.
- **Persistencia:** Deshabilitada temporalmente en esta fase (en memoria).

### 📋 Ticket 3: Persistencia y Lanzamiento Global (100% GA)
- **Persistencia:** Almacenamiento en `localStorage` (`nexus_dash_theme_preference`) o backend.
- **Rollout 100%:** Flag activado a nivel global (100%).

### 🧪 Pruebas y Validación
- **Tests unitarios:** [`test_prueba.py`](file:///c:/TDSW/Miweb/test_prueba.py) valida los 3 tickets y las funciones matemáticas existentes.
- **Linter & CI:** Cumplimiento total con `ruff` y workflows de GitHub Actions intactos en [`.github/workflows/ci.yaml`](file:///c:/TDSW/Miweb/.github/workflows/ci.yaml).

---

## 💳 Pagos Express: liberación segura

La funcionalidad `pagos-express-v1` está implementada como una simulación
observable y comienza con rollout `0%`. No realiza cargos reales a un proveedor
de pagos.

### Endpoints

```text
GET  /api/flags/pagos-express-v1?userId=<usuario>
POST /api/payments/express/checkout
GET  /api/metrics/payments-express
```

Ejemplo de checkout:

```json
{
  "user_id": "internal_reviewer",
  "amount": "10000"
}
```

El checkout responde `403` mientras el usuario no pertenezca a la audiencia
habilitada. El rollout local se controla con un porcentaje entero:

```python
toggle_service.set_local_override("pagos-express-v1", 5)
```

El mismo usuario siempre recibe la misma decisión dentro de un porcentaje.
ConfigCat puede administrar el valor del flag; en local o CI se utiliza el
fallback seguro apagado. Las métricas actuales son contadores en memoria para
la práctica y deben reemplazarse por un sistema persistente antes de operar
pagos reales.

### Configuración del rollout en ConfigCat

La variable `CONFIGCAT_SDK_KEY` ya está configurada localmente en `.env`.
No se debe copiar su valor al repositorio, a Miro, a un issue o a una captura
de pantalla. En Render debe configurarse como secret environment variable.

En ConfigCat:

1. Abrir el proyecto y seleccionar el entorno que utiliza Render.
2. Crear un setting de tipo **Number** con la clave exacta
   `pagos-express-v1`.
3. Establecer el valor por defecto en `0`.
4. Publicar la configuración.
5. Crear las reglas de targeting en este orden:

   - **Usuarios internos:** condición `Identifier is one of`
     `internal_reviewer` y los usuarios de prueba autorizados; valor `100`.
   - **Canary:** para el resto de usuarios, activar el porcentaje de
     distribución al `5%`; valor `5`.
   - **Ampliación:** después de la observación aprobada, cambiar la
     distribución al `20%`; valor `20`.
   - **General Availability:** después de dos observaciones sanas, cambiar
     la distribución al `100%`; valor `100`.

6. En cada cambio, guardar y publicar una nueva versión de la configuración.
7. Registrar en el tablero de liberación: versión publicada, hora, porcentaje,
   owner, métricas observadas y decisión.

La secuencia operativa es:

| Fase | Regla en ConfigCat | Valor |
| --- | --- | ---: |
| Inicial | Sin targeting para usuarios finales | `0` |
| Usuarios internos | Identificador incluido en la lista interna | `100` |
| Canary | Porcentaje de usuarios | `5` |
| Ampliación | Porcentaje de usuarios | `20` |
| General Availability | Porcentaje de usuarios | `100` |

No se debe activar el `20%` si todavía no están disponibles la conversión,
los errores de pago, el health check y el procedimiento de rollback. Para
volver a una situación segura, publicar nuevamente el valor `0` o el
porcentaje anterior.

### Verificación posterior a cada publicación

Consultar el endpoint para un usuario interno y otro fuera de la audiencia:

```powershell
Invoke-RestMethod "http://localhost:8080/api/flags/pagos-express-v1?userId=internal_reviewer"
Invoke-RestMethod "http://localhost:8080/api/flags/pagos-express-v1?userId=external_test_user"
```

La respuesta debe incluir `flag`, `enabled`, `user_id`, `rollout_percentage` y
`source`. En producción, `source` debe indicar `configcat`; si indica
`fallback_local`, se debe detener el rollout y corregir la configuración del
SDK antes de continuar.

## Taller 4: JWT + RBAC en FastAPI

El laboratorio está implementado en [`fastapi_auth.py`](./fastapi_auth.py).
Incluye:

- `POST /auth/login` con OAuth2 Password Flow.
- `POST /auth/register` para registrar usuarios con rol `user`.
- Tokens JWT firmados con HS256 y expiración única de 60 minutos.
- Hashing y verificación de contraseñas con bcrypt.
- `GET /auth/me` para identificar al usuario autenticado.
- Roles `user`, `admin` y `superadmin`, con jerarquía de permisos.
- `POST /user/orders` para crear órdenes asociadas al usuario autenticado.
- `GET /user/orders` para consultar únicamente las órdenes propias.
- `GET /admin/orders` para consultar las órdenes de todos los usuarios.
- `GET /superadmin/orders` y `DELETE /superadmin/orders/{order_id}` para
  operaciones de superadministrador.
- Respuestas `401 Unauthorized` para credenciales o tokens inválidos y
  `403 Forbidden` cuando el rol no alcanza el permiso requerido.

### Ejecutar el laboratorio

```powershell
python -m pip install -r requirements.txt
$env:SECRET_KEY = "reemplazar-por-un-secreto-seguro"
uvicorn fastapi_auth:app --reload
```

Para usar PostgreSQL de Aiven, configurar la URL completa (incluyendo usuario,
contraseña, host, puerto, base de datos y `sslmode=require`) sin subirla al
repositorio:

```powershell
$env:DATABASE_URL = "postgresql://usuario:contraseña@host:puerto/defaultdb?sslmode=require"
$env:AUTH_USER_EMAIL = "user@example.com"
$env:AUTH_USER_PASSWORD = "definir-una-clave-segura"
$env:AUTH_ADMIN_EMAIL = "admin@example.com"
$env:AUTH_ADMIN_PASSWORD = "definir-otra-clave-segura"
uvicorn fastapi_auth:app --reload
```

Al iniciar con `DATABASE_URL`, la aplicación crea la tabla `auth_users` en
Aiven y siembra las cuentas configuradas mediante esas variables. Las
contraseñas se guardan únicamente como hashes bcrypt. Si `DATABASE_URL` no
está definida, se utiliza la base de datos en memoria del laboratorio.

La base de usuarios local se carga con estas cuentas:

- `user@example.com` / `UserPass123!` (rol `user`)
- `admin@example.com` / `AdminPass123!` (rol `admin`)

Las órdenes se leen y escriben en la tabla `public.orders` de PostgreSQL/Aiven;
ya no se devuelven órdenes de ejemplo en memoria. Si `DATABASE_URL` no está
configurada, los endpoints de órdenes responden `503` en vez de mostrar datos
falsos.

Para registrar un usuario localmente:

```powershell
Invoke-RestMethod `
  -Uri "http://localhost:8080/auth/register" `
  -Method Post `
  -ContentType "application/json" `
  -Body '{"email":"nuevo@example.com","password":"NuevaPass123!"}'
```

### Ejecutar con Docker Compose y PostgreSQL local

Docker Compose incluye ahora un PostgreSQL local persistente. La base se crea
en el volumen `postgres_data`, la tabla `public.orders` se inicializa desde
`docker/postgres/init.sql` y FastAPI se conecta al servicio interno `db`.
Define `SECRET_KEY` y las variables `AUTH_*` en el entorno o en un archivo
`.env` local no versionado. `DATABASE_URL` de Aiven ya no es necesaria para
este modo local.

```powershell
docker compose build
docker compose up
```

El contenedor ejecuta `fastapi_auth:app` con Gunicorn y workers Uvicorn en el
puerto 8080. PostgreSQL queda disponible en `localhost:5432` para
herramientas locales; dentro de Compose, el host de conexión es `db`.

Para borrar también los datos locales y recrear la base desde cero:

```powershell
docker compose down -v
docker compose up --build
```

Las pruebas se ejecutan con:

```powershell
python -m pytest -q test_fastapi_auth.py
```

### Laboratorio visual local

El dashboard incluye la sección **Pagos Express** para consultar el flag,
probar el checkout simulado y ver las métricas de la sesión. Para habilitar
los botones de `OFF`, `5%`, `20%` y `100%` únicamente en local:

```env
ENABLE_LOCAL_FLAG_CONTROLS=true
```

Después de cambiar `.env`, reiniciar el servidor y abrir
`http://localhost:8080`. En Render esta variable debe permanecer ausente o en
`false`; el rollout real se controla exclusivamente desde ConfigCat.

El botón **Probar Pagos Express** nunca realiza cargos reales. Si el usuario
no pertenece a la audiencia activa, la interfaz muestra `feature_disabled`
con HTTP `403`. El panel de métricas muestra contadores en memoria y sirve
para la simulación del taller.

## Taller 5: verificación visual en FastAPI

El servicio `orders-service` expone una consola visual para comprobar el
Rate Limiter, el Circuit Breaker y el Retry with Backoff:

```powershell
cd C:\TDSW\Miweb\orders-service
python -m uvicorn main:app --host 127.0.0.1 --port 8090
```

Abrir `http://127.0.0.1:8090/demo`. La pantalla comprueba `GET /healthz`,
permite ejecutar la llamada protegida a `GET /api/catalog`, muestra la
transición del circuito a `OPEN` después de cinco fallos y puede enviar 101
solicitudes para observar el `429` y `Retry-After: 60`.

La integración en FastAPI se realiza registrando el middleware antes de las
rutas:

```python
app = FastAPI(title="Orders Service - Taller 5")
app.middleware("http")(rate_limit_middleware)
```

El circuito y el retry se aplican dentro de `/api/catalog`; `httpx` usa un
timeout de 5 segundos, y `retry_with_backoff` espera 1 segundo entre cada uno
de sus tres intentos. `/api/catalog` devuelve los milisegundos de cada intento
y el tiempo total cuando el servicio no está disponible. Para validar el código:

```powershell
cd C:\TDSW\Miweb
python -m pytest -q orders-service/test_middleware.py
python -m ruff check orders-service
```


---

## 🤖 Taller 6 / Lab 12: Integración de la API de OpenAI en Coworking

Implementación del servicio inteligente de coworking con OpenAI (`gpt-4o-mini`), ejecución asíncrona mediante `AsyncOpenAI`, validación de lógica de negocio y endpoints RESTful con FastAPI:

### 🚀 Funciones Implementadas
1. **`recommend_space()`**: Recomendación de espacios con respuestas estructuradas en formato JSON (`recommended_space_id`, `confidence`, `reasoning`, `alternatives`, `tips`).
2. **`generate_space_description()`**: Creación de descripciones comerciales persuasivas de hasta 100 palabras (`temperature=0.7`, `max_tokens=150`).
3. **`analyze_booking_pattern()`**: Detección de horas pico, espacios subutilizados y estimación de demanda con los primeros 20 registros históricos.
4. **📅 Calendario de Espacios y Valores Adicionales**: Visualización de asignaciones mensuales, inspección de días individuales, y capacidad de crear o modificar asignaciones con valores adicionales personalizados (ej. catering, proyector, soporte técnico).

### 🧪 Ejecución de Pruebas y Validación
Para ejecutar las pruebas del taller y verificar identificadores, precios, capacidad y JSON:

```powershell
python test_ai.py
```

Para correr la suite de pruebas unitarias y de endpoints con `pytest`:

```powershell
python -m pytest tests -v
```

### ⚡ Servidor FastAPI
Para iniciar la API y consultar la documentación Swagger (`http://localhost:8000/docs`):

```powershell
python main.py
```

> [!NOTE]
> Para la guía paso a paso, diagrama de arquitectura y la verificación punto a punto de la lista de actividades del taller, consultar el archivo [`DOCUMENTACION_TALLER_6.md`](DOCUMENTACION_TALLER_6.md).
