"""Ponto de entrada e Fabrica da aplicacao FastAPI GearFlow."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from gearflow.api.error_handlers import register_exception_handlers
from gearflow.api.routers import customers, equipments, invoices, rentals, system
from gearflow.config import Settings, get_settings
from gearflow.domain.ports import PaymentGatewayPort
from gearflow.infrastructure.database import (
    create_session_factory,
    create_sqlite_engine,
    init_db,
)
from gearflow.infrastructure.observability import (
    MetricsRegistry,
    ObservabilityMiddleware,
    configure_logging,
)
from gearflow.infrastructure.payment_gateway import CircuitBreaker, ResilientPaymentGateway


def create_app(
    *,
    settings: Settings | None = None,
    payment_gateway: PaymentGatewayPort | None = None,
) -> FastAPI:
    """Constroi e configura a instancia FastAPI com dependencias e observabilidade."""
    resolved_settings = settings or get_settings()
    configure_logging(resolved_settings.log_level)

    engine = create_sqlite_engine(resolved_settings.database_url)
    session_factory = create_session_factory(engine)
    init_db(engine)

    gateway = payment_gateway or ResilientPaymentGateway(
        circuit_breaker=CircuitBreaker(
            failure_threshold=resolved_settings.circuit_breaker_failure_threshold,
            recovery_timeout_seconds=resolved_settings.circuit_breaker_recovery_timeout,
        ),
        max_retries=resolved_settings.payment_max_retries,
        base_delay_seconds=resolved_settings.payment_retry_base_delay,
    )
    metrics_registry = MetricsRegistry()

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        init_db(engine)
        yield
        engine.dispose()

    app = FastAPI(
        title=resolved_settings.app_name,
        version=resolved_settings.app_version,
        description=(
            "API REST para gestao de reservas, locacao de equipamentos audiovisuais "
            "profissionais e faturamento dinamico."
        ),
        lifespan=lifespan,
    )
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.payment_gateway = gateway
    app.state.metrics_registry = metrics_registry

    app.add_middleware(ObservabilityMiddleware, metrics=metrics_registry)
    register_exception_handlers(app)

    app.include_router(system.router)
    app.include_router(customers.router)
    app.include_router(equipments.router)
    app.include_router(rentals.router)
    app.include_router(invoices.router)
    return app


app = create_app()
