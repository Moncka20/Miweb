# 🏢 Coworking AI Assistant (Taller 6 / Lab 12)

Proyecto de integración de Inteligencia Artificial utilizando la API de OpenAI (`gpt-4o-mini`) para la plataforma de coworking.

## 🚀 Inicio Rápido

### 1. Requisitos
- Python 3.10+
- Dependencias listadas en `requirements.txt`

### 2. Instalación
```powershell
pip install -r requirements.txt
```

### 3. Configuración de API Key
Crea o edita tu archivo `.env`:
```env
OPENAI_API_KEY=tu_clave_api
```

### 4. Ejecutar Pruebas Locales
```powershell
python test_ai.py
```

### 5. Iniciar Servidor FastAPI
```powershell
python main.py
```
O con uvicorn:
```powershell
uvicorn main:app --reload --port 8000
```
La documentación interactiva Swagger estará disponible en: `http://localhost:8000/docs`.

## 📦 Estructura
- `ai_service/openai_client.py`: Funciones de IA (`recommend_space`, `generate_space_description`, `analyze_booking_pattern`) implementadas con `AsyncOpenAI`.
- `ai_service/validators.py`: Verificación de identificadores, aforo, presupuesto y esquemas JSON.
- `main.py`: Endpoints RESTful asíncronos.
- `test_ai.py`: Script de ejecución y prueba del taller.
