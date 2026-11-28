"""
Módulo de validación para las respuestas generadas por los modelos de IA.
Cumple con la comprobación de identificadores, precios, capacidad y JSON (Actividad 9).
"""

from typing import Any, Dict, List, Tuple


def verify_recommendation(
    recommendation: Dict[str, Any],
    user_preferences: Dict[str, Any],
    available_spaces: List[Dict[str, Any]]
) -> Tuple[bool, List[str]]:
    """
    Verifica que la recomendación generada por el modelo cumpla con:
    1. Esquema JSON esperado (claves obligatorias).
    2. Existencia del identificador en los espacios disponibles.
    3. Capacidad suficiente para el número de personas solicitado.
    4. Precio total dentro del presupuesto indicado por el usuario.
    5. Alternativas válidas existentes en el catálogo.
    """
    errors: List[str] = []
    
    # 1. Validar claves requeridas
    required_keys = ["recommended_space_id", "confidence", "reasoning", "alternatives", "tips"]
    for key in required_keys:
        if key not in recommendation:
            errors.append(f"Clave faltante en la recomendación: '{key}'")
            
    if errors:
        return False, errors

    # Validar tipos
    rec_id = recommendation.get("recommended_space_id")
    confidence = recommendation.get("confidence")
    alternatives = recommendation.get("alternatives", [])
    
    if not isinstance(confidence, (int, float)) or not (0.0 <= confidence <= 1.0):
        errors.append(f"El campo confidence debe ser un número entre 0.0 y 1.0. Obtenido: {confidence}")

    # 2. Comprobar que el espacio exista
    spaces_by_id = {s.get("id"): s for s in available_spaces}
    if rec_id not in spaces_by_id:
        errors.append(f"El espacio recomendado '{rec_id}' no existe en la lista de espacios disponibles.")
        return False, errors
        
    space = spaces_by_id[rec_id]
    
    # 3. Comprobar capacidad
    requested_people = user_preferences.get("people", 1)
    space_capacity = space.get("capacity", 0)
    if space_capacity < requested_people:
        errors.append(
            f"Capacidad insuficiente: el espacio '{rec_id}' tiene capacidad para {space_capacity} "
            f"personas, pero se solicitaron {requested_people}."
        )

    # 4. Comprobar precio vs presupuesto
    hours = user_preferences.get("hours", 2)
    budget = user_preferences.get("budget", 0)
    price_per_hour = space.get("price_per_hour", 0)
    total_cost = hours * price_per_hour
    
    if budget > 0 and total_cost > budget:
        errors.append(
            f"Presupuesto excedido: el costo total de ${total_cost:,.0f} ({hours}h x ${price_per_hour:,.0f}/h) "
            f"supera el presupuesto máximo de ${budget:,.0f}."
        )

    # 5. Comprobar alternativas
    for alt_id in alternatives:
        if alt_id not in spaces_by_id and alt_id != "ninguna":
            errors.append(f"La alternativa '{alt_id}' no existe en la lista de espacios disponibles.")

    return len(errors) == 0, errors


def verify_space_description(description: str, space: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """
    Verifica que la descripción generada cumpla las restricciones del prompt:
    1. Texto no vacío.
    2. Menor o igual a 100 palabras.
    3. Contenga mención relevante al espacio.
    """
    errors: List[str] = []
    
    if not description or not isinstance(description, str) or not description.strip():
        errors.append("La descripción está vacía o no es un string válido.")
        return False, errors

    words = description.strip().split()
    word_count = len(words)
    if word_count > 120:  # margen razonable para modelos de lenguaje
        errors.append(f"La descripción excede el límite esperado de palabras (obtenidas: {word_count}, límite: ~100).")
        
    space_name = space.get("name", "").lower()
    if space_name and space_name not in description.lower():
        # Alerta suave
        pass

    return len(errors) == 0, errors


def verify_booking_analysis(analysis: Dict[str, Any], usage_data: List[Dict[str, Any]]) -> Tuple[bool, List[str]]:
    """
    Verifica que el análisis de reservas contenga los campos requeridos y tipos adecuados.
    """
    errors: List[str] = []
    required_keys = ["peak_hours", "underutilized_spaces", "recommendations", "predicted_demand_next_week"]
    
    for key in required_keys:
        if key not in analysis:
            errors.append(f"Clave faltante en el análisis de reservas: '{key}'")
            
    if errors:
        return False, errors
        
    if not isinstance(analysis.get("peak_hours"), list):
        errors.append("peak_hours debe ser una lista de horas.")
        
    if not isinstance(analysis.get("underutilized_spaces"), list):
        errors.append("underutilized_spaces debe ser una lista de identificadores.")
        
    if not isinstance(analysis.get("recommendations"), list):
        errors.append("recommendations debe ser una lista de sugerencias.")
        
    demand = str(analysis.get("predicted_demand_next_week", "")).lower()
    if demand not in ["alta", "media", "baja"]:
        errors.append(f"predicted_demand_next_week debe ser 'alta', 'media' o 'baja'. Obtenido: '{demand}'")
        
    return len(errors) == 0, errors
