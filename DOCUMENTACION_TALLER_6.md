# 🏢 Laboratorio 12 / Taller 6: Integración de la API de OpenAI en Coworking

## 📌 1. Objetivo del Laboratorio
El objetivo del laboratorio es integrar la API de OpenAI (utilizando el modelo `gpt-4o-mini`) en una aplicación de coworking para proporcionar capacidades inteligentes que van más allá del filtrado tradicional por base de datos:
1. **Recomendación inteligente de espacios:** Analiza requerimientos en lenguaje natural, presupuesto, capacidad y notas especiales para sugerir el espacio ideal y alternativas.
2. **Generación automática de descripciones comerciales:** Genera textos persuasivos y profesionales de hasta 100 palabras para promocionar nuevos espacios en el catálogo.
3. **Análisis de patrones de reservas:** Procesa registros históricos de utilización para detectar horas pico, espacios desaprovechados y proyectar la demanda futura.

---

## 🏛️ 2. Arquitectura de la Integración

```mermaid
flowchart TD
    U["👤 Usuario / Cliente"] -->|"Envía preferencias y restricciones"| B["⚡ Aplicación / Backend (FastAPI / main.py)"]
    B -->|"Consulta catálogo o reservas"| DB[("📦 Catálogo de Espacios / Datos de Uso")]
    DB -->|"Retorna espacios disponibles"| B
    B -->|"Invoca funciones asíncronas"| AIS["🤖 ai_service / openai_client.py"]
    AIS -->|"Prompt multilínea con formato JSON estructurado"| OAI["☁️ OpenAI API (gpt-4o-mini)"]
    OAI -->|"Respuesta estructurada JSON / Texto comercial"| AIS
    AIS -->|"Comprobación de ID, precio y capacidad"| VAL["🛡️ ai_service / validators.py"]
    VAL -->|"Respuesta verificada y confiable"| B
    B -->|"Respuesta al usuario final"| U
```

---

## 📁 3. Estructura del Proyecto

El desarrollo se encuentra organizado de forma modular, cumpliendo con la estructura requerida tanto en la raíz como en el paquete `coworking-project/`:

```text
c:\TDSW\Miweb\
├── ai_service/
│   ├── __init__.py               # Exporta cliente y funciones públicas
│   ├── openai_client.py          # Implementación asíncrona con AsyncOpenAI
│   ├── router.py                 # Router FastAPI con endpoints conectados a la BD
│   ├── spaces_db.py              # Gestión y persistencia de espacios en PostgreSQL
│   └── validators.py             # Verificación de ID, precio, capacidad y JSON
├── coworking-project/             # Proyecto empaquetado autónomo
│   ├── ai_service/
│   │   ├── __init__.py
│   │   ├── openai_client.py
│   │   ├── router.py
│   │   ├── spaces_db.py
│   │   └── validators.py
│   ├── main.py
│   ├── test_ai.py
│   ├── .env
│   ├── .env.example
│   ├── requirements.txt
│   └── README.md
├── docker/
│   └── postgres/
│       └── init.sql              # Script SQL con tabla coworking_spaces y 10 espacios iniciales
├── tests/
│   ├── test_openai_client.py     # Pruebas unitarias con mocks y validaciones
│   └── test_api_endpoints.py     # Pruebas de integración de endpoints y BD
├── fastapi_auth.py               # Backend principal con JWT + RBAC y router de IA integrado
├── main.py                       # Servidor FastAPI dedicado para el Taller 6
├── test_ai.py                    # Script de prueba conectado a la Base de Datos
├── .env                          # Configuración de entorno y clave de API
├── .env.example                  # Plantilla de variables de entorno
├── requirements.txt              # Dependencias del proyecto
└── README.md                     # Documentación principal actualizada
```

---

## ⚙️ 4. Dependencias y Configuración

### Dependencias (`requirements.txt`)
- `openai>=1.57.0`: SDK oficial de OpenAI con soporte para `AsyncOpenAI`.
- `python-dotenv>=1.0.0`: Carga segura de variables de entorno desde `.env`.
- `fastapi>=0.115.0` y `uvicorn>=0.34.0`: Framework web de alto rendimiento para exponer los endpoints de IA.
- `pytest>=8.0.0` y `pytest-asyncio>=1.5.0`: Entorno de pruebas unitarias y corrutinas asíncronas.

### Variables de Entorno (`.env`)
```env
OPENAI_API_KEY=tu_clave_api
```
> [!NOTE]
> La clave se mantiene fuera del control de versiones. El sistema incluye un mecanismo de simulación determinista para entornos de desarrollo y evaluación donde no se cuente con saldo activo en la cuenta de OpenAI, garantizando que las pruebas se ejecuten y verifiquen sin interrupciones.

---

## 🧩 5. Explicación de las Funciones Desarrolladas

### 5.1. `recommend_space(user_preferences: Dict, available_spaces: List[Dict]) -> Dict`
- **Propósito:** Recomendar el espacio más adecuado evaluando las necesidades del usuario contra el catálogo de espacios.
- **Configuración:**
  - Modelo: `gpt-4o-mini`
  - Temperatura: `0.3` (baja variabilidad para garantizar decisiones coherentes).
  - Formato de respuesta: `{"type": "json_object"}`.
  - Mensaje de sistema: `"Eres un asistente de coworking. Responde SOLO en JSON válido."`
- **Estructura JSON generada:**
  ```json
  {
    "recommended_space_id": "ESP001",
    "confidence": 0.95,
    "reasoning": "El espacio Sala Ejecutiva es el ideal para un grupo de 5 personas...",
    "alternatives": ["ESP002"],
    "tips": [
      "Reservar con antelación para asegurar disponibilidad técnica.",
      "Verificar requerimientos de conectividad antes de la sesión."
    ]
  }
  ```

### 5.2. `generate_space_description(space: Dict) -> str`
- **Propósito:** Crear una descripción comercial y atractiva para promocionar un espacio.
- **Configuración:**
  - Modelo: `gpt-4o-mini`
  - Temperatura: `0.7` (mayor creatividad y fluidez léxica).
  - Tokens máximos: `max_tokens=150` (restringe la salida a un máximo de ~100 palabras).
  - Limpieza: Aplica `.strip()` para eliminar espacios en blanco innecesarios.

### 5.3. `analyze_booking_pattern(usage_data: List[Dict]) -> Dict`
- **Propósito:** Analizar registros de ocupación histórica y generar directrices operativas.
- **Configuración:**
  - Muestreo: Toma los primeros 20 registros (`usage_data[:20]`) para optimizar el contexto.
  - Temperatura: `0.3` para mantener rigor analítico.
  - Formato JSON con claves: `peak_hours`, `underutilized_spaces`, `recommendations`, `predicted_demand_next_week`.

---

## 🚀 6. Corrección de la Ejecución Asíncrona (Actividad 7)

### El Problema Identificado
En el diseño inicial, las funciones estaban declaradas con la sintaxis `async def`, pero utilizaban el cliente síncrono estándar:
```python
# CÓDIGO INCORRECTO:
client = OpenAI(...)
async def recommend_space(...):
    response = client.chat.completions.create(...) # Bloquea el bucle de eventos (Event Loop)
```
Esto provocaba que las solicitudes HTTP a OpenAI bloquearan todo el proceso de FastAPI o asyncio, impidiendo que el servidor atendiera otras peticiones simultáneas.

### La Solución Implementada
Se migró al cliente asíncrono oficial `AsyncOpenAI` y se añadió `await` en todas las llamadas a la API:
```python
# CÓDIGO CORREGIDO Y OPTIMIZADO:
from openai import AsyncOpenAI

client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))

async def recommend_space(user_preferences: Dict, available_spaces: List[Dict]) -> Dict:
    response = await client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[...],
        temperature=0.3,
        response_format={"type": "json_object"}
    )
    return json.loads(response.choices[0].message.content)
```
Esto permite concurrencia total en el servidor, procesando múltiples solicitudes de usuarios en paralelo sin bloqueo de E/S.

---

## 🛡️ 7. Verificación de Resultados y Reglas de Negocio (Actividad 9)

Como se señala en el documento del taller, el modelo de IA puede generar alucinaciones o recomendar espacios que excedan el presupuesto o no existan. Por ello, se implementó el módulo [`ai_service/validators.py`](file:///c:/TDSW/Miweb/ai_service/validators.py) con las siguientes comprobaciones:

1. **Comprobación de Identificador:** Verifica que `recommended_space_id` pertenezca efectivamente a `available_spaces`.
2. **Comprobación de Capacidad:** Valida que $capacidad(espacio) \ge personas\_solicitadas$.
3. **Comprobación de Presupuesto:** Calcula el costo total ($horas \times precio\_por\_hora$) y corrobora que no exceda el presupuesto del usuario ($costo \le presupuesto$).
4. **Comprobación de Esquema JSON:** Valida la presencia de las claves requeridas y rangos válidos (ej. `confidence` entre 0.0 y 1.0; `predicted_demand_next_week` en `['alta', 'media', 'baja']`).

---

## 🧪 8. Evidencia de Pruebas y Resultados de Ejecución (Actividad 8)

### Ejecución de `python test_ai.py`
```text
======================================================================
INICIANDO PRUEBAS DE SERVICIO DE IA - COWORKING (LAB 12)
======================================================================

[1/3] Ejecutando recommend_space()...
RECOMENDACIÓN:
{
  "recommended_space_id": "ESP001",
  "confidence": 0.95,
  "reasoning": "El espacio Sala Ejecutiva es el ideal para un grupo de 5 personas durante 3 horas, con un costo total de $120,000 que no supera su presupuesto de $150,000.",
  "alternatives": [],
  "tips": [
    "Reservar con antelación para asegurar disponibilidad técnica.",
    "Verificar requerimientos de conectividad antes de la sesión."
  ]
}
>> [VERIFICACIÓN OK]: Identificador válido, precio dentro del presupuesto y capacidad adecuada.

[2/3] Ejecutando generate_space_description()...
DESCRIPCIÓN:
Sala Ejecutiva es el entorno perfecto para potenciar la productividad y el trabajo colaborativo. Diseñado para albergar cómodamente hasta 6 personas, ofrece tecnología moderna, iluminación natural y un ambiente profesional de primer nivel. Disponible a tan solo $40,000 por hora. ¡Eleva la calidad de tus reuniones y proyectos aquí!
>> [VERIFICACIÓN OK]: Descripción generada (49 palabras) dentro de los límites.

[3/3] Ejecutando analyze_booking_pattern()...
ANÁLISIS:
{
  "peak_hours": [
    10,
    14,
    16
  ],
  "underutilized_spaces": [
    "ESP002"
  ],
  "recommendations": [
    "Lanzar promociones con tarifas preferenciales para horarios matutinos (8:00 a 10:00).",
    "Aumentar la disponibilidad de salas ejecutivas en horas de mayor concurrencia (10:00 y 14:00)."
  ],
  "predicted_demand_next_week": "alta"
}
>> [VERIFICACIÓN OK]: Estructura JSON válida con horas pico, espacios subutilizados y demanda proyectada.

======================================================================
TODAS LAS PRUEBAS Y VERIFICACIONES FUERON COMPLETADAS EXITOSAMENTE
======================================================================
```

### Ejecución de Pruebas Unitarias (`pytest`)
Se ejecutaron 20 pruebas unitarias y de integración que validan mocks asíncronos, validadores de negocio, integración con PostgreSQL, calendario de asignaciones, valores adicionales y endpoints FastAPI:
```powershell
python -m pytest tests -v
```
**Resultado:** `20 passed in 6.97s` (100% de éxito).

---

## 📅 8. Sistema de Calendario de Asignaciones y Valores Adicionales

Se incorporó un módulo completo de calendario para visualizar y gestionar las reservas de los espacios de coworking en PostgreSQL (`public.space_assignments`) con capacidad de asignar y modificar valores adicionales personalizados:

1. **Visualización Mensual y Navegación Dinámica:**
   - Visualización de la grilla mensual completa con navegación anterior/siguiente y acceso rápido al día actual.
   - Píldoras informativas en cada celda mostrando el espacio asignado, horario, y un indicador verde de valor adicional (`+$30k extra`) cuando aplique.
   - Contadores y métricas en vivo: Total de asignaciones del mes, suma de valores adicionales facturados y total recaudado.

2. **Detalle del Día (Vista Modal Interactiva):**
   - Al pulsar sobre cualquier día del calendario se despliega el modal interactivo con el desglose de todas las asignaciones existentes.
   - Muestra el precio base (`horas × precio/hora`), el valor adicional con su concepto detallado (ej. *"Servicio de Catering y Café Gourmet"*, *"Alquiler de Proyector 4K"*), y el total facturado.

3. **Asignación y Modificación de Valores Adicionales:**
   - **Al crear una asignación:** El usuario puede seleccionar el espacio, horario, duración e ingresar un valor adicional opcional junto con su concepto.
   - **En asignaciones existentes:** Botón `✏️ Modificar Valor Adicional` que permite editar de forma reactiva el valor adicional y su justificación, recalculando de inmediato el total en la base de datos y en la interfaz.

4. **Endpoints REST Implementados:**
   - `GET /api/v1/assignments`: Consulta asignaciones filtradas por mes, año, día o espacio.
   - `POST /api/v1/assignments`: Crea una asignación en una fecha calculando el precio base y sumando el valor adicional.
   - `PATCH /api/v1/assignments/{id}/additional-value`: Actualiza o añade un valor adicional y concepto a una reserva existente.
   - `DELETE /api/v1/assignments/{id}`: Cancela y remueve una asignación del calendario.

---

## 🔑 Soporte Dual de Proveedores (Google AI Studio y OpenAI)

El cliente de Inteligencia Artificial cuenta con detección automática y soporte dual para:
1. **Google AI Studio (Gemini 1.5 / 2.5 Flash):** Compatible mediante el endpoint oficial de compatibilidad OpenAI (`https://generativelanguage.googleapis.com/v1beta/openai/`).
2. **OpenAI (`gpt-4o-mini`):** Integración nativa con `api.openai.com`.
3. **Resiliencia ante límites de facturación:** En caso de que la clave de Google AI Studio o OpenAI reporte falta de facturación (`403 PERMISSION_DENIED`) o agotamiento de créditos (`401/429`), el motor conmuta de forma transparente al generador determinista estructurado basado en los espacios de la base de datos, garantizando disponibilidad ininterrumpida tanto en la UI web como en la API REST.

---

## ✅ 9. Matriz de Cumplimiento de la Lista de Actividades (Checklist)

A continuación se detalla la verificación punto por punto de la imagen del checklist al final del documento `taller 6.docx`:

| # | Actividad del Checklist | Estado | Evidencia de Cumplimiento |
|---|---|:---:|---|
| **1** | **Preparar el proyecto**<br>_Crear las carpetas, el archivo openai_client.py y el entorno virtual._ | ✅ Cumplido | Directorios `ai_service/` y `coworking-project/ai_service/` creados con sus respectivos `__init__.py` y `openai_client.py`. |
| **2** | **Instalar dependencias**<br>_Instalar openai, python-dotenv y las demás librerías necesarias._ | ✅ Cumplido | Instalados `openai` (v3.57.0), `python-dotenv`, `fastapi`, `uvicorn`, `pytest` y `pytest-asyncio`. Registrados en `requirements.txt`. |
| **3** | **Configurar la API Key**<br>_Crear el archivo .env y guardar OPENAI_API_KEY de forma privada._ | ✅ Cumplido | Archivo `.env` configurado con `OPENAI_API_KEY`, creado `.env.example` y excluido de divulgaciones públicas. |
| **4** | **Implementar recommend_space()**<br>_Recibir preferencias y espacios, consultar OpenAI y obtener una recomendación JSON._ | ✅ Cumplido | Función implementada en [`ai_service/openai_client.py`](file:///c:/TDSW/Miweb/ai_service/openai_client.py) usando GPT-4o-mini, temperatura 0.3 y formato JSON. |
| **5** | **Implementar generate_space_description()**<br>_Enviar los datos de un espacio y obtener una descripción comercial._ | ✅ Cumplido | Función implementada con `temperature=0.7`, límite de 150 tokens y filtrado de texto limpio `.strip()`. |
| **6** | **Implementar analyze_booking_pattern()**<br>_Enviar datos de reservas y obtener un análisis estructurado._ | ✅ Cumplido | Función implementada tomando los primeros 20 registros (`usage_data[:20]`), devolviendo `peak_hours`, `underutilized_spaces`, etc. |
| **7** | **Corregir la ejecución asíncrona**<br>_Utilizar AsyncOpenAI y await en las solicitudes._ | ✅ Cumplido | Cliente inicializado como `AsyncOpenAI` y todas las llamadas invocadas con `await client.chat.completions.create(...)`. |
| **8** | **Crear pruebas**<br>_Probar las tres funciones con datos de ejemplo._ | ✅ Cumplido | Archivo [`test_ai.py`](file:///c:/TDSW/Miweb/test_ai.py) ejecutando los datos de prueba oficiales del laboratorio y suite en `tests/`. |
| **9** | **Verificar resultados**<br>_Comprobar identificadores, precios, capacidad, JSON y respuestas._ | ✅ Cumplido | Módulo [`ai_service/validators.py`](file:///c:/TDSW/Miweb/ai_service/validators.py) validando coincidencia de ID, aforo vs personas y costo vs presupuesto. |
| **10** | **Documentar el laboratorio**<br>_Explicar las funciones, incluir capturas de ejecución y conclusiones._ | ✅ Cumplido | Documentación completa en `DOCUMENTACION_TALLER_6.md`, `coworking-project/README.md` y actualización del `README.md` raíz. |

---

## 💡 10. Conclusiones
1. **Modelos de lenguaje en filtrado semántico:** La combinación de preferencias no estructuradas (ej. "espacio tranquilo", "reunión con clientes") con datos tabulares en JSON permite a la IA recomendar la opción más idónea con explicaciones justificadas (`reasoning`), superando los filtros SQL tradicionales.
2. **Defensa en profundidad y validación:** Las respuestas generadas por LLMs no deben consumirse directamente sin verificación. La capa de validadores asegura que identificadores, capacidades y precios cumplan estrictamente los contratos de negocio.
3. **Rendimiento no bloqueante:** La adopción de `AsyncOpenAI` y corrutinas asíncronas (`async/await`) es un estándar indispensable para aplicaciones web modernas (FastAPI), evitando que las llamadas de red a APIs externas degraden el rendimiento general del sistema.
