"""
Paquete ai_service para integración de Inteligencia Artificial (OpenAI / Gemini y Azure AI Language)
en la plataforma de coworking.
"""

from ai_service.openai_client import (
    recommend_space,
    generate_space_description,
    analyze_booking_pattern,
    client
)
from ai_service.azure_client import (
    analyze_sentiment,
    extract_aspects,
    extract_key_phrases,
    detect_language,
    analyze_feedback,
)

__all__ = [
    "recommend_space",
    "generate_space_description",
    "analyze_booking_pattern",
    "client",
    "analyze_sentiment",
    "extract_aspects",
    "extract_key_phrases",
    "detect_language",
    "analyze_feedback",
]
