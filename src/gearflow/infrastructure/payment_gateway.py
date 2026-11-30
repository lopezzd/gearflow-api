"""Adaptador resiliente para gateway de pagamento com Retry e Circuit Breaker."""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from decimal import Decimal
from enum import StrEnum
from typing import Protocol, TypeVar
from uuid import uuid4

from gearflow.domain.enums import PaymentMethod
from gearflow.domain.exceptions import CircuitBreakerOpenError, PaymentGatewayError
from gearflow.domain.ports import PaymentGatewayPort, PaymentResult

logger = logging.getLogger("gearflow.payment_gateway")

T = TypeVar("T")


class CircuitState(StrEnum):
    """Estados do padrao Circuit Breaker."""

    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


class GatewayTransientError(PaymentGatewayError):
    """Erro transitorio simulado ou de rede elegivel para nova tentativa."""


class PaymentTransport(Protocol):
    """Contrato de transporte de baixo nivel substituivel em testes."""

    def execute_authorize(
        self, *, rental_id: str, customer_id: str, amount: Decimal, method: PaymentMethod
    ) -> PaymentResult: ...

    def execute_charge(
        self, *, invoice_id: str, customer_id: str, amount: Decimal, method: PaymentMethod
    ) -> PaymentResult: ...

    def execute_refund(self, *, transaction_id: str, amount: Decimal) -> PaymentResult: ...


class SimulatedPaymentTransport:
    """Transporte local deterministico para execucao sem dependencias externas."""

    def execute_authorize(
        self, *, rental_id: str, customer_id: str, amount: Decimal, method: PaymentMethod
    ) -> PaymentResult:
        """Simula pre-autorizacao bem-sucedida."""
        return PaymentResult(
            transaction_id=f"auth_{uuid4().hex[:12]}",
            approved=True,
            provider_status="AUTHORIZED",
        )

    def execute_charge(
        self, *, invoice_id: str, customer_id: str, amount: Decimal, method: PaymentMethod
    ) -> PaymentResult:
        """Simula captura/cobranca bem-sucedida."""
        return PaymentResult(
            transaction_id=f"chg_{uuid4().hex[:12]}",
            approved=True,
            provider_status="CAPTURED",
        )

    def execute_refund(self, *, transaction_id: str, amount: Decimal) -> PaymentResult:
        """Simula estorno bem-sucedido."""
        return PaymentResult(
            transaction_id=f"ref_{uuid4().hex[:12]}",
            approved=True,
            provider_status="REFUNDED",
        )


class CircuitBreaker:
    """Implementacao thread-safe do padrao Circuit Breaker."""

    def __init__(
        self,
        *,
        failure_threshold: int = 3,
        recovery_timeout_seconds: float = 30.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._failure_threshold = failure_threshold
        self._recovery_timeout = recovery_timeout_seconds
        self._clock = clock
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._opened_at: float | None = None
        self._lock = threading.Lock()

    def before_call(self) -> None:
        """Verifica se a chamada pode prosseguir ou se o disjuntor bloqueia a requisicao."""
        with self._lock:
            if self._state == CircuitState.OPEN:
                elapsed = self._clock() - (self._opened_at or 0.0)
                if elapsed >= self._recovery_timeout:
                    self._state = CircuitState.HALF_OPEN
                    logger.info("Circuit breaker em HALF_OPEN para sonda de recuperacao.")
                    return
                raise CircuitBreakerOpenError()

    def record_success(self) -> None:
        """Reseta contadores e fecha o circuito apos execucao bem-sucedida."""
        with self._lock:
            self._failure_count = 0
            self._opened_at = None
            if self._state != CircuitState.CLOSED:
                logger.info("Circuit breaker fechado apos recuperacao do provedor.")
            self._state = CircuitState.CLOSED

    def record_failure(self) -> None:
        """Incrementa falhas e abre o circuito ao atingir o limiar configurado."""
        with self._lock:
            self._failure_count += 1
            if self._state == CircuitState.HALF_OPEN or (
                self._failure_count >= self._failure_threshold
            ):
                self._state = CircuitState.OPEN
                self._opened_at = self._clock()
                logger.warning(
                    "Circuit breaker ABERTO apos %s falhas consecutivas.",
                    self._failure_count,
                )

    def status_snapshot(self) -> dict[str, object]:
        """Retorna retrato atual do estado do circuito para /health e /metrics."""
        with self._lock:
            current_state = self._state
            if (
                current_state == CircuitState.OPEN
                and self._opened_at is not None
                and (self._clock() - self._opened_at) >= self._recovery_timeout
            ):
                current_state = CircuitState.HALF_OPEN
            return {
                "state": current_state.value,
                "failure_count": self._failure_count,
                "failure_threshold": self._failure_threshold,
                "recovery_timeout_seconds": self._recovery_timeout,
            }


class ResilientPaymentGateway(PaymentGatewayPort):
    """Adaptador de gateway de pagamentos protegido por Retry exponencial e Circuit Breaker."""

    def __init__(
        self,
        *,
        transport: PaymentTransport | None = None,
        circuit_breaker: CircuitBreaker | None = None,
        max_retries: int = 2,
        base_delay_seconds: float = 0.05,
        sleeper: Callable[[float], None] = time.sleep,
    ) -> None:
        self._transport = transport or SimulatedPaymentTransport()
        self._circuit_breaker = circuit_breaker or CircuitBreaker()
        self._max_retries = max_retries
        self._base_delay = base_delay_seconds
        self._sleeper = sleeper

    def authorize(
        self,
        *,
        rental_id: str,
        customer_id: str,
        amount: Decimal,
        method: PaymentMethod,
    ) -> PaymentResult:
        """Pre-autoriza pagamento aplicando retry e circuit breaker."""
        return self._execute_with_resilience(
            lambda: self._transport.execute_authorize(
                rental_id=rental_id,
                customer_id=customer_id,
                amount=amount,
                method=method,
            )
        )

    def charge(
        self,
        *,
        invoice_id: str,
        customer_id: str,
        amount: Decimal,
        method: PaymentMethod,
    ) -> PaymentResult:
        """Efetua cobranca de fatura aplicando retry e circuit breaker."""
        return self._execute_with_resilience(
            lambda: self._transport.execute_charge(
                invoice_id=invoice_id,
                customer_id=customer_id,
                amount=amount,
                method=method,
            )
        )

    def refund(self, *, transaction_id: str, amount: Decimal) -> PaymentResult:
        """Processa estorno aplicando retry e circuit breaker."""
        return self._execute_with_resilience(
            lambda: self._transport.execute_refund(
                transaction_id=transaction_id,
                amount=amount,
            )
        )

    def get_circuit_state(self) -> dict[str, object]:
        """Expoe estado do disjuntor para observabilidade."""
        return self._circuit_breaker.status_snapshot()

    def _execute_with_resilience(self, operation: Callable[[], T]) -> T:
        """Executa operacao protegida por disjuntor e retentativas com backoff exponencial."""
        self._circuit_breaker.before_call()
        last_error: PaymentGatewayError | None = None
        for attempt in range(self._max_retries + 1):
            try:
                result = operation()
                self._circuit_breaker.record_success()
                return result
            except GatewayTransientError as exc:
                last_error = exc
                if attempt < self._max_retries:
                    delay = self._base_delay * (2**attempt)
                    self._sleeper(delay)
                    continue
            except PaymentGatewayError as exc:
                self._circuit_breaker.record_failure()
                raise exc

        self._circuit_breaker.record_failure()
        assert last_error is not None
        raise last_error
