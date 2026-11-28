# Taller 7 (LAB 13 + LAB 14): Azure AI Language con Docker y SAM CLI (Opción A)

## 1. Arquitectura Adaptada (Docker + SAM CLI `PackageType: Image`)

El documento del taller (`taller 7 LAB 13.docx`) plantea conectar una arquitectura en AWS Lambda + API Gateway con **Microsoft Azure AI Language** para análisis de sentimientos, extracción de aspectos (*opinion mining*), frases clave y detección de idioma.

Dado que en este proyecto ejecutamos contenedores **Docker** y emulación local con **AWS SAM CLI** sin desplegar en la nube de AWS, se implementó la **Opción A**:

1. **Cliente Azure (`ai_service/azure_client.py`):**
   - Implementa `analyze_sentiment()`, `extract_aspects()`, `extract_key_phrases()`, `detect_language()` y `analyze_feedback()` con `azure-ai-textanalytics==5.4.0`.
   - Incluye modo de respaldo determinista (`source: "FALLBACK"`) cuando `AZURE_ENDPOINT` / `AZURE_KEY` no están configurados, para que las pruebas en Docker y CI funcionen sin exponer claves.
2. **Endpoint FastAPI integrado (`ai_service/router.py`):**
   - Expone `POST /api/v1/analyze-feedback` (y alias `/ai/analyze-feedback`) como ruta síncrona `def` para no bloquear el *event loop* de Uvicorn/FastAPI al usar el SDK síncrono de Azure.
   - Incluye pestaña interactiva **💬 Sentimientos (Azure)** en [coworking.html](file:///c:/TDSW/Miweb/coworking.html).
3. **Empaquetado Docker para SAM CLI (`Mangum` + `Dockerfile.sam` + `template.yaml`):**
   - [lambda_handler.py](file:///c:/TDSW/Miweb/lambda_handler.py) envuelve la app FastAPI con `Mangum(app, lifespan="auto")`.
   - [Dockerfile.sam](file:///c:/TDSW/Miweb/Dockerfile.sam) parte de `public.ecr.aws/lambda/python:3.11` e instala [requirements.txt](file:///c:/TDSW/Miweb/requirements.txt).
   - [template.yaml](file:///c:/TDSW/Miweb/template.yaml) define la función `CoworkingAIServiceFunction` con `PackageType: Image` y `Timeout: 30`.

---

## 2. Configuración de Credenciales (Sin AWS Secrets Manager)

### Para SAM CLI (`sam local`)
1. Copia la plantilla de variables locales:
   ```powershell
   Copy-Item env.json.example env.json
   ```
2. Edita `env.json` con tus credenciales reales de Azure (`AZURE_ENDPOINT` y `AZURE_KEY`). El archivo `env.json` está excluido en `.gitignore`.

### Para Docker Compose
Agrega `AZURE_ENDPOINT` y `AZURE_KEY` en tu `.env` (ver [.env.example](file:///c:/TDSW/Miweb/.env.example)); [docker-compose.yml](file:///c:/TDSW/Miweb/docker-compose.yml) los inyecta automáticamente al servicio `web`.

---

## 3. Comandos de Ejecución

### Ejecutar con Docker + SAM CLI (Opción A)
```powershell
sam build
sam local start-api --env-vars env.json
```
Si necesitas conectarte al contenedor PostgreSQL de `docker-compose.yml`, añade la red de Docker Compose:
```powershell
sam local start-api --env-vars env.json --docker-network miweb_default
```

### Ejecutar con Docker Compose
```powershell
docker compose up --build
```
Luego abre `http://localhost:8080/coworking` y entra a la pestaña **💬 Sentimientos (Azure)** o prueba en Swagger `http://localhost:8080/docs`.

### Ejecutar pruebas del LAB 13 y suite `pytest`
```powershell
python test_azure.py
python -m pytest tests/test_azure_client.py -v
```
