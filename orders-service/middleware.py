"""Resilience primitives used by the orders service."""

from __future__ import annotations

import asyncio
import inspect
import threading
import time
from collections import defaultdict, deque
from collections.abc import Awaitable, Callable
from enum import Enum
from typing import Any

import httpx
from fastapi import Request
from fastapi.responses import JSONResponse


class RateLimiter:
    """Sliding-window rate limiter keyed by client IP address."""

    def __init__(self, max_requests: int = 100, window_seconds: float = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests: defaultdict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def is_allowed(self, client_ip: str) -> bool:
        """Record a request when it is within the configured sliding window."""
        now = time.monotonic()
        with self._lock:
            recent_requests = self.requests[client_ip]
            cutoff = now - self.window_seconds
            while recent_requests and recent_requests[0] <= cutoff:
                recent_requests.popleft()
            if len(recent_requests) >= self.max_requests:
                return False
            recent_requests.append(now)
            return True


rate_limiter = RateLimiter(max_requests=100, window_seconds=60)


async def rate_limit_middleware(request: Request, call_next: Callable[..., Awaitable[Any]]):
    """Reject clients that exceed the sliding-window request limit."""
    client_ip = request.client.host if request.client else "unknown"
    if not rate_limiter.is_allowed(client_ip):
        return JSONResponse(
            status_code=429,
            content={
                "detail": "Demasiadas solicitudes. Intenta nuevamente más tarde.",
                "retry_after": int(rate_limiter.window_seconds),
            },
            headers={"Retry-After": str(int(rate_limiter.window_seconds))},
        )
    return await call_next(request)


class CircuitState(str, Enum):
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


class CircuitBreaker:
    """Circuit breaker with CLOSED, OPEN and HALF_OPEN states."""

    def __init__(self, failure_threshold: int = 5, recovery_timeout: float = 60) -> None:
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.failure_count = 0
        self.last_failure_time: float | None = None
        self.state = CircuitState.CLOSED
        self._lock = threading.Lock()

    def can_execute(self) -> bool:
        """Return whether a call is allowed and transition OPEN to HALF_OPEN."""
        with self._lock:
            if self.state is CircuitState.CLOSED:
                return True
            if self.state is CircuitState.HALF_OPEN:
                return True
            if (
                self.last_failure_time is not None
                and time.monotonic() - self.last_failure_time >= self.recovery_timeout
            ):
                self.state = CircuitState.HALF_OPEN
                return True
            return False

    def record_success(self) -> None:
        """Close the circuit and clear failures after a successful call."""
        with self._lock:
            self.failure_count = 0
            self.last_failure_time = None
            self.state = CircuitState.CLOSED

    def record_failure(self) -> None:
        """Count a failure and open the circuit at the configured threshold."""
        with self._lock:
            self.failure_count += 1
            self.last_failure_time = time.monotonic()
            if self.failure_count >= self.failure_threshold:
                self.state = CircuitState.OPEN

    def snapshot(self) -> dict[str, int | str | None]:
        """Return the observable state used by the workshop demo."""
        with self._lock:
            return {
                "state": self.state.value,
                "failure_count": self.failure_count,
                "failure_threshold": self.failure_threshold,
                "recovery_timeout": self.recovery_timeout,
            }


catalog_circuit = CircuitBreaker(failure_threshold=5, recovery_timeout=60)


async def call_catalog(url: str, circuit: CircuitBreaker = catalog_circuit) -> Any:
    """Call the catalog service, protecting it with the circuit breaker."""
    if not circuit.can_execute():
        raise RuntimeError("catalog-service circuit is open")

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(url)
            response.raise_for_status()
            result = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        circuit.record_failure()
        raise RuntimeError("catalog-service is unavailable") from exc

    circuit.record_success()
    return result


async def retry_with_backoff(
    operation: Callable[[], Any],
    max_attempts: int = 3,
    initial_delay: float = 1,
) -> Any:
    """Run an operation up to three times with exponential async backoff."""
    if max_attempts < 1:
        raise ValueError("max_attempts debe ser mayor o igual a 1")
    if initial_delay < 0:
        raise ValueError("initial_delay no puede ser negativo")

    last_error: Exception | None = None
    for attempt in range(max_attempts):
        try:
            result = operation()
            if inspect.isawaitable(result):
                result = await result
            return result
        except Exception as exc:
            last_error = exc
            if attempt == max_attempts - 1:
                break
            await asyncio.sleep(initial_delay)

    if last_error is None:
        raise RuntimeError("La operación no produjo un resultado")
    raise last_error
