"""Autenticación JWT y autorización RBAC para el laboratorio de FastAPI."""

import os
import asyncio
import inspect
import threading
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from enum import Enum
from typing import Annotated, Any, Awaitable, Callable

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel
from psycopg import Connection, Error, connect
from psycopg.rows import dict_row

SECRET_KEY = os.getenv("SECRET_KEY", "workshop-only-change-this-secret")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60
DATABASE_URL = os.getenv("DATABASE_URL")

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


class Token(BaseModel):
    access_token: str
    token_type: str


class TokenData(BaseModel):
    email: str | None = None
    role: str | None = None


class UserInDB(BaseModel):
    email: str
    role: str
    hashed_password: str
    disabled: bool = False


class UserPublic(BaseModel):
    email: str
    role: str


class UserCreate(BaseModel):
    email: str
    password: str


class OrderCreate(BaseModel):
    space_id: int
    space_name: str
    hours: int
    price_per_hour: Decimal


class OrderPublic(BaseModel):
    order_id: int
    space_id: int
    space_name: str
    user_email: str
    hours: int
    price_per_hour: Decimal
    total_price: Decimal
    status: str


class RateLimiter:
    def __init__(self, max_requests: int = 100, window_seconds: float = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests: defaultdict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def is_allowed(self, client_ip: str) -> bool:
        now = time.monotonic()
        with self._lock:
            recent = self.requests[client_ip]
            cutoff = now - self.window_seconds
            while recent and recent[0] <= cutoff:
                recent.popleft()
            if len(recent) >= self.max_requests:
                return False
            recent.append(now)
            return True


class CircuitState(str, Enum):
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


class CircuitBreaker:
    def __init__(self, failure_threshold: int = 5, recovery_timeout: float = 60) -> None:
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.failure_count = 0
        self.last_failure_time: float | None = None
        self.state = CircuitState.CLOSED
        self._lock = threading.Lock()

    def can_execute(self) -> bool:
        with self._lock:
            if self.state is CircuitState.CLOSED:
                return True
            if self.state is CircuitState.HALF_OPEN:
                return True
            if (
                self.last_failure_time is not None
                and time.monotonic() - self.last_failure_time >= self.recovery_timeout
            ):
                self.state = CircuitState.HALF_OPEN
                return True
            return False

    def record_success(self) -> None:
        with self._lock:
            self.failure_count = 0
            self.last_failure_time = None
            self.state = CircuitState.CLOSED

    def record_failure(self) -> None:
        with self._lock:
            self.failure_count += 1
            self.last_failure_time = time.monotonic()
            if self.failure_count >= self.failure_threshold:
                self.state = CircuitState.OPEN

    def reset(self) -> None:
        with self._lock:
            self.failure_count = 0
            self.last_failure_time = None
            self.state = CircuitState.CLOSED

    def snapshot(self) -> dict[str, int | str | float]:
        with self._lock:
            return {
                "state": self.state.value,
                "failure_count": self.failure_count,
                "failure_threshold": self.failure_threshold,
                "recovery_timeout": self.recovery_timeout,
            }


rate_limiter = RateLimiter()
catalog_circuit = CircuitBreaker()


async def rate_limit_middleware(
    request: Request,
    call_next: Callable[..., Awaitable[Any]],
) -> Any:
    client_ip = request.client.host if request.client else "unknown"
    if not rate_limiter.is_allowed(client_ip):
        return JSONResponse(
            status_code=429,
            content={
                "detail": "Demasiadas solicitudes. Intenta nuevamente más tarde.",
                "retry_after": int(rate_limiter.window_seconds),
            },
            headers={"Retry-After": str(int(rate_limiter.window_seconds))},
        )
    return await call_next(request)


async def retry_with_backoff(
    operation: Callable[[], Any],
    max_attempts: int = 3,
    initial_delay: float = 1,
    attempt_timings: list[float] | None = None,
) -> Any:
    last_error: Exception | None = None
    for attempt in range(max_attempts):
        attempt_started = time.perf_counter()
        try:
            result = operation()
            if inspect.isawaitable(result):
                result = await result
            if attempt_timings is not None:
                attempt_timings.append(
                    round((time.perf_counter() - attempt_started) * 1000, 2)
                )
            return result
        except Exception as exc:
            if attempt_timings is not None:
                attempt_timings.append(
                    round((time.perf_counter() - attempt_started) * 1000, 2)
                )
            last_error = exc
            if attempt < max_attempts - 1:
                await asyncio.sleep(initial_delay)
    if last_error is None:
        raise RuntimeError("La operación no produjo un resultado")
    raise last_error


async def call_catalog(url: str) -> Any:
    if not catalog_circuit.can_execute():
        raise RuntimeError("catalog-service circuit is open")
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(url)
            response.raise_for_status()
            result = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        catalog_circuit.record_failure()
        raise RuntimeError("catalog-service is unavailable") from exc
    catalog_circuit.record_success()
    return result

def get_db_connection() -> Connection:
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL no está configurada")
    return connect(DATABASE_URL, row_factory=dict_row)


def initialize_database() -> None:
    """Create the user table and seed optional workshop users."""
    if not DATABASE_URL:
        return
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS auth_users (
                    email TEXT PRIMARY KEY,
                    role TEXT NOT NULL CHECK (role IN ('user', 'admin', 'superadmin')),
                    hashed_password TEXT NOT NULL,
                    disabled BOOLEAN NOT NULL DEFAULT FALSE
                )
                """
            )
            seed_users = [
                (
                    os.getenv("AUTH_USER_EMAIL"),
                    os.getenv("AUTH_USER_PASSWORD"),
                    "user",
                ),
                (
                    os.getenv("AUTH_ADMIN_EMAIL"),
                    os.getenv("AUTH_ADMIN_PASSWORD"),
                    "admin",
                ),
                (
                    os.getenv("AUTH_SUPERADMIN_EMAIL"),
                    os.getenv("AUTH_SUPERADMIN_PASSWORD"),
                    "superadmin",
                ),
            ]
            for email, password, role in seed_users:
                if email and password:
                    cursor.execute(
                        """
                        INSERT INTO auth_users (email, role, hashed_password)
                        VALUES (%s, %s, %s)
                        ON CONFLICT (email) DO NOTHING
                        """,
                        (email, role, get_password_hash(password)),
                    )
        connection.commit()


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Return whether a plaintext password matches a stored bcrypt hash."""
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """Hash a password with bcrypt before persistence."""
    return pwd_context.hash(password)


def get_user(email: str) -> UserInDB | None:
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL no está configurada")
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT email, role, hashed_password, disabled
                FROM auth_users
                WHERE email = %s
                """,
                (email,),
            )
            row = cursor.fetchone()
    return UserInDB(**row) if row else None


def authenticate_user(email: str, password: str) -> UserInDB | None:
    user = get_user(email)
    if user is None or user.disabled or not verify_password(
        password, user.hashed_password
    ):
        return None
    return user


def create_user(email: str, password: str) -> UserPublic:
    email = email.strip().lower()
    if "@" not in email or len(email) < 5:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Debe proporcionar un correo válido",
        )
    if len(password) < 8:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="La contraseña debe tener al menos 8 caracteres",
        )
    if get_user(email) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El usuario ya existe",
        )

    hashed_password = get_password_hash(password)
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL no está configurada")
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO auth_users (email, role, hashed_password)
                VALUES (%s, 'user', %s)
                """,
                (email, hashed_password),
            )
        connection.commit()
    return UserPublic(email=email, role="user")


def create_order(order_data: OrderCreate, user_email: str) -> OrderPublic:
    if order_data.hours <= 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Las horas deben ser mayores que cero",
        )
    if order_data.price_per_hour <= 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El precio por hora debe ser mayor que cero",
        )
    if not DATABASE_URL:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="La base de datos de órdenes no está configurada",
        )

    total_price = order_data.price_per_hour * order_data.hours
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO public.orders
                    (space_id, space_name, user_email, hours,
                     price_per_hour, total_price, status)
                VALUES (%s, %s, %s, %s, %s, %s, 'CONFIRMED')
                RETURNING order_id, space_id, space_name, user_email, hours,
                          price_per_hour, total_price, status
                """,
                (
                    order_data.space_id,
                    order_data.space_name,
                    user_email,
                    order_data.hours,
                    order_data.price_per_hour,
                    total_price,
                ),
            )
            row = cursor.fetchone()
        connection.commit()
    return OrderPublic(**row)


def get_orders(user_email: str | None = None) -> list[OrderPublic]:
    if not DATABASE_URL:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="La base de datos de órdenes no está configurada",
        )
    query = """
        SELECT order_id, space_id, space_name, user_email, hours,
               price_per_hour, total_price, status
        FROM public.orders
    """
    params: tuple[str, ...] = ()
    if user_email is not None:
        query += " WHERE user_email = %s"
        params = (user_email,)
    query += " ORDER BY order_id DESC"

    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, params)
            rows = cursor.fetchall()
    return [OrderPublic(**row) for row in rows]


def delete_order(order_id: int) -> None:
    if not DATABASE_URL:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="La base de datos de órdenes no está configurada",
        )
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "DELETE FROM public.orders WHERE order_id = %s",
                (order_id,),
            )
            if cursor.rowcount == 0:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Orden no encontrada",
                )
        connection.commit()


def create_access_token(
    data: dict[str, str],
    expires_delta: timedelta | None = None,
) -> str:
    to_encode = data.copy()
    expires = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expires})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
) -> UserInDB:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="No se pudo validar el token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email = payload.get("sub")
        role = payload.get("role")
        if not isinstance(email, str) or not isinstance(role, str):
            raise credentials_exception
        token_data = TokenData(email=email, role=role)
    except (JWTError, ValueError):
        raise credentials_exception from None

    user = get_user(token_data.email)
    if user is None or user.disabled:
        raise credentials_exception
    return user


def require_role(required_role: str):
    role_levels = {"user": 1, "admin": 2, "superadmin": 3}
    if required_role not in role_levels:
        raise ValueError(f"Rol no reconocido: {required_role}")

    async def role_checker(
        current_user: Annotated[UserInDB, Depends(get_current_user)],
    ) -> UserInDB:
        if role_levels[current_user.role] < role_levels[required_role]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Permisos insuficientes",
            )
        return current_user

    return role_checker


@asynccontextmanager
async def lifespan(_: FastAPI):
    initialize_database()
    try:
        from ai_service.spaces_db import init_spaces_table
        init_spaces_table()
    except Exception as e:
        logger.warning("Fallo al inicializar espacios de coworking en BD: %s", e)
    yield


app = FastAPI(title="Orders Service - JWT + RBAC", lifespan=lifespan)
app.middleware("http")(rate_limit_middleware)


DEMO_PAGE = """
<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Taller 5 · Consola de resiliencia</title>
  <style>
    body { margin: 0; padding: 32px 20px; background: #eef2ff; color: #172554;
      font: 16px system-ui, sans-serif; }
    main { max-width: 960px; margin: auto; }
    header, article { background: white; border: 1px solid #c7d2fe; border-radius: 16px;
      box-shadow: 0 8px 24px #312e8115; padding: 24px; }
    header { margin-bottom: 18px; } h1 { margin: 0 0 8px; }
    .muted { color: #475569; } .grid { display: grid;
      grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 16px; }
    article h2 { margin-top: 0; font-size: 18px; }
    .value { font-size: 26px; font-weight: 800; color: #047857; margin: 12px 0; }
    .warn { color: #b45309; } button { border: 0; border-radius: 10px;
      padding: 11px 16px; color: white; background: #4f46e5; cursor: pointer;
      font-weight: 700; } button:hover { background: #4338ca; }
    pre { min-height: 100px; overflow: auto; padding: 12px; background: #f8fafc;
      border-radius: 10px; color: #334155; } a { color: #4338ca; font-weight: 700; }
  </style>
</head>
<body>
<main>
  <header>
    <h1>Taller 5 · Consola de resiliencia</h1>
    <p class="muted">Rate Limiting, Circuit Breaker y Retry with Backoff en FastAPI.</p>
  </header>
  <section class="grid">
    <article>
      <h2>Servicio</h2>
      <div id="service" class="value">Comprobando...</div>
      <a href="/healthz">Ver health check</a>
    </article>
    <article>
      <h2>Circuit Breaker</h2>
      <div id="circuit" class="value">Comprobando...</div>
      <p id="failures" class="muted">Fallos: —</p>
      <button id="reset-circuit">Reiniciar Circuit Breaker</button>
    </article>
    <article>
      <h2>Catálogo protegido</h2>
      <button id="catalog">Probar /api/catalog</button>
      <pre id="result">Aún no se ha ejecutado una prueba.</pre>
    </article>
    <article>
      <h2>Rate Limiter</h2>
      <button id="rate-limit">Probar 101 solicitudes</button>
      <pre id="rate-result">La prueba usa la ventana real de 60 segundos.</pre>
    </article>
  </section>
</main>
<script>
  async function refresh() {
    const health = await fetch('/healthz');
    const status = await fetch('/api/demo/status');
    const statusData = await status.json();
    document.getElementById('service').textContent = health.ok ? 'HEALTHY' : 'ERROR';
    const circuit = document.getElementById('circuit');
    circuit.textContent = statusData.circuit.state;
    circuit.className = 'value ' + (statusData.circuit.state === 'CLOSED' ? '' : 'warn');
    document.getElementById('failures').textContent =
      `Fallos: ${statusData.circuit.failure_count} / ${statusData.circuit.failure_threshold}`;
  }
  document.getElementById('catalog').addEventListener('click', async () => {
    const result = document.getElementById('result');
    result.textContent = 'Ejecutando 3 intentos con backoff...';
    const response = await fetch('/api/catalog');
    result.textContent = JSON.stringify(await response.json(), null, 2);
    await refresh();
  });
  document.getElementById('reset-circuit').addEventListener('click', async () => {
    const response = await fetch('/api/demo/circuit/reset', { method: 'POST' });
    const data = await response.json();
    document.getElementById('result').textContent =
      JSON.stringify(data, null, 2);
    await refresh();
  });
  document.getElementById('rate-limit').addEventListener('click', async () => {
    const result = document.getElementById('rate-result');
    result.textContent = 'Enviando solicitudes...';
    const responses = await Promise.all(
      Array.from({ length: 101 }, () => fetch('/healthz'))
    );
    const blocked = responses.filter(response => response.status === 429).length;
    result.textContent = JSON.stringify({
      total_requests: responses.length,
      successful: responses.filter(response => response.ok).length,
      rate_limited: blocked,
      retry_after_seconds: blocked ? responses.find(response => response.status === 429).headers.get('Retry-After') : null
    }, null, 2);
  });
  refresh().catch(() => {
    document.getElementById('service').textContent = 'ERROR';
  });
</script>
</body>
</html>
"""


@app.get("/demo", response_class=HTMLResponse)
async def demo() -> str:
    return DEMO_PAGE


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    try:
        with get_db_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
    except Error as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Base de datos no disponible",
        ) from exc
    return {"status": "healthy", "database": "connected"}


@app.get("/health", tags=["General"])
async def health_check() -> dict[str, str]:
    return {"status": "healthy", "service": "coworking-ai", "version": "1.1.0"}


@app.get("/api/demo/status")
async def demo_status() -> dict[str, object]:
    return {"service": "fastapi-auth", "circuit": catalog_circuit.snapshot()}


@app.post("/api/demo/circuit/reset")
async def reset_demo_circuit() -> dict[str, object]:
    catalog_circuit.reset()
    return {
        "message": "Circuit Breaker reiniciado",
        "circuit": catalog_circuit.snapshot(),
    }


@app.get("/api/catalog")
async def catalog() -> Any:
    catalog_url = os.getenv("CATALOG_SERVICE_URL", "http://127.0.0.1:9999/catalog")
    attempt_timings: list[float] = []
    started = time.perf_counter()
    try:
        return await retry_with_backoff(
            lambda: call_catalog(catalog_url),
            initial_delay=1,
            attempt_timings=attempt_timings,
        )
    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail={
                "error": str(exc),
                "attempts": len(attempt_timings),
                "attempt_times_ms": attempt_timings,
                "total_time_ms": round((time.perf_counter() - started) * 1000, 2),
                "delay_between_attempts_seconds": 1,
            },
        ) from exc


@app.post("/auth/login", response_model=Token)
async def login(form_data: Annotated[OAuth2PasswordRequestForm, Depends()]):
    user = authenticate_user(form_data.username, form_data.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Correo o contraseña incorrectos",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token = create_access_token({"sub": user.email, "role": user.role})
    return {"access_token": access_token, "token_type": "bearer"}


@app.post("/auth/register", response_model=UserPublic, status_code=201)
async def register(user_data: UserCreate):
    return create_user(user_data.email, user_data.password)


@app.get("/auth/me", response_model=UserPublic)
async def read_current_user(
    current_user: Annotated[UserInDB, Depends(get_current_user)],
):
    return current_user


@app.post("/user/orders", response_model=OrderPublic, status_code=201)
async def create_user_order(
    order_data: OrderCreate,
    current_user: Annotated[UserInDB, Depends(require_role("user"))],
):
    return create_order(order_data, current_user.email)


@app.get("/user/orders", response_model=list[OrderPublic])
async def read_user_orders(
    current_user: Annotated[UserInDB, Depends(require_role("user"))],
):
    return get_orders(current_user.email)


@app.get("/orders", response_model=list[OrderPublic], include_in_schema=False)
async def read_orders_legacy(
    current_user: Annotated[UserInDB, Depends(require_role("user"))],
):
    return get_orders(current_user.email)


@app.get("/admin/orders", response_model=list[OrderPublic])
async def read_admin_orders(
    _: Annotated[UserInDB, Depends(require_role("admin"))],
):
    return get_orders()


@app.get("/superadmin/orders", response_model=list[OrderPublic])
async def read_superadmin_orders(
    _: Annotated[UserInDB, Depends(require_role("superadmin"))],
):
    return get_orders()


@app.delete("/superadmin/orders/{order_id}", status_code=204)
async def remove_order(
    order_id: int,
    _: Annotated[UserInDB, Depends(require_role("superadmin"))],
):
    delete_order(order_id)


# Integración de servicios de IA - Coworking (Taller 6 / Lab 12)
from ai_service.router import ai_router

app.include_router(ai_router)

