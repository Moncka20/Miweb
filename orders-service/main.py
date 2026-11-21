"""Small FastAPI application demonstrating the workshop mechanisms."""

from __future__ import annotations

import os
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

from middleware import (
    call_catalog,
    catalog_circuit,
    rate_limit_middleware,
    retry_with_backoff,
)

app = FastAPI(title="Orders Service - Taller 5")
app.middleware("http")(rate_limit_middleware)


DEMO_PAGE = """
<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Taller 5 · Consola de resiliencia</title>
  <style>
    :root { color-scheme: light; font-family: system-ui, sans-serif; }
    body { margin: 0; background: #eef2ff; color: #172554; }
    main { max-width: 960px; margin: 0 auto; padding: 32px 20px; }
    header, .card { background: white; border: 1px solid #c7d2fe; border-radius: 16px;
      box-shadow: 0 8px 24px #312e8115; }
    header { padding: 24px; margin-bottom: 20px; }
    h1 { margin: 0 0 8px; font-size: 30px; }
    .subtitle { margin: 0; color: #475569; }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 16px; }
    .card { padding: 20px; }
    .card h2 { margin-top: 0; font-size: 18px; }
    .value { font-size: 28px; font-weight: 800; margin: 12px 0; }
    .ok { color: #047857; } .warn { color: #b45309; } .error { color: #b91c1c; }
    button { border: 0; border-radius: 10px; padding: 11px 16px; color: white;
      background: #4f46e5; cursor: pointer; font-weight: 700; }
    button:hover { background: #4338ca; }
    pre { min-height: 100px; overflow: auto; padding: 12px; background: #f8fafc;
      border-radius: 10px; color: #334155; }
    footer { margin-top: 20px; color: #64748b; font-size: 14px; }
  </style>
</head>
<body>
<main>
  <header>
    <h1>Taller 5 · Consola de resiliencia</h1>
    <p class="subtitle">Verificación visual de Rate Limiting, Circuit Breaker y Retry with Backoff.</p>
  </header>
  <section class="grid">
    <article class="card">
      <h2>Servicio</h2>
      <div id="health" class="value">Comprobando...</div>
      <p>Endpoint: <code>GET /healthz</code></p>
    </article>
    <article class="card">
      <h2>Circuit Breaker</h2>
      <div id="circuit" class="value">Comprobando...</div>
      <p id="failures">Fallos: —</p>
    </article>
    <article class="card">
      <h2>Catálogo protegido</h2>
      <button id="catalog">Probar /api/catalog</button>
      <pre id="result">Aún no se ha ejecutado una prueba.</pre>
    </article>
    <article class="card">
      <h2>Rate Limiter</h2>
      <button id="rate-limit">Probar 101 solicitudes</button>
      <pre id="rate-result">La prueba usa la ventana real de 60 segundos.</pre>
    </article>
  </section>
  <footer>La llamada al catálogo usa 3 intentos secuenciales y espera 1 segundo entre cada intento.</footer>
</main>
<script>
  async function refresh() {
    const health = await fetch('/healthz');
    const healthData = await health.json();
    const status = await fetch('/api/demo/status');
    const statusData = await status.json();
    const healthEl = document.getElementById('health');
    healthEl.textContent = health.ok ? 'HEALTHY' : 'ERROR';
    healthEl.className = 'value ' + (health.ok ? 'ok' : 'error');
    const circuitEl = document.getElementById('circuit');
    circuitEl.textContent = statusData.circuit.state;
    circuitEl.className = 'value ' + (statusData.circuit.state === 'CLOSED' ? 'ok' : 'warn');
    document.getElementById('failures').textContent =
      `Fallos: ${statusData.circuit.failure_count} / ${statusData.circuit.failure_threshold}`;
  }
  document.getElementById('catalog').addEventListener('click', async () => {
    const result = document.getElementById('result');
    result.textContent = 'Ejecutando 3 intentos con backoff...';
    const response = await fetch('/api/catalog');
    result.textContent = JSON.stringify(await response.json(), null, 2);
    await refresh();
  });
  document.getElementById('rate-limit').addEventListener('click', async () => {
    const result = document.getElementById('rate-result');
    result.textContent = 'Enviando solicitudes...';
    const responses = await Promise.all(
      Array.from({ length: 101 }, () => fetch('/healthz'))
    );
    const blocked = responses.filter(response => response.status === 429).length;
    result.textContent = JSON.stringify({
      total_requests: responses.length,
      successful: responses.filter(response => response.ok).length,
      rate_limited: blocked,
      retry_after_seconds: blocked ? responses.find(response => response.status === 429).headers.get('Retry-After') : null
    }, null, 2);
  });
  refresh().catch(error => {
    document.getElementById('health').textContent = error.message;
    document.getElementById('health').className = 'value error';
  });
</script>
</body>
</html>
"""


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "healthy", "service": "orders-service"}


@app.get("/demo", response_class=HTMLResponse)
async def demo() -> str:
    return DEMO_PAGE


@app.get("/api/demo/status")
async def demo_status() -> dict[str, object]:
    return {"service": "orders-service", "circuit": catalog_circuit.snapshot()}


@app.get("/api/catalog")
async def catalog() -> Any:
    catalog_url = os.getenv("CATALOG_SERVICE_URL", "http://127.0.0.1:9999/catalog")
    try:
        return await retry_with_backoff(lambda: call_catalog(catalog_url))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
