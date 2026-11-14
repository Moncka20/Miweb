"""Autenticación JWT y autorización RBAC para el laboratorio de FastAPI."""

import os
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel
from psycopg import Connection, connect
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
    yield


app = FastAPI(title="Orders Service - JWT + RBAC", lifespan=lifespan)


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
