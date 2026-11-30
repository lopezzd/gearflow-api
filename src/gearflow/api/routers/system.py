"""Endpoints de observabilidade, saude (/health) e metricas (/metrics)."""

from __future__ import annotations

from fastapi import APIRouter, Response, status

from gearflow.api.dependencies import MetricsDep, PaymentGatewayDep, SessionDep
from gearflow.api.schemas import HealthResponse, MetricsResponse
from gearflow.infrastructure.database import check_db_health

router = APIRouter(tags=["Observability"])


@router.get("/health", response_model=HealthResponse)
def health_check(
    response: Response,
    session: SessionDep,
    payment_gateway: PaymentGatewayDep,
) -> HealthResponse:
    """Verifica conectividade com o banco SQLite e estado do circuit breaker."""
    db_ok = check_db_health(session)
    circuit = payment_gateway.get_circuit_state()
    overall = "healthy" if db_ok else "unhealthy"
    if not db_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    elif circuit.get("state") == "OPEN":
        overall = "degraded"
    return HealthResponse(
        status=overall,
        database="up" if db_ok else "down",
        payment_circuit_breaker=circuit,
    )


@router.get("/metrics", response_model=MetricsResponse)
def get_metrics(
    metrics: MetricsDep,
    payment_gateway: PaymentGatewayDep,
) -> MetricsResponse:
    """Expoe metricas operacionais em memoria e estado atual do disjuntor."""
    snap = metrics.snapshot()
    return MetricsResponse(
        total_requests=int(snap["total_requests"]),  # type: ignore[arg-type]
        failed_requests=int(snap["failed_requests"]),  # type: ignore[arg-type]
        average_latency_ms=float(snap["average_latency_ms"]),  # type: ignore[arg-type]
        requests_by_status=dict(snap["requests_by_status"]),  # type: ignore[arg-type]
        payment_circuit_breaker=payment_gateway.get_circuit_state(),
    )
