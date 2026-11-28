"""
Módulo de acceso y persistencia a la Base de Datos para Espacios y Calendario de Coworking.
Permite consultar, inicializar, sembrar y gestionar espacios y asignaciones con valores adicionales
en PostgreSQL con fallback seguro y reactivo en memoria.
"""

from datetime import date as dt_date
import logging
import os
from typing import Any, Dict, List, Optional
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("ai_service.spaces_db")

# Catálogo predeterminado con múltiples espacios diversos
DEFAULT_SEED_SPACES: List[Dict[str, Any]] = [
    {
        "id": "ESP001",
        "name": "Sala Ejecutiva",
        "capacity": 6,
        "price_per_hour": 40000.0,
        "wifi": True,
        "space_type": "SALA_REUNIONES",
        "description": "Sala ejecutiva con pantalla 4K, pizarra de cristal y mesa de juntas.",
        "is_available": True
    },
    {
        "id": "ESP002",
        "name": "Oficina Privada Alpha",
        "capacity": 2,
        "price_per_hour": 25000.0,
        "wifi": True,
        "space_type": "OFICINA_PRIVADA",
        "description": "Oficina privada independiente con cerradura digital y dos escritorios ergonómicos.",
        "is_available": True
    },
    {
        "id": "ESP003",
        "name": "Hot Desk Silicon Valley",
        "capacity": 1,
        "price_per_hour": 8000.0,
        "wifi": True,
        "space_type": "ESCRITORIO_FLEX",
        "description": "Puesto flexible en zona abierta con tomas de corriente y café ilimitado.",
        "is_available": True
    },
    {
        "id": "ESP004",
        "name": "Sala de Juntas Corporativa",
        "capacity": 12,
        "price_per_hour": 75000.0,
        "wifi": True,
        "space_type": "SALA_REUNIONES",
        "description": "Amplia sala de reuniones con sistema de videoconferencia Logitech y climatización.",
        "is_available": True
    },
    {
        "id": "ESP005",
        "name": "Espacio Creativo Brainstorm",
        "capacity": 8,
        "price_per_hour": 50000.0,
        "wifi": True,
        "space_type": "SALA_CREATIVA",
        "description": "Ambiente dinámico con puffs móviles, pared de pizarra completa y smart TV.",
        "is_available": True
    },
    {
        "id": "ESP006",
        "name": "Cabina Insonorizada Call Pod",
        "capacity": 1,
        "price_per_hour": 12000.0,
        "wifi": True,
        "space_type": "CABINA_LLAMADAS",
        "description": "Cabina acústica privada para videollamadas confidenciales y concentración extrema.",
        "is_available": True
    },
    {
        "id": "ESP007",
        "name": "Auditorio Innovación Tech",
        "capacity": 40,
        "price_per_hour": 180000.0,
        "wifi": True,
        "space_type": "AUDITORIO",
        "description": "Auditorio para conferencias y meetups con proyector láser y sonido profesional.",
        "is_available": True
    },
    {
        "id": "ESP008",
        "name": "Suite Corporativa Premium",
        "capacity": 15,
        "price_per_hour": 95000.0,
        "wifi": True,
        "space_type": "OFICINA_PRIVADA",
        "description": "Espacio exclusivo para equipos consolidados con sala de reuniones interna.",
        "is_available": True
    },
    {
        "id": "ESP009",
        "name": "Terraza Lounge & Networking",
        "capacity": 25,
        "price_per_hour": 110000.0,
        "wifi": True,
        "space_type": "EVENTOS",
        "description": "Área semi-descubierta con bar, iluminación ambiental y vista panorámica.",
        "is_available": True
    },
    {
        "id": "ESP010",
        "name": "Estudio Podcast & Multimedia",
        "capacity": 4,
        "price_per_hour": 45000.0,
        "wifi": True,
        "space_type": "ESTUDIO_GRABACION",
        "description": "Estudio con tratamiento acústico profesional, micrófonos Shure y consola RodeCaster.",
        "is_available": True
    }
]

# Sembrado inicial de asignaciones de calendario con valores adicionales opcionales
DEFAULT_SEED_ASSIGNMENTS: List[Dict[str, Any]] = [
    {
        "id": 1,
        "space_id": "ESP001",
        "space_name": "Sala Ejecutiva",
        "assignment_date": "2026-11-21",
        "start_time": "09:00",
        "hours": 3,
        "user_email": "gerencia@empresa.com",
        "base_price": 120000.0,
        "additional_value": 30000.0,
        "additional_value_concept": "Servicio de Café Gourmet y Proyector 4K",
        "total_price": 150000.0,
        "status": "CONFIRMADA",
        "notes": "Reunión trimestral de directivos"
    },
    {
        "id": 2,
        "space_id": "ESP005",
        "space_name": "Espacio Creativo Brainstorm",
        "assignment_date": "2026-11-21",
        "start_time": "14:00",
        "hours": 2,
        "user_email": "equipo.design@tech.io",
        "base_price": 100000.0,
        "additional_value": 15000.0,
        "additional_value_concept": "Kit de Pizarra y Marcadores Especiales",
        "total_price": 115000.0,
        "status": "CONFIRMADA",
        "notes": "Taller de diseño de producto"
    },
    {
        "id": 3,
        "space_id": "ESP002",
        "space_name": "Oficina Privada Alpha",
        "assignment_date": "2026-11-22",
        "start_time": "08:00",
        "hours": 4,
        "user_email": "consultor@finanzas.com",
        "base_price": 100000.0,
        "additional_value": 0.0,
        "additional_value_concept": "",
        "total_price": 100000.0,
        "status": "CONFIRMADA",
        "notes": "Jornada de auditoría contable"
    },
    {
        "id": 4,
        "space_id": "ESP004",
        "space_name": "Sala de Juntas Corporativa",
        "assignment_date": "2026-11-23",
        "start_time": "10:00",
        "hours": 4,
        "user_email": "junta@corporativo.com",
        "base_price": 300000.0,
        "additional_value": 60000.0,
        "additional_value_concept": "Sistema de Videoconferencia Logitech y Asistente IT",
        "total_price": 360000.0,
        "status": "CONFIRMADA",
        "notes": "Asamblea general de accionistas"
    },
    {
        "id": 5,
        "space_id": "ESP010",
        "space_name": "Estudio Podcast & Multimedia",
        "assignment_date": "2026-11-24",
        "start_time": "15:00",
        "hours": 2,
        "user_email": "creadores@podcast.co",
        "base_price": 90000.0,
        "additional_value": 25000.0,
        "additional_value_concept": "Ingeniero de Sonido y Masterización en Vivo",
        "total_price": 115000.0,
        "status": "CONFIRMADA",
        "notes": "Grabación de episodio especial temporada 2"
    },
    {
        "id": 6,
        "space_id": "ESP007",
        "space_name": "Auditorio Innovación Tech",
        "assignment_date": "2026-11-26",
        "start_time": "16:00",
        "hours": 3,
        "user_email": "comunidad@devcolombia.org",
        "base_price": 540000.0,
        "additional_value": 85000.0,
        "additional_value_concept": "Transmisión en Streaming Multi-cámara",
        "total_price": 625000.0,
        "status": "CONFIRMADA",
        "notes": "Meetup de Inteligencia Artificial y Cloud"
    },
    {
        "id": 7,
        "space_id": "ESP003",
        "space_name": "Hot Desk Silicon Valley",
        "assignment_date": "2026-11-27",
        "start_time": "09:00",
        "hours": 8,
        "user_email": "freelancer@remoto.com",
        "base_price": 64000.0,
        "additional_value": 10000.0,
        "additional_value_concept": "Pase diario para Locker de Seguridad",
        "total_price": 74000.0,
        "status": "CONFIRMADA",
        "notes": "Día completo de trabajo enfocado"
    },
    {
        "id": 8,
        "space_id": "ESP006",
        "space_name": "Cabina Insonorizada Call Pod",
        "assignment_date": "2026-11-28",
        "start_time": "11:00",
        "hours": 2,
        "user_email": "ventas@saas.com",
        "base_price": 24000.0,
        "additional_value": 0.0,
        "additional_value_concept": "",
        "total_price": 24000.0,
        "status": "CONFIRMADA",
        "notes": "Demostración de producto a cliente internacional"
    }
]

# Almacenamiento en memoria para contingencia
_MEMORY_SPACES: Dict[str, Dict[str, Any]] = {s["id"]: dict(s) for s in DEFAULT_SEED_SPACES}
_MEMORY_ASSIGNMENTS: Dict[int, Dict[str, Any]] = {a["id"]: dict(a) for a in DEFAULT_SEED_ASSIGNMENTS}
_NEXT_ASSIGNMENT_ID = max([a["id"] for a in DEFAULT_SEED_ASSIGNMENTS], default=10) + 1


def _get_db_connection():
    """Obtiene una conexión activa a PostgreSQL probando candidatos locales y remotos."""
    from psycopg import connect
    from psycopg.rows import dict_row

    candidates = []
    env_url = os.getenv("DATABASE_URL")
    if env_url:
        candidates.append(env_url)
    candidates.append("postgresql://workshop:workshop_local_password@localhost:5432/workshop")
    candidates.append("postgresql://workshop:workshop_local_password@127.0.0.1:5432/workshop")
    candidates.append("postgresql://workshop:workshop_local_password@db:5432/workshop")

    for url in candidates:
        try:
            conn = connect(url, row_factory=dict_row, connect_timeout=2)
            return conn
        except Exception:
            continue
    return None


def init_spaces_table() -> None:
    """Crea las tablas coworking_spaces y space_assignments en PostgreSQL y siembra los registros."""
    conn = _get_db_connection()
    if not conn:
        return

    try:
        with conn:
            with conn.cursor() as cur:
                # 1. Tabla de espacios
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS public.coworking_spaces (
                        id VARCHAR(50) PRIMARY KEY,
                        name VARCHAR(255) NOT NULL,
                        capacity INTEGER NOT NULL CHECK (capacity > 0),
                        price_per_hour NUMERIC(12, 2) NOT NULL CHECK (price_per_hour >= 0),
                        wifi BOOLEAN NOT NULL DEFAULT TRUE,
                        space_type VARCHAR(100) NOT NULL DEFAULT 'OFICINA',
                        description TEXT,
                        is_available BOOLEAN NOT NULL DEFAULT TRUE,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    );
                    """
                )
                for s in DEFAULT_SEED_SPACES:
                    cur.execute(
                        """
                        INSERT INTO public.coworking_spaces
                            (id, name, capacity, price_per_hour, wifi, space_type, description, is_available)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (id) DO NOTHING;
                        """,
                        (
                            s["id"],
                            s["name"],
                            s["capacity"],
                            s["price_per_hour"],
                            s["wifi"],
                            s["space_type"],
                            s["description"],
                            s["is_available"]
                        )
                    )

                # 2. Tabla de asignaciones y reservas con valores adicionales
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS public.space_assignments (
                        id BIGSERIAL PRIMARY KEY,
                        space_id VARCHAR(50) NOT NULL REFERENCES public.coworking_spaces(id) ON DELETE CASCADE,
                        space_name VARCHAR(255) NOT NULL,
                        assignment_date DATE NOT NULL,
                        start_time VARCHAR(10) NOT NULL DEFAULT '09:00',
                        hours INTEGER NOT NULL CHECK (hours > 0),
                        user_email VARCHAR(255) NOT NULL DEFAULT 'usuario@coworking.com',
                        base_price NUMERIC(12, 2) NOT NULL DEFAULT 0.0,
                        additional_value NUMERIC(12, 2) NOT NULL DEFAULT 0.0,
                        additional_value_concept TEXT DEFAULT '',
                        total_price NUMERIC(12, 2) NOT NULL DEFAULT 0.0,
                        status VARCHAR(50) NOT NULL DEFAULT 'CONFIRMADA',
                        notes TEXT DEFAULT '',
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    );
                    """
                )
                for a in DEFAULT_SEED_ASSIGNMENTS:
                    cur.execute(
                        """
                        INSERT INTO public.space_assignments 
                            (id, space_id, space_name, assignment_date, start_time, hours, user_email, base_price, additional_value, additional_value_concept, total_price, status, notes)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (id) DO NOTHING;
                        """,
                        (
                            a["id"],
                            a["space_id"],
                            a["space_name"],
                            a["assignment_date"],
                            a["start_time"],
                            a["hours"],
                            a["user_email"],
                            a["base_price"],
                            a["additional_value"],
                            a["additional_value_concept"],
                            a["total_price"],
                            a["status"],
                            a["notes"]
                        )
                    )
                cur.execute("SELECT setval('public.space_assignments_id_seq', (SELECT COALESCE(MAX(id), 1) FROM public.space_assignments));")
    except Exception as e:
        logger.warning("No se pudo inicializar PostgreSQL (%s). Utilizando catálogo en memoria.", e)
    finally:
        conn.close()


def get_all_spaces(only_available: bool = True) -> List[Dict[str, Any]]:
    """Obtiene todos los espacios desde la Base de Datos o fallback."""
    conn = _get_db_connection()
    if conn:
        try:
            with conn:
                with conn.cursor() as cur:
                    query = "SELECT id, name, capacity, price_per_hour, wifi, space_type, description, is_available FROM public.coworking_spaces"
                    if only_available:
                        query += " WHERE is_available = TRUE"
                    query += " ORDER BY price_per_hour ASC"
                    cur.execute(query)
                    rows = cur.fetchall()
                    if rows:
                        return [
                            {
                                "id": r["id"],
                                "name": r["name"],
                                "capacity": int(r["capacity"]),
                                "price_per_hour": float(r["price_per_hour"]),
                                "wifi": bool(r["wifi"]),
                                "space_type": r.get("space_type", "OFICINA"),
                                "description": r.get("description", ""),
                                "is_available": bool(r.get("is_available", True))
                            }
                            for r in rows
                        ]
        except Exception as e:
            logger.debug("Fallo consulta a BD (%s). Utilizando catálogo en memoria.", e)
        finally:
            conn.close()

    # Fallback memoria
    spaces = list(_MEMORY_SPACES.values())
    if only_available:
        spaces = [s for s in spaces if s.get("is_available", True)]
    return sorted(spaces, key=lambda x: x["price_per_hour"])


def get_space_by_id(space_id: str) -> Optional[Dict[str, Any]]:
    """Obtiene un espacio específico por su identificador."""
    conn = _get_db_connection()
    if conn:
        try:
            with conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT id, name, capacity, price_per_hour, wifi, space_type, description, is_available FROM public.coworking_spaces WHERE id = %s",
                        (space_id,)
                    )
                    r = cur.fetchone()
                    if r:
                        return {
                            "id": r["id"],
                            "name": r["name"],
                            "capacity": int(r["capacity"]),
                            "price_per_hour": float(r["price_per_hour"]),
                            "wifi": bool(r["wifi"]),
                            "space_type": r.get("space_type", "OFICINA"),
                            "description": r.get("description", ""),
                            "is_available": bool(r.get("is_available", True))
                        }
        except Exception as e:
            logger.debug("Fallo consulta por ID a BD (%s). Usando fallback en memoria.", e)
        finally:
            conn.close()

    return _MEMORY_SPACES.get(space_id)


def create_space(space_data: Dict[str, Any]) -> Dict[str, Any]:
    """Crea un nuevo espacio en la base de datos y memoria."""
    space_id = space_data["id"]
    conn = _get_db_connection()
    if conn:
        try:
            with conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO public.coworking_spaces
                            (id, name, capacity, price_per_hour, wifi, space_type, description, is_available)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (id) DO UPDATE SET
                            name = EXCLUDED.name,
                            capacity = EXCLUDED.capacity,
                            price_per_hour = EXCLUDED.price_per_hour,
                            wifi = EXCLUDED.wifi,
                            space_type = EXCLUDED.space_type,
                            description = EXCLUDED.description,
                            is_available = EXCLUDED.is_available;
                        """,
                        (
                            space_id,
                            space_data["name"],
                            space_data["capacity"],
                            space_data["price_per_hour"],
                            space_data.get("wifi", True),
                            space_data.get("space_type", "OFICINA"),
                            space_data.get("description", ""),
                            space_data.get("is_available", True),
                        )
                    )
        except Exception as e:
            logger.warning("No se pudo persistir espacio en BD (%s). Registrando en memoria.", e)
        finally:
            conn.close()

    _MEMORY_SPACES[space_id] = dict(space_data)
    return _MEMORY_SPACES[space_id]


def get_historical_bookings_from_db() -> List[Dict[str, Any]]:
    """Consulta registros reales de reservas desde las tablas para alimentar a la IA."""
    conn = _get_db_connection()
    if conn:
        try:
            with conn:
                with conn.cursor() as cur:
                    # Intento 1: usar space_assignments
                    cur.execute(
                        """
                        SELECT
                            space_id,
                            SPLIT_PART(start_time, ':', 1)::int as hour,
                            COUNT(*)::int as bookings
                        FROM public.space_assignments
                        GROUP BY space_id, SPLIT_PART(start_time, ':', 1)::int
                        ORDER BY bookings DESC
                        LIMIT 20;
                        """
                    )
                    rows = cur.fetchall()
                    if rows:
                        return [dict(r) for r in rows]
        except Exception as e:
            logger.debug("No se pudieron consultar órdenes históricas para reservas: %s", e)
        finally:
            conn.close()

    # Datos base simulados si la tabla de órdenes está vacía
    return [
        {"space_id": "ESP001", "hour": 10, "bookings": 8},
        {"space_id": "ESP001", "hour": 14, "bookings": 5},
        {"space_id": "ESP002", "hour": 10, "bookings": 1},
        {"space_id": "ESP003", "hour": 9, "bookings": 12},
        {"space_id": "ESP003", "hour": 11, "bookings": 15},
        {"space_id": "ESP004", "hour": 15, "bookings": 6},
        {"space_id": "ESP006", "hour": 14, "bookings": 9},
        {"space_id": "ESP007", "hour": 18, "bookings": 2}
    ]


# =========================================================================
# GESTIÓN DEL CALENDARIO DE ASIGNACIONES Y VALORES ADICIONALES
# =========================================================================

def _format_date(val: Any) -> str:
    """Convierte un objeto date o string a YYYY-MM-DD."""
    if isinstance(val, (dt_date,)):
        return val.strftime("%Y-%m-%d")
    return str(val)


def get_assignments(
    month: Optional[int] = None,
    year: Optional[int] = None,
    date_str: Optional[str] = None,
    space_id: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Obtiene las asignaciones de espacios del calendario, permitiendo filtrar
    por mes, año, día específico o espacio.
    """
    conn = _get_db_connection()
    if conn:
        try:
            with conn:
                with conn.cursor() as cur:
                    query = """
                        SELECT id, space_id, space_name, assignment_date, start_time, hours,
                               user_email, base_price, additional_value, additional_value_concept,
                               total_price, status, notes
                        FROM public.space_assignments
                        WHERE 1=1
                    """
                    params: List[Any] = []
                    if date_str:
                        query += " AND assignment_date = %s"
                        params.append(date_str)
                    if month:
                        query += " AND EXTRACT(MONTH FROM assignment_date) = %s"
                        params.append(month)
                    if year:
                        query += " AND EXTRACT(YEAR FROM assignment_date) = %s"
                        params.append(year)
                    if space_id:
                        query += " AND space_id = %s"
                        params.append(space_id)

                    query += " ORDER BY assignment_date ASC, start_time ASC;"
                    cur.execute(query, tuple(params))
                    rows = cur.fetchall()
                    if rows is not None:
                        return [
                            {
                                "id": int(r["id"]),
                                "space_id": r["space_id"],
                                "space_name": r["space_name"],
                                "assignment_date": _format_date(r["assignment_date"]),
                                "start_time": r["start_time"],
                                "hours": int(r["hours"]),
                                "user_email": r["user_email"],
                                "base_price": float(r["base_price"]),
                                "additional_value": float(r["additional_value"]),
                                "additional_value_concept": r.get("additional_value_concept") or "",
                                "total_price": float(r["total_price"]),
                                "status": r.get("status", "CONFIRMADA"),
                                "notes": r.get("notes") or ""
                            }
                            for r in rows
                        ]
        except Exception as e:
            logger.warning("Fallo al consultar asignaciones en BD (%s). Utilizando memoria.", e)
        finally:
            conn.close()

    # Fallback memoria
    results = []
    for a in _MEMORY_ASSIGNMENTS.values():
        ad_str = _format_date(a["assignment_date"])
        if date_str and ad_str != date_str:
            continue
        if space_id and a["space_id"] != space_id:
            continue
        if month or year:
            parts = ad_str.split("-")
            if len(parts) == 3:
                y, m = int(parts[0]), int(parts[1])
                if month and m != month:
                    continue
                if year and y != year:
                    continue
        results.append(dict(a))

    return sorted(results, key=lambda x: (x["assignment_date"], x["start_time"]))


def get_assignment_by_id(assignment_id: int) -> Optional[Dict[str, Any]]:
    """Obtiene una asignación por su identificador primario."""
    conn = _get_db_connection()
    if conn:
        try:
            with conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        SELECT id, space_id, space_name, assignment_date, start_time, hours,
                               user_email, base_price, additional_value, additional_value_concept,
                               total_price, status, notes
                        FROM public.space_assignments
                        WHERE id = %s;
                        """,
                        (assignment_id,)
                    )
                    r = cur.fetchone()
                    if r:
                        return {
                            "id": int(r["id"]),
                            "space_id": r["space_id"],
                            "space_name": r["space_name"],
                            "assignment_date": _format_date(r["assignment_date"]),
                            "start_time": r["start_time"],
                            "hours": int(r["hours"]),
                            "user_email": r["user_email"],
                            "base_price": float(r["base_price"]),
                            "additional_value": float(r["additional_value"]),
                            "additional_value_concept": r.get("additional_value_concept") or "",
                            "total_price": float(r["total_price"]),
                            "status": r.get("status", "CONFIRMADA"),
                            "notes": r.get("notes") or ""
                        }
        except Exception as e:
            logger.debug("Fallo al buscar asignación por ID en BD: %s", e)
        finally:
            conn.close()

    return _MEMORY_ASSIGNMENTS.get(assignment_id)


def create_assignment(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Crea una nueva asignación en el calendario con cálculo de precio base
    y valor adicional opcional.
    """
    global _NEXT_ASSIGNMENT_ID
    space_id = data["space_id"]
    space = get_space_by_id(space_id)
    space_name = space["name"] if space else data.get("space_name", space_id)
    price_per_hour = space["price_per_hour"] if space else float(data.get("price_per_hour", 30000.0))

    hours = int(data.get("hours", 2))
    base_price = float(price_per_hour * hours)
    additional_value = float(data.get("additional_value", 0.0))
    additional_value_concept = str(data.get("additional_value_concept", "")).strip()
    total_price = float(base_price + additional_value)
    assignment_date = str(data["assignment_date"]).strip()
    start_time = str(data.get("start_time", "09:00")).strip()
    user_email = str(data.get("user_email", "usuario@coworking.com")).strip()
    status = str(data.get("status", "CONFIRMADA")).strip()
    notes = str(data.get("notes", "")).strip()

    conn = _get_db_connection()
    assigned_id = None
    if conn:
        try:
            with conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO public.space_assignments
                            (space_id, space_name, assignment_date, start_time, hours,
                             user_email, base_price, additional_value, additional_value_concept,
                             total_price, status, notes)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        RETURNING id;
                        """,
                        (
                            space_id,
                            space_name,
                            assignment_date,
                            start_time,
                            hours,
                            user_email,
                            base_price,
                            additional_value,
                            additional_value_concept,
                            total_price,
                            status,
                            notes
                        )
                    )
                    assigned_id = cur.fetchone()["id"]
        except Exception as e:
            logger.warning("Fallo al insertar asignación en BD (%s). Guardando en memoria.", e)
        finally:
            conn.close()

    if not assigned_id:
        assigned_id = _NEXT_ASSIGNMENT_ID
        _NEXT_ASSIGNMENT_ID += 1

    assignment_record = {
        "id": int(assigned_id),
        "space_id": space_id,
        "space_name": space_name,
        "assignment_date": assignment_date,
        "start_time": start_time,
        "hours": hours,
        "user_email": user_email,
        "base_price": base_price,
        "additional_value": additional_value,
        "additional_value_concept": additional_value_concept,
        "total_price": total_price,
        "status": status,
        "notes": notes
    }
    _MEMORY_ASSIGNMENTS[int(assigned_id)] = assignment_record
    return assignment_record


def update_assignment_additional_value(
    assignment_id: int,
    additional_value: float,
    additional_value_concept: str
) -> Optional[Dict[str, Any]]:
    """
    Permite modificar o agregar un valor adicional a una asignación existente,
    recalculando el total financiero de la reserva.
    """
    assignment = get_assignment_by_id(assignment_id)
    if not assignment:
        return None

    base_price = float(assignment["base_price"])
    new_add_val = float(additional_value)
    new_total = float(base_price + new_add_val)
    concept = str(additional_value_concept).strip()

    conn = _get_db_connection()
    if conn:
        try:
            with conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        UPDATE public.space_assignments
                        SET additional_value = %s,
                            additional_value_concept = %s,
                            total_price = %s
                        WHERE id = %s;
                        """,
                        (new_add_val, concept, new_total, assignment_id)
                    )
        except Exception as e:
            logger.warning("Fallo al actualizar valor adicional en BD (%s). Actualizando en memoria.", e)
        finally:
            conn.close()

    assignment["additional_value"] = new_add_val
    assignment["additional_value_concept"] = concept
    assignment["total_price"] = new_total
    _MEMORY_ASSIGNMENTS[assignment_id] = assignment
    return assignment


def delete_assignment(assignment_id: int) -> bool:
    """Elimina o cancela una asignación del calendario."""
    conn = _get_db_connection()
    if conn:
        try:
            with conn:
                with conn.cursor() as cur:
                    cur.execute("DELETE FROM public.space_assignments WHERE id = %s;", (assignment_id,))
        except Exception as e:
            logger.warning("Fallo al eliminar asignación en BD (%s). Eliminando de memoria.", e)
        finally:
            conn.close()

    if assignment_id in _MEMORY_ASSIGNMENTS:
        del _MEMORY_ASSIGNMENTS[assignment_id]
        return True
    return True
