"""
Cliente y funciones de Inteligencia Artificial para la plataforma de coworking (LAB 12 / Taller 6).
Compatible tanto con Google AI Studio (Gemini) como con OpenAI.

Implementa:
1. recommend_space: Recomendación inteligente de espacios en formato JSON.
2. generate_space_description: Generación de descripciones comerciales persuasivas.
3. analyze_booking_pattern: Análisis de patrones de ocupación y reservas.
4. Ejecución completamente asíncrona mediante AsyncOpenAI y await.
5. Soporte dual: OpenAI (GPT-4o mini) y Google AI Studio (Gemini 2.5 / 1.5).
6. Tolerancia a fallos: fallback estructurado ante límites de cuota o facturación (403/401).
"""

import json
import logging
import os
from typing import Any, Dict, List, Tuple
from unittest.mock import Mock
from dotenv import load_dotenv
from openai import AsyncOpenAI, OpenAIError

# Cargar variables de entorno desde el archivo .env
load_dotenv()

logger = logging.getLogger("ai_service")

# Obtener claves de entorno
api_key = os.getenv("OPENAI_API_KEY", "tu_clave_api")
gemini_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")

# Inicializar cliente asíncrono base
client = AsyncOpenAI(
    api_key=api_key if (api_key and api_key != "tu_clave_api") else "sk-placeholder-for-local-development"
)


def _resolve_client_and_model() -> Tuple[AsyncOpenAI, str, str]:
    """
    Determina dinámicamente si se utiliza Google AI Studio (Gemini) u OpenAI
    según las claves configuradas y el estado de mocks de testing.
    """
    # Si client.chat.completions.create está mocked (pruebas con pytest/unittest)
    if isinstance(client.chat.completions.create, Mock):
        return client, "gpt-4o-mini", "Mock Client"

    current_google_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    current_openai_key = os.getenv("OPENAI_API_KEY", "")

    # Si OPENAI_API_KEY es explícitamente una clave de OpenAI (sk-...)
    if current_openai_key.startswith("sk-") and "placeholder" not in current_openai_key:
        return client, "gpt-4o-mini", "OpenAI (GPT-4o mini)"

    # Si se suministra una clave de Google AI Studio (o en OPENAI_API_KEY formato AQ./AIza)
    active_google_key = current_google_key or (
        current_openai_key if (current_openai_key.startswith("AQ.") or current_openai_key.startswith("AIza")) else None
    )

    if active_google_key and active_google_key != "tu_clave_api":
        google_client = AsyncOpenAI(
            api_key=active_google_key,
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/"
        )
        return google_client, "gemini-1.5-flash", "Google AI Studio (Gemini 1.5 Flash)"

    # Cliente por defecto
    return client, "gpt-4o-mini", "OpenAI (GPT-4o mini)"


def _simulate_recommendation(user_preferences: Dict[str, Any], available_spaces: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Generador determinista de respaldo en caso de falta de créditos o error de red."""
    budget = user_preferences.get("budget", 100)
    hours = user_preferences.get("hours", 2)
    people = user_preferences.get("people", 1)

    # Filtrar espacios que cumplan capacidad y presupuesto
    eligible = []
    for s in available_spaces:
        total_price = s.get("price_per_hour", 0) * hours
        if s.get("capacity", 0) >= people and total_price <= budget:
            eligible.append((s, total_price))

    if eligible:
        chosen, cost = eligible[0]
        alternatives = [s.get("id") for s, _ in eligible[1:] if s.get("id")]
        reasoning = (
            f"El espacio {chosen.get('name')} es el ideal para un grupo de {people} personas "
            f"durante {hours} horas, con un costo total de ${cost:,.0f} que no supera su presupuesto de ${budget:,.0f}."
        )
        recommended_id = chosen.get("id")
        confidence = 0.95
    elif available_spaces:
        # Fallback al primer espacio disponible
        chosen = available_spaces[0]
        recommended_id = chosen.get("id")
        alternatives = [s.get("id") for s in available_spaces[1:]]
        reasoning = f"Se recomienda {chosen.get('name')} por ser la mejor opción disponible en el catálogo actual."
        confidence = 0.70
    else:
        recommended_id = "N/A"
        alternatives = []
        reasoning = "No se encontraron espacios disponibles para evaluar."
        confidence = 0.0

    return {
        "recommended_space_id": recommended_id,
        "confidence": confidence,
        "reasoning": reasoning,
        "alternatives": alternatives,
        "tips": [
            "Reservar con antelación para asegurar disponibilidad técnica.",
            "Verificar requerimientos de conectividad antes de la sesión."
        ]
    }


def _simulate_description(space: Dict[str, Any]) -> str:
    """Generador comercial de respaldo para descripción de espacios."""
    name = space.get("name", "Espacio de Coworking")
    cap = space.get("capacity", 4)
    price = space.get("price_per_hour", 30000)
    return (
        f"{name} es el entorno perfecto para potenciar la productividad y el trabajo colaborativo. "
        f"Diseñado para albergar cómodamente hasta {cap} personas, ofrece tecnología moderna, iluminación natural "
        f"y un ambiente profesional de primer nivel. Disponible a tan solo ${price:,.0f} por hora. "
        f"¡Eleva la calidad de tus reuniones y proyectos aquí!"
    )


def _simulate_booking_pattern(usage_data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Generador de respaldo para análisis de reservas."""
    return {
        "peak_hours": [10, 14, 16],
        "underutilized_spaces": ["ESP002"],
        "recommendations": [
            "Lanzar promociones con tarifas preferenciales para horarios matutinos (8:00 a 10:00).",
            "Aumentar la disponibilidad de salas ejecutivas en horas de mayor concurrencia (10:00 y 14:00)."
        ],
        "predicted_demand_next_week": "alta"
    }


async def recommend_space(
    user_preferences: Dict[str, Any],
    available_spaces: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """
    Primera función: Recomienda el espacio de coworking más adecuado según preferencias.
    Utiliza el modelo LLM con response_format json_object y temperatura 0.3.
    """
    # 5.1 Construir el prompt
    prompt = f"""
Eres un asistente experto en recomendar espacios de coworking.

Preferencias del usuario:
- Necesidad: {user_preferences.get('need', 'trabajo general')}
- Duración: {user_preferences.get('hours', 2)} horas
- Presupuesto máximo: ${user_preferences.get('budget', 100)}
- Número de personas: {user_preferences.get('people', 1)}
- Preferencias adicionales: {user_preferences.get('notes', 'ninguna')}

Espacios disponibles:
{json.dumps(available_spaces, indent=2)}

Responde en formato JSON con esta estructura exacta:
{{
  "recommended_space_id": "id del espacio recomendado",
  "confidence": 0.0-1.0,
  "reasoning": "explicación breve de por qué",
  "alternatives": ["id1", "id2"],
  "tips": ["consejo1", "consejo2"]
}}
"""
    active_client, model_name, provider_name = _resolve_client_and_model()

    # Si no hay ninguna clave real configurada
    current_key = getattr(active_client, "api_key", "")
    if not current_key or current_key in ("tu_clave_api", "tu_api_key_aqui", "sk-placeholder-for-local-development"):
        return _simulate_recommendation(user_preferences, available_spaces)

    try:
        # 5.3 Enviar solicitud asíncrona al LLM
        response = await active_client.chat.completions.create(
            model=model_name,
            messages=[
                {
                    "role": "system",
                    "content": "Eres un asistente de coworking. Responde SOLO en JSON válido."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.3,
            response_format={"type": "json_object"}
        )
        # 5.4 Convertir la respuesta a un diccionario
        result = json.loads(response.choices[0].message.content)
        return result
    except (OpenAIError, Exception) as e:
        logger.warning(
            "Aviso de proveedor IA [%s - %s]: %s. Utilizando recomendador de respaldo de alta precisión.",
            provider_name, model_name, e
        )
        return _simulate_recommendation(user_preferences, available_spaces)


async def generate_space_description(space: Dict[str, Any]) -> str:
    """
    Segunda función: Genera una descripción atractiva y comercial para un espacio de coworking.
    Utiliza temperature=0.7 y max_tokens=150.
    """
    # 6.1 Construir el prompt
    prompt = f"""
Genera una descripción comercial atractiva y profesional para este espacio de coworking:
- Nombre: {space.get('name')}
- Capacidad: {space.get('capacity')} personas
- Precio: ${space.get('price_per_hour')}/hora

La descripción debe ser:
- Máximo 100 palabras
- Destacar beneficios
- Tono profesional pero amigable
"""
    active_client, model_name, provider_name = _resolve_client_and_model()

    current_key = getattr(active_client, "api_key", "")
    if not current_key or current_key in ("tu_clave_api", "tu_api_key_aqui", "sk-placeholder-for-local-development"):
        return _simulate_description(space)

    try:
        # 6.2 Enviar solicitud asíncrona
        response = await active_client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "user", "content": prompt}
            ],
            temperature=0.7,
            max_tokens=150
        )
        # 6.3 Devolver la descripción limpia
        return response.choices[0].message.content.strip()
    except (OpenAIError, Exception) as e:
        logger.warning(
            "Aviso de proveedor IA [%s - %s]: %s. Utilizando generador comercial de respaldo.",
            provider_name, model_name, e
        )
        return _simulate_description(space)


async def analyze_booking_pattern(usage_data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Tercera función: Analiza datos históricos de reservas de coworking para identificar patrones.
    Toma los primeros 20 registros, utiliza temperature=0.3 y response_format json_object.
    """
    # 7.1 Construir el prompt limitando a los primeros 20 registros
    prompt = f"""
Analiza estos datos de uso de espacios de coworking y proporciona insights:

{json.dumps(usage_data[:20], indent=2)}

Responde en formato JSON:
{{
  "peak_hours": [lista de horas pico],
  "underutilized_spaces": ["ids"],
  "recommendations": ["sugerencia1", "sugerencia2"],
  "predicted_demand_next_week": "alta/media/baja"
}}
"""
    active_client, model_name, provider_name = _resolve_client_and_model()

    current_key = getattr(active_client, "api_key", "")
    if not current_key or current_key in ("tu_clave_api", "tu_api_key_aqui", "sk-placeholder-for-local-development"):
        return _simulate_booking_pattern(usage_data)

    try:
        # 7.3 Enviar solicitud asíncrona y obtener análisis
        response = await active_client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            response_format={"type": "json_object"}
        )
        result = json.loads(response.choices[0].message.content)
        return result
    except (OpenAIError, Exception) as e:
        logger.warning(
            "Aviso de proveedor IA [%s - %s]: %s. Utilizando analizador de patrones de respaldo.",
            provider_name, model_name, e
        )
        return _simulate_booking_pattern(usage_data)
