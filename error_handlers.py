"""Tratamento global e padronizado de excecoes HTTP na API GearFlow."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from gearflow.domain.exceptions import (
    BusinessRuleError,
    CircuitBreakerOpenError,
    ConflictError,
    DomainError,
    EntityNotFoundError,
    PaymentGatewayError,
)

logger = logging.getLogger("gearflow.errors")


def _build_error_response(
    *,
    request: Request,
    status_code: int,
    code: str,
    message: str,
    details: Any = None,
) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None)
    return JSONResponse(
        status_code=status_code,
        content={
            "error": {
                "code": code,
                "message": message,
                "details": details or {},
                "request_id": request_id,
            }
        },
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Registra mapeamento uniforme entre excecoes de dominio e codigos HTTP."""

    @app.exception_handler(EntityNotFoundError)
    async def handle_not_found(request: Request, exc: EntityNotFoundError) -> JSONResponse:
        return _build_error_response(
            request=request,
            status_code=status.HTTP_404_NOT_FOUND,
            code=exc.code,
            message=exc.message,
            details=exc.details,
        )

    @app.exception_handler(ConflictError)
    async def handle_conflict(request: Request, exc: ConflictError) -> JSONResponse:
        return _build_error_response(
            request=request,
            status_code=status.HTTP_409_CONFLICT,
            code=exc.code,
            message=exc.message,
            details=exc.details,
        )

    @app.exception_handler(BusinessRuleError)
    async def handle_business_rule(request: Request, exc: BusinessRuleError) -> JSONResponse:
        return _build_error_response(
            request=request,
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code=exc.code,
            message=exc.message,
            details=exc.details,
        )

    @app.exception_handler(CircuitBreakerOpenError)
    async def handle_circuit_open(request: Request, exc: CircuitBreakerOpenError) -> JSONResponse:
        return _build_error_response(
            request=request,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code=exc.code,
            message=exc.message,
            details=exc.details,
        )

    @app.exception_handler(PaymentGatewayError)
    async def handle_payment_error(request: Request, exc: PaymentGatewayError) -> JSONResponse:
        return _build_error_response(
            request=request,
            status_code=status.HTTP_502_BAD_GATEWAY,
            code=exc.code,
            message=exc.message,
            details=exc.details,
        )

    @app.exception_handler(DomainError)
    async def handle_generic_domain(request: Request, exc: DomainError) -> JSONResponse:
        return _build_error_response(
            request=request,
            status_code=status.HTTP_400_BAD_REQUEST,
            code=exc.code,
            message=exc.message,
            details=exc.details,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        return _build_error_response(
            request=request,
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="VALIDATION_ERROR",
            message="Dados de entrada invalidos.",
            details={"errors": exc.errors()},
        )

    @app.exception_handler(Exception)
    async def handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Erro nao tratado na requisicao: %s", exc)
        return _build_error_response(
            request=request,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="INTERNAL_SERVER_ERROR",
            message="Erro interno inesperado ao processar a requisicao.",
        )
