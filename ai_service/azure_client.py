"""
Cliente de Azure Cognitive Services (Azure AI Language) para análisis de sentimientos,
extracción de aspectos (opinion mining), frases clave y detección de idioma (LAB 13 / Taller 7).

Compatible con ejecución local en Docker, FastAPI y AWS SAM CLI (PackageType: Image).
"""

import logging
import os
from typing import Any, Dict, List, Optional, Tuple
from dotenv import load_dotenv

try:
    from azure.ai.textanalytics import TextAnalyticsClient
    from azure.core.credentials import AzureKeyCredential
    from azure.core.exceptions import AzureError
except ImportError:  # pragma: no cover - permite fallback si no está instalado el SDK
    TextAnalyticsClient = None  # type: ignore[assignment]
    AzureKeyCredential = None  # type: ignore[assignment]

    class AzureError(Exception):
        """Excepción de respaldo cuando azure-core no está instalado."""

load_dotenv()

logger = logging.getLogger("ai_service.azure_client")

_PLACEHOLDER_VALUES = {
    "",
    "tu_clave_privada",
    "tu_clave_azure",
    "your_azure_key",
    "https://mi-recurso.cognitiveservices.azure.com/",
}

_POSITIVE_WORDS = {
    "excelente", "bueno", "buena", "rápido", "rápida", "cómodo", "cómoda",
    "cómodas", "cómodos", "genial", "agradable", "moderno", "limpio",
    "amable", "perfecto", "recomiendo", "ideal", "eficiente", "silencioso",
}
_NEGATIVE_WORDS = {
    "lento", "lenta", "malo", "mala", "incómodo", "incómoda", "incómodas",
    "incómodos", "ruidoso", "sucio", "caro", "pésimo", "terrible",
    "deficiente", "demorado", "falla", "inestable", "problema",
}
_ASPECT_KEYWORDS = {
    "internet": ["internet", "wifi", "wi-fi", "conexión", "red"],
    "atención": ["atención", "personal", "servicio", "soporte"],
    "mobiliario": ["sillas", "silla", "escritorio", "escritorios", "mesa"],
    "instalaciones": ["espacio", "instalaciones", "sala", "oficina", "baño", "ambiente"],
}


def _get_azure_credentials() -> Tuple[str, str]:
    """Obtiene AZURE_ENDPOINT y AZURE_KEY desde variables de entorno."""
    endpoint = os.getenv("AZURE_ENDPOINT", "").strip()
    key = os.getenv("AZURE_KEY", "").strip()
    return endpoint, key


def _has_valid_credentials(endpoint: str, key: str) -> bool:
    """Indica si existen credenciales configuradas que no sean valores placeholder."""
    if not endpoint or not key:
        return False
    if endpoint.lower() in _PLACEHOLDER_VALUES or key.lower() in _PLACEHOLDER_VALUES:
        return False
    return endpoint.startswith("http://") or endpoint.startswith("https://")


def get_azure_client() -> Optional[Any]:
    """
    Construye y retorna el cliente TextAnalyticsClient cuando hay credenciales válidas.
    Retorna None si el entorno opera sin credenciales reales (modo simulación/desarrollo).
    """
    if TextAnalyticsClient is None or AzureKeyCredential is None:
        return None

    endpoint, key = _get_azure_credentials()
    if not _has_valid_credentials(endpoint, key):
        return None

    return TextAnalyticsClient(
        endpoint=endpoint,
        credential=AzureKeyCredential(key),
    )


def _validate_feedback_text(feedback_text: str) -> str:
    """Valida que el comentario recibido no esté vacío."""
    if not isinstance(feedback_text, str) or not feedback_text.strip():
        raise ValueError("El comentario no puede estar vacío.")
    return feedback_text.strip()


def _should_fallback_on_error() -> bool:
    """Permite desactivar el fallback en producción estricta con AZURE_STRICT_MODE=true."""
    return os.getenv("AZURE_STRICT_MODE", "false").strip().lower() not in {"1", "true", "yes"}


def _simulate_sentiment(feedback_text: str) -> Dict[str, Any]:
    """Analizador determinista local cuando no hay credenciales de Azure configuradas."""
    lowered = feedback_text.lower()
    tokens = [w.strip(".,;:¡!¿?\"'()") for w in lowered.split()]
    pos_hits = sum(1 for t in tokens if t in _POSITIVE_WORDS)
    neg_hits = sum(1 for t in tokens if t in _NEGATIVE_WORDS)

    if pos_hits > 0 and neg_hits > 0:
        sentiment = "mixed"
        total = pos_hits + neg_hits
        pos_score = round(pos_hits / total, 2)
        neg_score = round(neg_hits / total, 2)
        neu_score = round(max(0.0, 1.0 - pos_score - neg_score), 2)
    elif pos_hits > neg_hits:
        sentiment = "positive"
        pos_score, neu_score, neg_score = 0.88, 0.09, 0.03
    elif neg_hits > pos_hits:
        sentiment = "negative"
        pos_score, neu_score, neg_score = 0.04, 0.10, 0.86
    else:
        sentiment = "neutral"
        pos_score, neu_score, neg_score = 0.15, 0.75, 0.10

    aspects: List[Dict[str, Any]] = []
    for clause in lowered.replace(" pero ", ".").replace(",", ".").split("."):
        clause_tokens = {w.strip(".,;:¡!¿?\"'()") for w in clause.split()}
        if not clause_tokens:
            continue
        clause_pos = [w for w in clause_tokens if w in _POSITIVE_WORDS]
        clause_neg = [w for w in clause_tokens if w in _NEGATIVE_WORDS]
        if not clause_pos and not clause_neg:
            continue
        for _, keywords in _ASPECT_KEYWORDS.items():
            matched_kw = next((kw for kw in keywords if kw in clause_tokens), None)
            if matched_kw:
                aspect_sent = "positive" if len(clause_pos) >= len(clause_neg) else "negative"
                assessments = [
                    {
                        "text": word,
                        "sentiment": "positive" if word in clause_pos else "negative",
                        "confidence": 0.9,
                    }
                    for word in (clause_pos + clause_neg)
                ]
                aspects.append({
                    "aspect": matched_kw,
                    "sentiment": aspect_sent,
                    "confidence": {"positive": 0.9 if aspect_sent == "positive" else 0.1,
                                   "negative": 0.9 if aspect_sent == "negative" else 0.1},
                    "assessments": assessments,
                })

    return {
        "sentiment": sentiment,
        "confidence": {
            "positive": pos_score,
            "neutral": neu_score,
            "negative": neg_score,
        },
        "aspects": aspects,
        "source": "FALLBACK",
    }


def _simulate_key_phrases(feedback_text: str) -> List[str]:
    """Extrae frases clave simples cuando no hay credenciales de Azure configuradas."""
    lowered = feedback_text.lower()
    found: List[str] = []
    candidates = [
        "espacio de coworking",
        "conexión a internet",
        "internet rápido",
        "atención al cliente",
        "atención del personal",
        "sillas incómodas",
        "instalaciones cómodas",
    ]
    for phrase in candidates:
        if phrase in lowered:
            found.append(phrase)
    if not found:
        words = [
            w.strip(".,;:¡!¿?\"'()")
            for w in feedback_text.split()
            if len(w.strip(".,;:¡!¿?\"'()")) > 4
        ]
        found = list(dict.fromkeys(words))[:5]
    return found


def _simulate_language(feedback_text: str) -> Dict[str, Any]:
    """Detecta idioma básico español/inglés para modo de respaldo local."""
    lowered = f" {feedback_text.lower()} "
    spanish_markers = (" el ", " la ", " los ", " las ", " es ", " pero ", " muy ", " de ", " y ", " que ")
    english_markers = (" the ", " is ", " are ", " and ", " but ", " very ", " good ", " with ")
    es_hits = sum(1 for m in spanish_markers if m in lowered)
    en_hits = sum(1 for m in english_markers if m in lowered)

    if en_hits > es_hits:
        return {"language": "English", "iso6391_name": "en", "confidence": 0.95}
    return {"language": "Spanish", "iso6391_name": "es", "confidence": 0.98}


def extract_aspects(sentiment_result: Any) -> List[Dict[str, Any]]:
    """
    Extrae aspectos específicos y sus evaluaciones (mined_opinions)
    a partir del documento retornado por Azure AI Language.
    """
    aspects: List[Dict[str, Any]] = []
    for sentence in getattr(sentiment_result, "sentences", []) or []:
        for opinion in getattr(sentence, "mined_opinions", []) or []:
            target = opinion.target
            assessments_list: List[Dict[str, Any]] = []
            for assessment in getattr(opinion, "assessments", []) or []:
                assessments_list.append({
                    "text": assessment.text,
                    "sentiment": assessment.sentiment,
                    "confidence": round(
                        max(
                            assessment.confidence_scores.positive,
                            assessment.confidence_scores.negative,
                        ),
                        4,
                    ),
                })

            aspects.append({
                "aspect": target.text,
                "sentiment": target.sentiment,
                "confidence": {
                    "positive": round(target.confidence_scores.positive, 4),
                    "negative": round(target.confidence_scores.negative, 4),
                },
                "assessments": assessments_list,
            })
    return aspects


def analyze_sentiment(feedback_text: str, language: str = "es") -> Dict[str, Any]:
    """
    Analiza el sentimiento general, niveles de confianza y aspectos específicos
    de un comentario de usuario usando Azure AI Language (Opinion Mining).
    """
    text = _validate_feedback_text(feedback_text)
    azure_client = get_azure_client()

    if azure_client is None:
        logger.warning("Credenciales de Azure no configuradas; usando análisis de sentimientos local de respaldo.")
        return _simulate_sentiment(text)

    try:
        response = azure_client.analyze_sentiment(
            documents=[text],
            language=language,
            show_opinion_mining=True,
        )
        result = response[0]
        if result.is_error:
            raise RuntimeError(
                f"Error de Azure AI Language ({result.error.code}): {result.error.message}"
            )

        return {
            "sentiment": result.sentiment,
            "confidence": {
                "positive": round(result.confidence_scores.positive, 4),
                "neutral": round(result.confidence_scores.neutral, 4),
                "negative": round(result.confidence_scores.negative, 4),
            },
            "aspects": extract_aspects(result),
            "source": "AZURE",
        }
    except AzureError as exc:
        if _should_fallback_on_error():
            logger.warning("Error de conexión con Azure AI Language (%s); usando respaldo local.", exc)
            return _simulate_sentiment(text)
        raise


def extract_key_phrases(feedback_text: str, language: str = "es") -> List[str]:
    """Extrae las frases clave más relevantes de un comentario usando Azure AI Language."""
    text = _validate_feedback_text(feedback_text)
    azure_client = get_azure_client()

    if azure_client is None:
        return _simulate_key_phrases(text)

    try:
        response = azure_client.extract_key_phrases(
            documents=[text],
            language=language,
        )
        result = response[0]
        if result.is_error:
            raise RuntimeError(
                f"Error de Azure AI Language ({result.error.code}): {result.error.message}"
            )
        return list(result.key_phrases)
    except AzureError as exc:
        if _should_fallback_on_error():
            logger.warning("Error de conexión con Azure Key Phrases (%s); usando respaldo local.", exc)
            return _simulate_key_phrases(text)
        raise


def detect_language(feedback_text: str) -> Dict[str, Any]:
    """Detecta el idioma principal del comentario usando Azure AI Language."""
    text = _validate_feedback_text(feedback_text)
    azure_client = get_azure_client()

    if azure_client is None:
        return _simulate_language(text)

    try:
        response = azure_client.detect_language(documents=[text])
        result = response[0]
        if result.is_error:
            raise RuntimeError(
                f"Error de Azure AI Language ({result.error.code}): {result.error.message}"
            )
        return {
            "language": result.primary_language.name,
            "iso6391_name": result.primary_language.iso6391_name,
            "confidence": round(result.primary_language.confidence_score, 4),
        }
    except AzureError as exc:
        if _should_fallback_on_error():
            logger.warning("Error de conexión con Azure Detect Language (%s); usando respaldo local.", exc)
            return _simulate_language(text)
        raise


def analyze_feedback(feedback_text: str, language: str = "es") -> Dict[str, Any]:
    """
    Ejecuta el flujo completo del LAB 13 sobre un comentario:
    sentimiento + aspectos, frases clave y detección de idioma.
    """
    sentiment_data = analyze_sentiment(feedback_text, language=language)
    key_phrases = extract_key_phrases(feedback_text, language=language)
    detected_language = detect_language(feedback_text)
    return {
        "sentiment": sentiment_data,
        "key_phrases": key_phrases,
        "language": detected_language,
    }
