"""
Paquete ai_service para integración de Inteligencia Artificial (OpenAI)
en la plataforma de coworking.
"""

from ai_service.openai_client import (
    recommend_space,
    generate_space_description,
    analyze_booking_pattern,
    client
)

__all__ = [
    "recommend_space",
    "generate_space_description",
    "analyze_booking_pattern",
    "client"
]
