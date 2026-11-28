"""
Pruebas unitarias para el cliente de OpenAI y validadores del Taller 6 (LAB 12).
Utiliza pytest y unittest.mock para validar llamadas asíncronas, esquemas y lógica de negocio.
"""

import json
from unittest.mock import AsyncMock, MagicMock, patch
import pytest

from ai_service.openai_client import (
    recommend_space,
    generate_space_description,
    analyze_booking_pattern,
)
from ai_service.validators import (
    verify_recommendation,
    verify_space_description,
    verify_booking_analysis,
)


@pytest.fixture
def sample_user_preferences():
    return {
        "need": "Sala de reuniones",
        "hours": 3,
        "budget": 150000,
        "people": 5,
        "notes": "Buena conexión a internet",
    }


@pytest.fixture
def sample_available_spaces():
    return [
        {
            "id": "ESP001",
            "name": "Sala Ejecutiva",
            "capacity": 6,
            "price_per_hour": 40000,
            "wifi": True,
        },
        {
            "id": "ESP002",
            "name": "Oficina Privada",
            "capacity": 2,
            "price_per_hour": 25000,
            "wifi": True,
        },
    ]


@pytest.fixture
def sample_usage_data():
    return [
        {"space_id": "ESP001", "hour": 10, "bookings": 8},
        {"space_id": "ESP001", "hour": 14, "bookings": 5},
        {"space_id": "ESP002", "hour": 10, "bookings": 1},
    ]


@pytest.mark.asyncio
async def test_recommend_space_mocked(sample_user_preferences, sample_available_spaces):
    """Verifica que recommend_space invoque a AsyncOpenAI con los parámetros y formato correctos."""
    mock_payload = {
        "recommended_space_id": "ESP001",
        "confidence": 0.96,
        "reasoning": "Cumple con la capacidad de 6 personas y el presupuesto de $120.000.",
        "alternatives": ["ESP002"],
        "tips": ["Llegar 10 minutos antes", "Solicitar proyector si es necesario"]
    }
    mock_response = MagicMock()
    mock_response.choices = [
        MagicMock(message=MagicMock(content=json.dumps(mock_payload)))
    ]

    with patch.dict("os.environ", {"OPENAI_API_KEY": "sk-real-test-key-12345"}), \
         patch("ai_service.openai_client.client.chat.completions.create", new_callable=AsyncMock) as mock_create:
        
        mock_create.return_value = mock_response
        result = await recommend_space(sample_user_preferences, sample_available_spaces)

        assert result == mock_payload
        assert mock_create.called
        call_kwargs = mock_create.call_args.kwargs
        assert call_kwargs["model"] == "gpt-4o-mini"
        assert call_kwargs["temperature"] == 0.3
        assert call_kwargs["response_format"] == {"type": "json_object"}
        assert any(m["role"] == "system" for m in call_kwargs["messages"])


@pytest.mark.asyncio
async def test_generate_space_description_mocked(sample_available_spaces):
    """Verifica que generate_space_description invoque a AsyncOpenAI con temperatura 0.7 y max_tokens 150."""
    expected_desc = "Sala Ejecutiva es el espacio ideal para reuniones corporativas y sesiones de trabajo dinámicas."
    mock_response = MagicMock()
    mock_response.choices = [
        MagicMock(message=MagicMock(content=f"  {expected_desc}  "))
    ]

    with patch.dict("os.environ", {"OPENAI_API_KEY": "sk-real-test-key-12345"}), \
         patch("ai_service.openai_client.client.chat.completions.create", new_callable=AsyncMock) as mock_create:
        
        mock_create.return_value = mock_response
        result = await generate_space_description(sample_available_spaces[0])

        assert result == expected_desc
        assert mock_create.called
        call_kwargs = mock_create.call_args.kwargs
        assert call_kwargs["model"] == "gpt-4o-mini"
        assert call_kwargs["temperature"] == 0.7
        assert call_kwargs["max_tokens"] == 150


@pytest.mark.asyncio
async def test_analyze_booking_pattern_mocked(sample_usage_data):
    """Verifica que analyze_booking_pattern procese hasta 20 registros y devuelva JSON estructurado."""
    mock_payload = {
        "peak_hours": [10, 14],
        "underutilized_spaces": ["ESP002"],
        "recommendations": ["Ajustar tarifas en horarios valle"],
        "predicted_demand_next_week": "media"
    }
    mock_response = MagicMock()
    mock_response.choices = [
        MagicMock(message=MagicMock(content=json.dumps(mock_payload)))
    ]

    with patch.dict("os.environ", {"OPENAI_API_KEY": "sk-real-test-key-12345"}), \
         patch("ai_service.openai_client.client.chat.completions.create", new_callable=AsyncMock) as mock_create:
        
        mock_create.return_value = mock_response
        result = await analyze_booking_pattern(sample_usage_data)

        assert result == mock_payload
        assert mock_create.called
        call_kwargs = mock_create.call_args.kwargs
        assert call_kwargs["temperature"] == 0.3
        assert call_kwargs["response_format"] == {"type": "json_object"}


def test_validator_recommendation_success(sample_user_preferences, sample_available_spaces):
    """Verifica que una recomendación válida pase todas las validaciones de negocio."""
    good_recommendation = {
        "recommended_space_id": "ESP001",
        "confidence": 0.95,
        "reasoning": "Espacio con suficiente capacidad y precio adecuado",
        "alternatives": ["ESP002"],
        "tips": ["Tip 1", "Tip 2"]
    }
    is_valid, errors = verify_recommendation(good_recommendation, sample_user_preferences, sample_available_spaces)
    assert is_valid is True
    assert len(errors) == 0


def test_validator_recommendation_invalid_id(sample_user_preferences, sample_available_spaces):
    """Comprueba detección de identificador no existente."""
    bad_rec = {
        "recommended_space_id": "ESP999",
        "confidence": 0.95,
        "reasoning": "Espacio inexistente",
        "alternatives": [],
        "tips": []
    }
    is_valid, errors = verify_recommendation(bad_rec, sample_user_preferences, sample_available_spaces)
    assert is_valid is False
    assert any("no existe" in err for err in errors)


def test_validator_recommendation_insufficient_capacity(sample_available_spaces):
    """Comprueba detección de capacidad insuficiente."""
    prefs = {"hours": 2, "budget": 100000, "people": 10}  # ESP001 solo tiene 6
    bad_rec = {
        "recommended_space_id": "ESP001",
        "confidence": 0.8,
        "reasoning": "Espacio muy pequeño",
        "alternatives": [],
        "tips": []
    }
    is_valid, errors = verify_recommendation(bad_rec, prefs, sample_available_spaces)
    assert is_valid is False
    assert any("Capacidad insuficiente" in err for err in errors)


def test_validator_recommendation_budget_exceeded(sample_available_spaces):
    """Comprueba detección de costo que supera el presupuesto del usuario."""
    prefs = {"hours": 5, "budget": 50000, "people": 2}  # ESP001 cuesta 5 * 40000 = 200000 > 50000
    bad_rec = {
        "recommended_space_id": "ESP001",
        "confidence": 0.8,
        "reasoning": "Espacio costoso",
        "alternatives": [],
        "tips": []
    }
    is_valid, errors = verify_recommendation(bad_rec, prefs, sample_available_spaces)
    assert is_valid is False
    assert any("Presupuesto excedido" in err for err in errors)


def test_validator_space_description():
    """Valida los chequeos de longitud y formato de descripciones."""
    space = {"name": "Sala Ejecutiva"}
    ok_desc = "Sala moderna y equipada para profesionales."
    assert verify_space_description(ok_desc, space)[0] is True
    assert verify_space_description("", space)[0] is False


def test_validator_booking_analysis(sample_usage_data):
    """Valida la estructura del análisis de demanda y horarios pico."""
    valid_analysis = {
        "peak_hours": [10, 14],
        "underutilized_spaces": ["ESP002"],
        "recommendations": ["Descuentos en mañanas"],
        "predicted_demand_next_week": "alta"
    }
    assert verify_booking_analysis(valid_analysis, sample_usage_data)[0] is True

    invalid_analysis = {
        "peak_hours": [10],
        "underutilized_spaces": ["ESP002"],
        "recommendations": [],
        "predicted_demand_next_week": "desconocida"  # no es alta/media/baja
    }
    is_valid, errors = verify_booking_analysis(invalid_analysis, sample_usage_data)
    assert is_valid is False
    assert any("alta" in err for err in errors)
