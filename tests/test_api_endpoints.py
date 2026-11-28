"""
Pruebas para los endpoints FastAPI de Coworking AI Assistant y Base de Datos (main.py y fastapi_auth.py).
"""

from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_api_health():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"


def test_api_list_spaces_from_db():
    """Verifica que el endpoint GET /api/v1/spaces retorne los espacios de la BD."""
    response = client.get("/api/v1/spaces")
    assert response.status_code == 200
    spaces = response.json()
    assert len(spaces) >= 10
    ids = [s["id"] for s in spaces]
    assert "ESP001" in ids
    assert "ESP005" in ids
    assert "ESP010" in ids


def test_api_create_space_in_db():
    """Verifica el registro de un nuevo espacio en la BD."""
    new_space = {
        "id": "ESP099",
        "name": "Sala de Innovación Quantum",
        "capacity": 10,
        "price_per_hour": 60000.0,
        "wifi": True,
        "space_type": "SALA_CREATIVA",
        "description": "Sala equipada con pantallas interactivas.",
        "is_available": True
    }
    response = client.post("/api/v1/spaces", json=new_space)
    assert response.status_code == 201
    data = response.json()
    assert data["id"] == "ESP099"

    # Verificar que aparece en el listado
    get_res = client.get("/api/v1/spaces")
    assert any(s["id"] == "ESP099" for s in get_res.json())


def test_api_recommend_space_from_db_automatic():
    """Verifica recomendación automática consultando la BD sin enviar available_spaces."""
    payload = {
        "user_preferences": {
            "need": "Reunión de equipo ágil",
            "hours": 2,
            "budget": 120000,
            "people": 4,
            "notes": "Pared para post-its"
        }
        # Sin available_spaces -> debe tomar los de la BD
    }
    with patch("ai_service.router.recommend_space", new_callable=AsyncMock) as mock_rec:
        mock_rec.return_value = {
            "recommended_space_id": "ESP005",
            "confidence": 0.94,
            "reasoning": "El Espacio Creativo Brainstorm cuenta con capacidad para 8 personas y se ajusta al presupuesto.",
            "alternatives": ["ESP001"],
            "tips": ["Llevar marcadores de pizarra"]
        }
        response = client.post("/api/v1/recommend-space", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["source"] == "DATABASE"
        assert data["evaluated_spaces_count"] >= 10
        assert data["recommended_space_id"] == "ESP005"
        assert data["verification"]["is_valid"] is True


def test_api_generate_description_by_space_id():
    """Verifica generación de descripción usando únicamente el ID del espacio en la BD."""
    payload = {
        "space_id": "ESP004"
    }
    with patch("ai_service.router.generate_space_description", new_callable=AsyncMock) as mock_desc:
        mock_desc.return_value = "Sala de Juntas Corporativa ofrece elegancia y tecnología para reuniones empresariales de alto impacto."
        response = client.post("/api/v1/generate-description", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["space_id"] == "ESP004"
        assert "Corporativa" in data["description"]
        assert data["verification"]["is_valid"] is True


def test_api_analyze_pattern_from_db_automatic():
    """Verifica análisis de patrones tomando automáticamente las órdenes de la BD."""
    payload = {}  # Sin usage_data -> toma histórico de órdenes
    with patch("ai_service.router.analyze_booking_pattern", new_callable=AsyncMock) as mock_pattern:
        mock_pattern.return_value = {
            "peak_hours": [10, 14],
            "underutilized_spaces": ["ESP002"],
            "recommendations": ["Ajustar tarifas en horas valle"],
            "predicted_demand_next_week": "alta"
        }
        response = client.post("/api/v1/analyze-booking-pattern", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["source"] == "DATABASE"
        assert "peak_hours" in data
        assert data["verification"]["is_valid"] is True


def test_api_coworking_ui():
    """Verifica que el endpoint /coworking y /ui sirvan la interfaz gráfica."""
    response = client.get("/coworking")
    assert response.status_code == 200
    assert "Coworking AI Studio" in response.text

    ui_res = client.get("/ui")
    assert ui_res.status_code == 200
    assert "Coworking AI Studio" in ui_res.text
