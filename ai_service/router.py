"""
Router de FastAPI para los servicios de Inteligencia Artificial (OpenAI) y Calendario de Espacios (Taller 6 / Lab 12).
Conectado a la Base de Datos PostgreSQL para consultar espacios, alimentar a la IA y gestionar asignaciones
con soporte de valores adicionales en el calendario.
"""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException, Query, status
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from ai_service.openai_client import (
    recommend_space,
    generate_space_description,
    analyze_booking_pattern
)
from ai_service.azure_client import (
    analyze_sentiment,
    extract_key_phrases,
    detect_language,
)
from ai_service.validators import (
    verify_recommendation,
    verify_space_description,
    verify_booking_analysis,
    verify_feedback_analysis,
)
from ai_service.spaces_db import (
    get_all_spaces,
    get_space_by_id,
    create_space,
    get_historical_bookings_from_db,
    get_assignments,
    create_assignment,
    update_assignment_additional_value,
    delete_assignment
)

ai_router = APIRouter(tags=["AI Coworking & Calendario (Taller 6)"])


# ---------------------------------------------------------
# Modelos Pydantic para validación de entrada y salida
# ---------------------------------------------------------
class UserPreferences(BaseModel):
    need: Optional[str] = Field("trabajo general", description="Tipo de necesidad o actividad.")
    hours: Optional[int] = Field(2, ge=1, description="Horas estimadas de uso.")
    budget: Optional[float] = Field(100000.0, ge=0.0, description="Presupuesto máximo en COP.")
    people: Optional[int] = Field(1, ge=1, description="Número de personas esperadas.")
    notes: Optional[str] = Field("ninguna", description="Preferencias adicionales (ej. wifi, silencio).")


class Space(BaseModel):
    id: str = Field(..., description="Identificador único del espacio (ej. ESP001).")
    name: str = Field(..., description="Nombre comercial del espacio.")
    capacity: int = Field(..., ge=1, description="Capacidad máxima de personas.")
    price_per_hour: float = Field(..., ge=0.0, description="Precio por hora.")
    wifi: Optional[bool] = Field(True, description="Disponibilidad de conexión Wi-Fi.")
    space_type: Optional[str] = Field("OFICINA", description="Categoría (SALA_REUNIONES, OFICINA_PRIVADA, ESCRITORIO_FLEX, AUDITORIO).")
    description: Optional[str] = Field(None, description="Descripción técnica o base del espacio.")
    is_available: Optional[bool] = Field(True, description="Estado de disponibilidad para reservas.")


class RecommendationRequest(BaseModel):
    user_preferences: UserPreferences
    available_spaces: Optional[List[Space]] = Field(
        None,
        description="Lista opcional de espacios. Si se omite o está vacía, se consultan automáticamente los espacios existentes en la Base de Datos."
    )


class RecommendationResponse(BaseModel):
    recommended_space_id: str
    confidence: float
    reasoning: str
    alternatives: List[str]
    tips: List[str]
    evaluated_spaces_count: int
    source: str = Field(..., description="'DATABASE' si se consultó de la BD o 'PAYLOAD' si venían en la solicitud.")
    verification: Dict[str, Any]


class SpaceDescriptionRequest(BaseModel):
    space_id: Optional[str] = Field(None, description="Identificador del espacio en la Base de Datos (ej. ESP004).")
    space: Optional[Space] = Field(None, description="Datos directos del espacio (opcional si se especifica space_id).")


class SpaceDescriptionResponse(BaseModel):
    space_id: str
    description: str
    word_count: int
    verification: Dict[str, Any]


class BookingUsageRecord(BaseModel):
    space_id: str
    hour: int = Field(..., ge=0, le=23)
    bookings: int = Field(..., ge=0)


class BookingPatternRequest(BaseModel):
    usage_data: Optional[List[BookingUsageRecord]] = Field(
        None,
        description="Registros de ocupación. Si se omite o está vacío, se consultan de las órdenes históricas en la Base de Datos."
    )


class BookingPatternResponse(BaseModel):
    peak_hours: List[int]
    underutilized_spaces: List[str]
    recommendations: List[str]
    predicted_demand_next_week: str
    source: str = Field(..., description="'DATABASE' si proviene de las órdenes de la BD o 'PAYLOAD' si se pasó en el cuerpo.")
    verification: Dict[str, Any]


class FeedbackRequest(BaseModel):
    text: str = Field(..., min_length=1, description="Comentario o reseña del usuario sobre un espacio de coworking.")
    space_id: Optional[str] = Field(None, description="ID opcional del espacio evaluado (ej. ESP001).")
    user_email: Optional[str] = Field(
        None,
        description="Correo opcional del usuario (se omite por privacidad al enviar a Azure AI Language)."
    )
    language: Optional[str] = Field("es", description="Código ISO de idioma para análisis (por defecto 'es').")


class FeedbackAnalysisResponse(BaseModel):
    space_id: Optional[str] = None
    sentiment: Dict[str, Any]
    key_phrases: List[str]
    language: Dict[str, Any]
    source: str = Field(..., description="'AZURE' si respondió Azure AI Language o 'FALLBACK' si usó respaldo local.")
    verification: Dict[str, Any]


# ---------------------------------------------------------
# Modelos para Calendario y Asignaciones con Valores Adicionales
# ---------------------------------------------------------
class AssignmentCreate(BaseModel):
    space_id: str = Field(..., description="ID del espacio a asignar (ej. ESP001).")
    assignment_date: str = Field(..., description="Fecha en formato YYYY-MM-DD.")
    start_time: Optional[str] = Field("09:00", description="Hora de inicio (ej. 09:00).")
    hours: Optional[int] = Field(2, ge=1, le=24, description="Duración en horas.")
    user_email: Optional[str] = Field("usuario@coworking.com", description="Correo del usuario o cliente.")
    additional_value: Optional[float] = Field(0.0, ge=0.0, description="Valor adicional o cargo extra opcional en COP.")
    additional_value_concept: Optional[str] = Field("", description="Concepto o justificación del valor adicional.")
    notes: Optional[str] = Field("", description="Notas adicionales.")


class AssignmentUpdateAdditionalValue(BaseModel):
    additional_value: float = Field(..., ge=0.0, description="Nuevo valor adicional a asignar en COP.")
    additional_value_concept: str = Field(..., description="Concepto o justificación del valor adicional.")


class AssignmentResponse(BaseModel):
    id: int
    space_id: str
    space_name: str
    assignment_date: str
    start_time: str
    hours: int
    user_email: str
    base_price: float
    additional_value: float
    additional_value_concept: str
    total_price: float
    status: str
    notes: str


# ---------------------------------------------------------
# Endpoints de Espacios en Base de Datos
# ---------------------------------------------------------
@ai_router.get("/api/v1/spaces", response_model=List[Space], summary="Listar espacios de coworking en la Base de Datos")
async def list_spaces(only_available: bool = Query(True, description="Filtrar únicamente espacios disponibles")):
    """
    Retorna los espacios de coworking almacenados en la base de datos PostgreSQL.
    """
    return get_all_spaces(only_available=only_available)


@ai_router.post("/api/v1/spaces", response_model=Space, status_code=status.HTTP_201_CREATED, summary="Crear un nuevo espacio en la BD")
async def create_new_space(space: Space):
    """
    Registra un nuevo espacio de coworking en la Base de Datos para que la IA pueda recomendarlo.
    """
    saved = create_space(space.model_dump())
    return saved


# ---------------------------------------------------------
# Endpoints de IA Alimentados con la Base de Datos
# ---------------------------------------------------------
@ai_router.post("/api/v1/recommend-space", response_model=RecommendationResponse, summary="Recomendar espacio usando la Base de Datos")
@ai_router.post("/ai/recommend-space", response_model=RecommendationResponse, include_in_schema=False)
async def api_recommend_space(payload: RecommendationRequest):
    """
    Recomienda el espacio más adecuado analizando requerimientos.
    Si no se envía `available_spaces`, la IA utiliza automáticamente los espacios registrados en la Base de Datos.
    """
    source = "PAYLOAD"
    if payload.available_spaces:
        spaces_dict = [s.model_dump() for s in payload.available_spaces]
    else:
        # Cargar los espacios existentes en la Base de Datos
        spaces_dict = get_all_spaces(only_available=True)
        source = "DATABASE"

    if not spaces_dict:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No se encontraron espacios disponibles en la Base de Datos para evaluar."
        )

    prefs_dict = payload.user_preferences.model_dump()

    # Consultar a la IA con los espacios reales de la BD
    result = await recommend_space(prefs_dict, spaces_dict)
    is_valid, errors = verify_recommendation(result, prefs_dict, spaces_dict)

    return {
        **result,
        "evaluated_spaces_count": len(spaces_dict),
        "source": source,
        "verification": {
            "is_valid": is_valid,
            "errors": errors
        }
    }


@ai_router.post("/api/v1/generate-description", response_model=SpaceDescriptionResponse, summary="Generar descripción comercial para un espacio de la BD")
@ai_router.post("/ai/generate-description", response_model=SpaceDescriptionResponse, include_in_schema=False)
async def api_generate_description(payload: SpaceDescriptionRequest):
    """
    Genera una descripción comercial profesional.
    Puede recibir un `space_id` existente en la BD o un objeto `space` completo.
    """
    target_space: Optional[Dict[str, Any]] = None

    if payload.space_id:
        target_space = get_space_by_id(payload.space_id)
        if not target_space:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"El espacio con ID '{payload.space_id}' no existe en la Base de Datos."
            )
    elif payload.space:
        target_space = payload.space.model_dump()
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Debe suministrar 'space_id' para buscar en la BD o un objeto 'space'."
        )

    desc = await generate_space_description(target_space)
    is_valid, errors = verify_space_description(desc, target_space)

    return {
        "space_id": target_space["id"],
        "description": desc,
        "word_count": len(desc.split()),
        "verification": {
            "is_valid": is_valid,
            "errors": errors
        }
    }


@ai_router.post("/api/v1/analyze-booking-pattern", response_model=BookingPatternResponse, summary="Analizar reservas usando el historial de la BD")
@ai_router.post("/ai/analyze-booking-pattern", response_model=BookingPatternResponse, include_in_schema=False)
async def api_analyze_pattern(payload: BookingPatternRequest):
    """
    Analiza registros de ocupación. Si no se especifican en el cuerpo,
    se extraen automáticamente de las órdenes y reservas históricas de la Base de Datos.
    """
    source = "PAYLOAD"
    if payload.usage_data and len(payload.usage_data) > 0:
        records = [r.model_dump() for r in payload.usage_data]
    else:
        records = get_historical_bookings_from_db()
        source = "DATABASE"

    if not records:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No se encontraron registros de ocupación para analizar."
        )

    analysis = await analyze_booking_pattern(records)
    is_valid, errors = verify_booking_analysis(analysis, records)

    return {
        **analysis,
        "source": source,
        "verification": {
            "is_valid": is_valid,
            "errors": errors
        }
    }


@ai_router.post(
    "/api/v1/analyze-feedback",
    response_model=FeedbackAnalysisResponse,
    summary="Analizar sentimiento y aspectos de comentarios con Azure AI Language"
)
@ai_router.post("/ai/analyze-feedback", response_model=FeedbackAnalysisResponse, include_in_schema=False)
def api_analyze_feedback(payload: FeedbackRequest):
    """
    Analiza el sentimiento general, aspectos (opinion mining), frases clave e idioma
    de un comentario de usuario usando Azure AI Language (LAB 13 / LAB 14).

    Se define como ruta síncrona (`def`) para ejecutarse en el pool de hilos de FastAPI
    sin bloquear el bucle de eventos al invocar el SDK síncrono de Azure.
    """
    clean_text = payload.text.strip()
    if not clean_text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El campo 'text' no puede estar vacío."
        )

    target_lang = (payload.language or "es").strip() or "es"
    try:
        sentiment_result = analyze_sentiment(clean_text, language=target_lang)
        key_phrases = extract_key_phrases(clean_text, language=target_lang)
        detected_language = detect_language(clean_text)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="No fue posible analizar el comentario en el servicio de lenguaje."
        ) from exc

    analysis_payload = {
        "sentiment": sentiment_result,
        "key_phrases": key_phrases,
        "language": detected_language,
    }
    is_valid, errors = verify_feedback_analysis(analysis_payload)

    return {
        "space_id": payload.space_id,
        "sentiment": sentiment_result,
        "key_phrases": key_phrases,
        "language": detected_language,
        "source": sentiment_result.get("source", "AZURE"),
        "verification": {
            "is_valid": is_valid,
            "errors": errors,
        },
    }


# ---------------------------------------------------------
# Endpoints de Calendario de Espacios y Asignaciones
# ---------------------------------------------------------
@ai_router.get(
    "/api/v1/assignments",
    response_model=List[AssignmentResponse],
    summary="Listar asignaciones de espacios del calendario"
)
async def list_assignments(
    month: Optional[int] = Query(None, ge=1, le=12, description="Mes (1-12)"),
    year: Optional[int] = Query(None, ge=2020, le=2100, description="Año (ej. 2026)"),
    date: Optional[str] = Query(None, description="Fecha específica (YYYY-MM-DD)"),
    space_id: Optional[str] = Query(None, description="ID del espacio (ej. ESP001)")
):
    """
    Retorna las asignaciones de espacios para visualizar en el calendario.
    Permite filtrar por mes, año, día específico o espacio.
    """
    return get_assignments(month=month, year=year, date_str=date, space_id=space_id)


@ai_router.post(
    "/api/v1/assignments",
    response_model=AssignmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Crear asignación de espacio con valor adicional opcional"
)
async def create_new_assignment(payload: AssignmentCreate):
    """
    Crea una nueva asignación en el calendario para una fecha específica.
    Permite asignar opcionalmente un valor adicional (ej. café, proyector, soporte).
    """
    space = get_space_by_id(payload.space_id)
    if not space:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"El espacio con ID '{payload.space_id}' no existe en la Base de Datos."
        )
    return create_assignment(payload.model_dump())


@ai_router.patch(
    "/api/v1/assignments/{assignment_id}/additional-value",
    response_model=AssignmentResponse,
    summary="Modificar o agregar valor adicional a una asignación"
)
async def update_additional_value_endpoint(assignment_id: int, payload: AssignmentUpdateAdditionalValue):
    """
    Permite ingresar a una asignación de un día y asignar o modificar su valor adicional y concepto,
    recalculando automáticamente el total financiero.
    """
    updated = update_assignment_additional_value(
        assignment_id,
        payload.additional_value,
        payload.additional_value_concept
    )
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Asignación con ID {assignment_id} no encontrada."
        )
    return updated


@ai_router.delete(
    "/api/v1/assignments/{assignment_id}",
    summary="Eliminar o cancelar una asignación"
)
async def delete_assignment_endpoint(assignment_id: int):
    """
    Elimina o cancela una asignación del calendario.
    """
    success = delete_assignment(assignment_id)
    return {"deleted": success, "id": assignment_id}


# ---------------------------------------------------------
# Interfaz Gráfica Web para interactuar con los servicios de IA y Calendario
# ---------------------------------------------------------
@ai_router.get("/ui", response_class=HTMLResponse, summary="Interfaz Gráfica para Taller 6")
@ai_router.get("/coworking", response_class=HTMLResponse, include_in_schema=False)
async def serve_coworking_ui():
    """Sirve la consola visual interactiva para probar los endpoints de IA, BD y Calendario."""
    paths_to_try = ["coworking.html", "coworking-project/coworking.html"]
    for p in paths_to_try:
        try:
            with open(p, "r", encoding="utf-8") as f:
                return HTMLResponse(content=f.read())
        except FileNotFoundError:
            continue
    raise HTTPException(status_code=404, detail="Archivo coworking.html no encontrado.")
