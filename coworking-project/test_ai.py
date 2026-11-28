"""
Archivo de pruebas y verificación de las funciones de Inteligencia Artificial (OpenAI)
Taller 6 / Lab 12 - Coworking Smart Recommendations con espacios en Base de Datos.
"""

import asyncio
import json
from ai_service.openai_client import (
    recommend_space,
    generate_space_description,
    analyze_booking_pattern
)
from ai_service.validators import (
    verify_recommendation,
    verify_space_description,
    verify_booking_analysis
)
from ai_service.spaces_db import (
    get_all_spaces,
    get_space_by_id,
    get_historical_bookings_from_db
)


async def main():
    print("=" * 75)
    print("INICIANDO PRUEBAS DE SERVICIO DE IA - COWORKING CON BASE DE DATOS (LAB 12)")
    print("=" * 75)

    # 1. Consultar espacios existentes en la Base de Datos
    db_spaces = get_all_spaces(only_available=True)
    print(f"\n>> [BASE DE DATOS]: {len(db_spaces)} espacios cargados desde la BD:")
    for s in db_spaces:
        print(f"   • [{s['id']}] {s['name']} | Cap: {s['capacity']} pers | ${s['price_per_hour']:,.0f}/h | Tipo: {s.get('space_type')}")

    # 2. Preferencias del usuario para prueba
    preferences = {
        "need": "Reunión ejecutiva y presentación con clientes",
        "hours": 3,
        "budget": 150000,
        "people": 5,
        "notes": "Buena conexión a internet y pantalla"
    }

    # ----------------------------------------------------
    # Prueba 1: Recomendar espacio usando catálogo de la BD
    # ----------------------------------------------------
    print("\n[1/3] Ejecutando recommend_space() con espacios de la BD...")
    recommendation = await recommend_space(preferences, db_spaces)
    print("RECOMENDACIÓN DE LA IA:")
    print(json.dumps(recommendation, indent=2, ensure_ascii=False))

    # Verificación de resultados (Actividad 9)
    valid_rec, rec_errors = verify_recommendation(recommendation, preferences, db_spaces)
    if valid_rec:
        print(">> [VERIFICACIÓN OK]: Espacio recomendado existe en la BD, cumple capacidad y no supera presupuesto.")
    else:
        print(">> [VERIFICACIÓN FALLIDA]:", rec_errors)

    # ----------------------------------------------------
    # Prueba 2: Generar descripción comercial para un espacio de la BD
    # ----------------------------------------------------
    target_space_id = "ESP005"  # Espacio Creativo Brainstorm
    target_space = get_space_by_id(target_space_id) or db_spaces[0]
    print(f"\n[2/3] Generando descripción comercial para '{target_space['name']}' ({target_space['id']})...")
    description = await generate_space_description(target_space)
    print("DESCRIPCIÓN COMERCIAL:")
    print(description)

    # Verificación de descripción (Actividad 9)
    valid_desc, desc_errors = verify_space_description(description, target_space)
    if valid_desc:
        print(f">> [VERIFICACIÓN OK]: Descripción generada ({len(description.split())} palabras) dentro de los límites.")
    else:
        print(">> [VERIFICACIÓN FALLIDA]:", desc_errors)

    # ----------------------------------------------------
    # Prueba 3: Analizar patrones con histórico de la BD
    # ----------------------------------------------------
    print("\n[3/3] Consultando histórico de reservas de la BD y analizando patrones...")
    usage_data = get_historical_bookings_from_db()
    print(f">> [BASE DE DATOS]: {len(usage_data)} registros de ocupación obtenidos:")
    for u in usage_data[:5]:
        print(f"   • Espacio: {u['space_id']} | Hora: {u['hour']}:00 | Reservas: {u['bookings']}")

    analysis = await analyze_booking_pattern(usage_data)
    print("\nANÁLISIS DE LA IA:")
    print(json.dumps(analysis, indent=2, ensure_ascii=False))

    # Verificación de análisis (Actividad 9)
    valid_analysis, analysis_errors = verify_booking_analysis(analysis, usage_data)
    if valid_analysis:
        print(">> [VERIFICACIÓN OK]: Insights estructurados de horas pico, subutilización y proyección generados.")
    else:
        print(">> [VERIFICACIÓN FALLIDA]:", analysis_errors)

    print("\n" + "=" * 75)
    print("TODAS LAS PRUEBAS DE IA CON ESPACIOS DE LA BD SE EJECUTARON EXITOSAMENTE")
    print("=" * 75)


if __name__ == "__main__":
    asyncio.run(main())
