"""
Script de prueba rápida del LAB 13 (Taller 7) para validar el cliente de Azure AI Language.
Puede ejecutarse directamente con:
    python test_azure.py
"""

from pprint import pprint
from ai_service.azure_client import (
    analyze_sentiment,
    extract_key_phrases,
    detect_language,
)


if __name__ == "__main__":
    feedback = """
    El espacio de coworking es excelente.
    La conexión a internet es muy rápida,
    pero las sillas son incómodas y la atención
    del personal es demasiado lenta.
    """

    sentiment = analyze_sentiment(feedback)
    print("\n--- ANÁLISIS DE SENTIMIENTOS ---")
    pprint(sentiment)

    phrases = extract_key_phrases(feedback)
    print("\n--- FRASES CLAVE ---")
    pprint(phrases)

    language = detect_language(feedback)
    print("\n--- IDIOMA DETECTADO ---")
    pprint(language)
