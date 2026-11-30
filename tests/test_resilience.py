"""Testes de resiliencia para Retry exponencial e Circuit Breaker do gateway."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from gearflow.config import Settings
from gearflow.domain.enums import PaymentMethod
from gearflow.domain.exceptions import CircuitBreakerOpenError
from gearflow.domain.ports import PaymentResult
from gearflow.infrastructure.payment_gateway import (
    CircuitBreaker,
    GatewayTransientError,
    ResilientPaymentGateway,
)
from gearflow.main import create_app


class FakeClock:
    """Relogio deterministico para testar transicao OPEN -> HALF_OPEN."""

    def __init__(self, initial: float = 100.0) -> None:
        self.now = initial

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class FlakyTransport:
    """Transporte simulado que falha um numero configuravel de vezes antes de responder."""

    def __init__(self, failures_before_success: int) -> None:
        self.remaining_failures = failures_before_success
        self.calls = 0

    def execute_authorize(
        self, *, rental_id: str, customer_id: str, amount: Decimal, method: PaymentMethod
    ) -> PaymentResult:
        self.calls += 1
        if self.remaining_failures > 0:
            self.remaining_failures -= 1
            raise GatewayTransientError("Timeout temporario do provedor")
        return PaymentResult(transaction_id="tx_ok", approved=True, provider_status="AUTHORIZED")

    def execute_charge(
        self, *, invoice_id: str, customer_id: str, amount: Decimal, method: PaymentMethod
    ) -> PaymentResult:
        return self.execute_authorize(
            rental_id=invoice_id,
            customer_id=customer_id,
            amount=amount,
            method=method,
        )

    def execute_refund(self, *, transaction_id: str, amount: Decimal) -> PaymentResult:
        return PaymentResult(transaction_id="ref_ok", approved=True, provider_status="REFUNDED")


def test_retry_succeeds_after_transient_failures_with_exponential_backoff() -> None:
    """Gateway deve tentar novamente e ter sucesso quando falhas transitorias cessam."""
    recorded_delays: list[float] = []
    transport = FlakyTransport(failures_before_success=2)
    gateway = ResilientPaymentGateway(
        transport=transport,
        circuit_breaker=CircuitBreaker(failure_threshold=3, recovery_timeout_seconds=10.0),
        max_retries=2,
        base_delay_seconds=0.1,
        sleeper=recorded_delays.append,
    )

    result = gateway.authorize(
        rental_id="r1",
        customer_id="c1",
        amount=Decimal("500.00"),
        method=PaymentMethod.CREDIT_CARD,
    )

    assert result.approved is True
    assert transport.calls == 3
    assert recorded_delays == [0.1, 0.2]
    assert gateway.get_circuit_state()["state"] == "CLOSED"


def test_circuit_breaker_opens_blocks_calls_and_recovers_after_timeout() -> None:
    """Disjuntor deve abrir apos falhas consecutivas e recuperar apos timeout."""
    clock = FakeClock()
    transport = FlakyTransport(failures_before_success=10)
    gateway = ResilientPaymentGateway(
        transport=transport,
        circuit_breaker=CircuitBreaker(
            failure_threshold=2,
            recovery_timeout_seconds=15.0,
            clock=clock,
        ),
        max_retries=1,
        base_delay_seconds=0.0,
        sleeper=lambda _d: None,
    )

    for _ in range(2):
        with pytest.raises(GatewayTransientError):
            gateway.authorize(
                rental_id="r1",
                customer_id="c1",
                amount=Decimal("500.00"),
                method=PaymentMethod.PIX,
            )

    assert gateway.get_circuit_state()["state"] == "OPEN"
    calls_when_opened = transport.calls

    # Enquanto aberto, nao deve acionar o transporte externo
    with pytest.raises(CircuitBreakerOpenError):
        gateway.authorize(
            rental_id="r1",
            customer_id="c1",
            amount=Decimal("500.00"),
            method=PaymentMethod.PIX,
        )
    assert transport.calls == calls_when_opened

    # Apos timeout, passa para HALF_OPEN e fecha quando chamada tem sucesso
    clock.advance(16.0)
    assert gateway.get_circuit_state()["state"] == "HALF_OPEN"
    transport.remaining_failures = 0

    result = gateway.authorize(
        rental_id="r1",
        customer_id="c1",
        amount=Decimal("500.00"),
        method=PaymentMethod.PIX,
    )
    assert result.approved is True
    assert gateway.get_circuit_state()["state"] == "CLOSED"


def test_api_returns_502_then_503_and_health_degraded_when_circuit_opens(
    tmp_path: Path,
) -> None:
    """Endpoint de confirmacao deve retornar 502 e depois 503 quando circuito abrir."""
    transport = FlakyTransport(failures_before_success=100)
    gateway = ResilientPaymentGateway(
        transport=transport,
        circuit_breaker=CircuitBreaker(failure_threshold=2, recovery_timeout_seconds=60.0),
        max_retries=0,
        base_delay_seconds=0.0,
        sleeper=lambda _d: None,
    )
    settings = Settings(database_url=f"sqlite:///{tmp_path / 'resilience.db'}")
    app = create_app(settings=settings, payment_gateway=gateway)

    with TestClient(app) as client:
        cust = client.post(
            "/api/v1/customers",
            json={
                "name": "Produtora Teste",
                "email": "contato@produtora.com",
                "document": "12345678000199",
                "profile": "PARTNER_STUDIO",
            },
        ).json()
        eq = client.post(
            "/api/v1/equipments",
            json={
                "name": "ARRI Alexa Mini LF",
                "category": "CAMERA",
                "serial_number": "ARRI-001",
                "daily_rate": "1500.00",
                "replacement_value": "250000.00",
            },
        ).json()
        start = date.today() + timedelta(days=5)
        end = start + timedelta(days=1)
        rental = client.post(
            "/api/v1/rentals",
            json={
                "customer_id": cust["id"],
                "equipment_ids": [eq["id"]],
                "start_date": start.isoformat(),
                "end_date": end.isoformat(),
            },
        ).json()

        r1 = client.post(f"/api/v1/rentals/{rental['id']}/confirm")
        r2 = client.post(f"/api/v1/rentals/{rental['id']}/confirm")
        r3 = client.post(f"/api/v1/rentals/{rental['id']}/confirm")
        health = client.get("/health")

        assert r1.status_code == 502
        assert r2.status_code == 502
        assert r3.status_code == 503
        assert r3.json()["error"]["code"] == "CIRCUIT_BREAKER_OPEN"
        assert health.status_code == 200
        assert health.json()["status"] == "degraded"
        assert health.json()["payment_circuit_breaker"]["state"] == "OPEN"
