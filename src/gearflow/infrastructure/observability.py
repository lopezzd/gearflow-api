"""Logging estruturado em JSON, rastreamento por Request-ID e metricas em memoria."""

from __future__ import annotations

import json
import logging
import threading
import time
from collections import defaultdict
from datetime import UTC, datetime
from uuid import uuid4

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint


class JsonLogFormatter(logging.Formatter):
    """Formata registros de log como objetos JSON estruturados."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        request_id = getattr(record, "request_id", None)
        if request_id is not None:
            payload["request_id"] = request_id
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(level: str = "INFO") -> None:
    """Configura handler raiz com formato JSON estruturado."""
    root_logger = logging.getLogger("gearflow")
    root_logger.setLevel(level.upper())
    if not root_logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonLogFormatter())
        root_logger.addHandler(handler)


class MetricsRegistry:
    """Coletor thread-safe em memoria de latencia, volume e falhas HTTP."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._total_requests = 0
        self._failed_requests = 0
        self._total_latency_ms = 0.0
        self._requests_by_status: dict[str, int] = defaultdict(int)

    def record(self, *, status_code: int, latency_ms: float) -> None:
        """Registra uma requisicao concluida."""
        with self._lock:
            self._total_requests += 1
            self._total_latency_ms += latency_ms
            self._requests_by_status[str(status_code)] += 1
            if status_code >= 500:
                self._failed_requests += 1

    def snapshot(self) -> dict[str, object]:
        """Retorna metricas consolidadas sem expor estado mutavel interno."""
        with self._lock:
            avg_latency = (
                round(self._total_latency_ms / self._total_requests, 2)
                if self._total_requests > 0
                else 0.0
            )
            return {
                "total_requests": self._total_requests,
                "failed_requests": self._failed_requests,
                "average_latency_ms": avg_latency,
                "requests_by_status": dict(self._requests_by_status),
            }


class ObservabilityMiddleware(BaseHTTPMiddleware):
    """Middleware transversal para Request-ID, log estruturado e coleta de metricas."""

    def __init__(self, app: object, metrics: MetricsRegistry) -> None:
        super().__init__(app)  # type: ignore[arg-type]
        self._metrics = metrics
        self._logger = logging.getLogger("gearflow.http")

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        """Mede latencia, propaga X-Request-ID e contabiliza metricas da requisicao."""
        request_id = request.headers.get("X-Request-ID") or str(uuid4())
        request.state.request_id = request_id
        started = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        self._metrics.record(status_code=response.status_code, latency_ms=elapsed_ms)
        response.headers["X-Request-ID"] = request_id
        self._logger.info(
            "%s %s -> %s (%.2fms)",
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
            extra={"request_id": request_id},
        )
        return response
