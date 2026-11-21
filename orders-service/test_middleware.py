"""Focused tests for the Taller 5 resilience mechanisms."""

import asyncio
import importlib.util
from pathlib import Path

import pytest


MODULE_PATH = Path(__file__).with_name("middleware.py")
SPEC = importlib.util.spec_from_file_location("workshop_middleware", MODULE_PATH)
assert SPEC and SPEC.loader
middleware = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(middleware)


def test_rate_limiter_is_per_ip_and_blocks_after_limit():
    limiter = middleware.RateLimiter(max_requests=2, window_seconds=60)

    assert limiter.is_allowed("192.168.1.10")
    assert limiter.is_allowed("192.168.1.10")
    assert not limiter.is_allowed("192.168.1.10")
    assert limiter.is_allowed("192.168.1.20")


def test_circuit_breaker_opens_and_recovers(monkeypatch):
    current_time = [100.0]
    monkeypatch.setattr(middleware.time, "monotonic", lambda: current_time[0])
    circuit = middleware.CircuitBreaker(failure_threshold=2, recovery_timeout=60)

    circuit.record_failure()
    assert circuit.can_execute()
    circuit.record_failure()
    assert not circuit.can_execute()

    current_time[0] = 160.0
    assert circuit.can_execute()
    circuit.record_success()
    assert circuit.state is middleware.CircuitState.CLOSED
    assert circuit.failure_count == 0


def test_retry_with_backoff_returns_after_transient_failures(monkeypatch):
    attempts = []
    original_sleep = middleware.asyncio.sleep
    monkeypatch.setattr(middleware.asyncio, "sleep", lambda _: original_sleep(0))

    async def operation():
        attempts.append(len(attempts) + 1)
        if len(attempts) < 3:
            raise RuntimeError("temporary failure")
        return {"ok": True}

    result = asyncio.run(
        middleware.retry_with_backoff(operation, max_attempts=3, initial_delay=0)
    )

    assert result == {"ok": True}
    assert attempts == [1, 2, 3]


def test_retry_with_backoff_raises_last_error():
    async def operation():
        raise RuntimeError("permanent failure")

    with pytest.raises(RuntimeError, match="permanent failure"):
        asyncio.run(
            middleware.retry_with_backoff(operation, max_attempts=3, initial_delay=0)
        )
