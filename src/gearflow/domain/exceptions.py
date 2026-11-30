"""Hierarquia de excecoes de dominio da GearFlow."""

from __future__ import annotations

from typing import Any


class DomainError(Exception):
    """Excecao base para violacoes de regras e invariantes de dominio."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "DOMAIN_ERROR",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.details = details or {}


class EntityNotFoundError(DomainError):
    """Sinaliza que a entidade solicitada nao foi encontrada."""

    def __init__(
        self,
        entity: str,
        entity_id: str,
        *,
        code: str = "ENTITY_NOT_FOUND",
    ) -> None:
        super().__init__(
            f"{entity} com identificador '{entity_id}' nao encontrado.",
            code=code,
            details={"entity": entity, "id": entity_id},
        )


class ConflictError(DomainError):
    """Sinaliza conflito de unicidade ou indisponibilidade de agenda (overbooking)."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "CONFLICT",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, code=code, details=details)


class BusinessRuleError(DomainError):
    """Sinaliza violacao de regra de negocio ou validacao semantica."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "BUSINESS_RULE_VIOLATION",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, code=code, details=details)


class InvalidStateTransitionError(BusinessRuleError):
    """Sinaliza transicao invalida na maquina de estados de uma entidade."""

    def __init__(self, current_state: str, target_state: str, entity: str = "Rental") -> None:
        super().__init__(
            f"Transicao invalida de {entity}: '{current_state}' -> '{target_state}'.",
            code="INVALID_STATE_TRANSITION",
            details={
                "entity": entity,
                "current_state": current_state,
                "target_state": target_state,
            },
        )


class PaymentGatewayError(DomainError):
    """Sinaliza falha de comunicacao ou autorizacao no gateway de pagamento."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "PAYMENT_GATEWAY_ERROR",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, code=code, details=details)


class CircuitBreakerOpenError(PaymentGatewayError):
    """Sinaliza que o disjuntor do gateway de pagamento esta aberto."""

    def __init__(self, message: str = "Gateway de pagamento temporariamente indisponivel.") -> None:
        super().__init__(
            message,
            code="CIRCUIT_BREAKER_OPEN",
            details={"circuit_state": "OPEN"},
        )
