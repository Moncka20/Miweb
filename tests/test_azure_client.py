"""
Pruebas unitarias y de integración para el Taller 7 (LAB 13 + LAB 14 + SAM CLI / Mangum).
"""

import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import pytest
from fastapi.testclient import TestClient

from ai_service.azure_client import (
    analyze_sentiment,
    detect_language,
    extract_aspects,
    extract_key_phrases,
)
from ai_service.validators import verify_feedback_analysis
from lambda_handler import handler
from main import app

client = TestClient(app)


def _build_mock_sentiment_doc():
    assessment_fast = SimpleNamespace(
        text="rápida",
        sentiment="positive",
        confidence_scores=SimpleNamespace(positive=0.98, negative=0.02),
    )
    opinion_internet = SimpleNamespace(
        target=SimpleNamespace(
            text="conexión a internet",
            sentiment="positive",
            confidence_scores=SimpleNamespace(positive=0.95, negative=0.05),
        ),
        assessments=[assessment_fast],
    )
    sentence = SimpleNamespace(mined_opinions=[opinion_internet])
    return SimpleNamespace(
        is_error=False,
        sentiment="mixed",
        confidence_scores=SimpleNamespace(positive=0.55, neutral=0.05, negative=0.40),
        sentences=[sentence],
    )


def test_azure_client_mocked_sentiment_aspects_phrases_language():
    """Verifica el flujo completo del SDK de Azure AI Language usando mocks."""
    mock_sdk_client = MagicMock()
    mock_sdk_client.analyze_sentiment.return_value = [_build_mock_sentiment_doc()]
    mock_sdk_client.extract_key_phrases.return_value = [
        SimpleNamespace(is_error=False, key_phrases=["conexión a internet", "atención al cliente"])
    ]
    mock_sdk_client.detect_language.return_value = [
        SimpleNamespace(
            is_error=False,
            primary_language=SimpleNamespace(name="Spanish", iso6391_name="es", confidence_score=0.99),
        )
    ]

    with patch("ai_service.azure_client.get_azure_client", return_value=mock_sdk_client):
        sentiment = analyze_sentiment("Excelente conexión a internet pero atención lenta.")
        phrases = extract_key_phrases("Excelente conexión a internet pero atención lenta.")
        lang = detect_language("Excelente conexión a internet pero atención lenta.")

    assert sentiment["sentiment"] == "mixed"
    assert sentiment["source"] == "AZURE"
    assert sentiment["confidence"]["positive"] == 0.55
    assert len(sentiment["aspects"]) == 1
    assert sentiment["aspects"][0]["aspect"] == "conexión a internet"
    assert sentiment["aspects"][0]["assessments"][0]["text"] == "rápida"
    assert phrases == ["conexión a internet", "atención al cliente"]
    assert lang == {"language": "Spanish", "iso6391_name": "es", "confidence": 0.99}

    mock_sdk_client.analyze_sentiment.assert_called_once()
    assert mock_sdk_client.analyze_sentiment.call_args.kwargs["show_opinion_mining"] is True
    assert mock_sdk_client.analyze_sentiment.call_args.kwargs["language"] == "es"


def test_azure_client_fallback_without_credentials():
    """Comprueba el respaldo local determinista cuando no hay credenciales de Azure."""
    with patch.dict("os.environ", {"AZURE_ENDPOINT": "", "AZURE_KEY": ""}, clear=False):
        sentiment = analyze_sentiment(
            "El espacio de coworking es excelente, pero las sillas son incómodas."
        )
        phrases = extract_key_phrases("El espacio de coworking tiene internet rápido.")
        lang = detect_language("El espacio es muy bueno y cómodo.")

    assert sentiment["source"] == "FALLBACK"
    assert sentiment["sentiment"] == "mixed"
    assert isinstance(phrases, list) and len(phrases) > 0
    assert lang["iso6391_name"] == "es"


def test_azure_client_empty_text_raises():
    """Valida rechazo de comentarios vacíos."""
    with pytest.raises(ValueError, match="vacío"):
        analyze_sentiment("   ")


def test_azure_client_sdk_error_raises():
    """Verifica que si Azure retorna un documento con error se propague RuntimeError."""
    mock_sdk_client = MagicMock()
    mock_sdk_client.analyze_sentiment.return_value = [
        SimpleNamespace(
            is_error=True,
            error=SimpleNamespace(code="InvalidRequest", message="Texto inválido"),
        )
    ]
    with patch("ai_service.azure_client.get_azure_client", return_value=mock_sdk_client):
        with pytest.raises(RuntimeError, match="InvalidRequest"):
            analyze_sentiment("Texto de prueba")


def test_extract_aspects_empty_sentences():
    """Verifica extracción de aspectos cuando no hay oraciones con opiniones."""
    doc = SimpleNamespace(sentences=[])
    assert extract_aspects(doc) == []


def test_validator_feedback_analysis():
    """Verifica la validación estructural del resultado de análisis de comentarios."""
    valid_payload = {
        "sentiment": {
            "sentiment": "positive",
            "confidence": {"positive": 0.91, "neutral": 0.06, "negative": 0.03},
            "aspects": [],
        },
        "key_phrases": ["internet rápido"],
        "language": {"language": "Spanish", "iso6391_name": "es", "confidence": 0.99},
    }
    ok, errors = verify_feedback_analysis(valid_payload)
    assert ok is True
    assert errors == []

    bad_payload = {
        "sentiment": {
            "sentiment": "desconocido",
            "confidence": {"positive": 1.5, "neutral": 0.0, "negative": 0.0},
            "aspects": [],
        },
        "key_phrases": "no-es-lista",
        "language": {},
    }
    ok_bad, errors_bad = verify_feedback_analysis(bad_payload)
    assert ok_bad is False
    assert len(errors_bad) >= 3


def test_api_analyze_feedback_endpoints():
    """Verifica los endpoints POST /api/v1/analyze-feedback y /ai/analyze-feedback."""
    payload = {
        "text": "El espacio es excelente, tiene internet rápido, pero la atención es lenta.",
        "space_id": "ESP001",
        "user_email": "privado@ejemplo.com",
    }
    with patch("ai_service.router.analyze_sentiment") as mock_sent, \
         patch("ai_service.router.extract_key_phrases") as mock_phrases, \
         patch("ai_service.router.detect_language") as mock_lang:
        mock_sent.return_value = {
            "sentiment": "mixed",
            "confidence": {"positive": 0.5, "neutral": 0.1, "negative": 0.4},
            "aspects": [{"aspect": "internet", "sentiment": "positive", "confidence": {}, "assessments": []}],
            "source": "AZURE",
        }
        mock_phrases.return_value = ["internet rápido"]
        mock_lang.return_value = {"language": "Spanish", "iso6391_name": "es", "confidence": 0.99}

        res_v1 = client.post("/api/v1/analyze-feedback", json=payload)
        assert res_v1.status_code == 200
        data = res_v1.json()
        assert data["space_id"] == "ESP001"
        assert data["source"] == "AZURE"
        assert data["sentiment"]["sentiment"] == "mixed"
        assert data["verification"]["is_valid"] is True
        assert "user_email" not in json.dumps(data)

        res_alias = client.post("/ai/analyze-feedback", json={"text": "Buen servicio"})
        assert res_alias.status_code == 200


def test_sam_mangum_lambda_handler_analyze_feedback():
    """Simula una invocación de API Gateway / SAM CLI a través de Mangum."""
    api_gateway_event = {
        "resource": "/{proxy+}",
        "path": "/api/v1/analyze-feedback",
        "httpMethod": "POST",
        "headers": {"Content-Type": "application/json"},
        "multiValueHeaders": {"Content-Type": ["application/json"]},
        "queryStringParameters": None,
        "multiValueQueryStringParameters": None,
        "pathParameters": {"proxy": "api/v1/analyze-feedback"},
        "stageVariables": None,
        "requestContext": {
            "resourceId": "test",
            "resourcePath": "/{proxy+}",
            "httpMethod": "POST",
            "path": "/Prod/api/v1/analyze-feedback",
            "protocol": "HTTP/1.1",
            "stage": "Prod",
            "requestId": "test-req-id",
            "identity": {"sourceIp": "127.0.0.1"},
        },
        "body": json.dumps({
            "text": "El espacio es excelente y el internet muy rápido.",
            "space_id": "ESP001",
        }),
        "isBase64Encoded": False,
    }

    with patch.dict("os.environ", {"AZURE_ENDPOINT": "", "AZURE_KEY": ""}, clear=False):
        response = handler(api_gateway_event, {})

    assert response["statusCode"] == 200
    body = json.loads(response["body"])
    assert body["space_id"] == "ESP001"
    assert body["sentiment"]["sentiment"] == "positive"
    assert body["verification"]["is_valid"] is True
