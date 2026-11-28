"""
Punto de entrada y backend FastAPI para la plataforma de Coworking (Taller 6 / Lab 12).
Proporciona endpoints RESTful asíncronos para interactuar con los servicios de IA de OpenAI
conectados a la base de datos de espacios.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from ai_service.router import ai_router
from ai_service.spaces_db import init_spaces_table


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_spaces_table()
    yield


app = FastAPI(
    title="Coworking AI Assistant API (Taller 6 / Lab 12)",
    description="API inteligente conectada a la Base de Datos para recomendación, descripción comercial y análisis de demanda en espacios de coworking.",
    version="1.0.0",
    lifespan=lifespan
)

# Soporte CORS para integración web
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", tags=["General"], include_in_schema=False)
async def root():
    return RedirectResponse(url="/coworking")


@app.get("/health", tags=["General"])
async def health_check():
    return {"status": "healthy", "service": "coworking-ai", "version": "1.0.0"}


# Montar todos los endpoints de IA y Base de Datos
app.include_router(ai_router)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
