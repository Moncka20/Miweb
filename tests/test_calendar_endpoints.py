"""
Pruebas unitarias y de integración para el Calendario de Espacios y Asignaciones
con Valores Adicionales (Taller 6 / Lab 12).
"""

from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_get_assignments_calendar():
    """Verifica que el endpoint GET /api/v1/assignments liste las asignaciones del calendario."""
    response = client.get("/api/v1/assignments?month=11&year=2026")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 1
    sample = data[0]
    assert "id" in sample
    assert "space_id" in sample
    assert "assignment_date" in sample
    assert "base_price" in sample
    assert "additional_value" in sample
    assert "total_price" in sample


def test_create_assignment_with_additional_value():
    """Verifica la asignación de un espacio en un día con valor adicional opcional."""
    payload = {
        "space_id": "ESP001",
        "assignment_date": "2026-11-25",
        "start_time": "10:00",
        "hours": 3,
        "user_email": "test.user@empresa.com",
        "additional_value": 45000.0,
        "additional_value_concept": "Servicio de Catering y Estación de Café",
        "notes": "Presentación comercial a inversionistas"
    }
    response = client.post("/api/v1/assignments", json=payload)
    assert response.status_code == 201
    created = response.json()
    assert created["space_id"] == "ESP001"
    assert created["assignment_date"] == "2026-11-25"
    assert created["hours"] == 3
    # ESP001 cuesta 40.000/h -> 3 * 40.000 = 120.000 base
    assert created["base_price"] == 120000.0
    assert created["additional_value"] == 45000.0
    assert created["additional_value_concept"] == "Servicio de Catering y Estación de Café"
    # Total = 120.000 + 45.000 = 165.000
    assert created["total_price"] == 165000.0


def test_update_assignment_additional_value():
    """Verifica la modificación del valor adicional de una asignación existente."""
    # 1. Crear una asignación base sin valor extra
    payload = {
        "space_id": "ESP002",
        "assignment_date": "2026-11-29",
        "start_time": "14:00",
        "hours": 2,
        "user_email": "auditor@empresa.com",
        "additional_value": 0.0,
        "additional_value_concept": ""
    }
    create_res = client.post("/api/v1/assignments", json=payload)
    assert create_res.status_code == 201
    asgn_id = create_res.json()["id"]

    # 2. Modificar el valor adicional ingresando a la asignación
    update_payload = {
        "additional_value": 35000.0,
        "additional_value_concept": "Alquiler de Pantalla Extra y Monitor 4K"
    }
    patch_res = client.patch(f"/api/v1/assignments/{asgn_id}/additional-value", json=update_payload)
    assert patch_res.status_code == 200
    updated = patch_res.json()
    assert updated["id"] == asgn_id
    assert updated["additional_value"] == 35000.0
    assert updated["additional_value_concept"] == "Alquiler de Pantalla Extra y Monitor 4K"
    # ESP002 cuesta 25.000/h -> 2 * 25.000 = 50.000 base + 35.000 extra = 85.000
    assert updated["total_price"] == 85000.0


def test_delete_assignment():
    """Verifica la cancelación y eliminación de una asignación."""
    payload = {
        "space_id": "ESP003",
        "assignment_date": "2026-11-30",
        "start_time": "11:00",
        "hours": 1,
        "user_email": "temp@empresa.com"
    }
    create_res = client.post("/api/v1/assignments", json=payload)
    asgn_id = create_res.json()["id"]

    del_res = client.delete(f"/api/v1/assignments/{asgn_id}")
    assert del_res.status_code == 200
    assert del_res.json()["deleted"] is True
