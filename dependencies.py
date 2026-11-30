"""Injecao de dependencias (Composition Root) da aplicacao FastAPI."""

from __future__ import annotations

from collections.abc import Generator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from gearflow.application.availability_service import AvailabilityService
from gearflow.application.customer_service import CustomerService
from gearflow.application.equipment_service import EquipmentService
from gearflow.application.rental_service import InvoiceService, RentalService
from gearflow.domain.ports import PaymentGatewayPort
from gearflow.infrastructure.database import get_session
from gearflow.infrastructure.observability import MetricsRegistry
from gearflow.infrastructure.repositories import (
    SQLAlchemyCustomerRepository,
    SQLAlchemyEquipmentRepository,
    SQLAlchemyInvoiceRepository,
    SQLAlchemyRentalRepository,
)


def get_db_session(request: Request) -> Generator[Session, None, None]:
    """Fornece sessao de banco isolada por requisicao HTTP."""
    session_factory = request.app.state.session_factory
    yield from get_session(session_factory)


def get_payment_gateway(request: Request) -> PaymentGatewayPort:
    """Retorna instancia compartilhada do gateway resiliente de pagamento."""
    return request.app.state.payment_gateway  # type: ignore[no-any-return]


def get_metrics_registry(request: Request) -> MetricsRegistry:
    """Retorna coletor compartilhado de metricas em memoria."""
    return request.app.state.metrics_registry  # type: ignore[no-any-return]


SessionDep = Annotated[Session, Depends(get_db_session)]
PaymentGatewayDep = Annotated[PaymentGatewayPort, Depends(get_payment_gateway)]
MetricsDep = Annotated[MetricsRegistry, Depends(get_metrics_registry)]


def get_customer_service(session: SessionDep) -> CustomerService:
    """Instancia CustomerService com repositorio SQLAlchemy."""
    return CustomerService(SQLAlchemyCustomerRepository(session))


def get_equipment_service(session: SessionDep) -> EquipmentService:
    """Instancia EquipmentService com repositorios SQLAlchemy."""
    return EquipmentService(
        equipment_repo=SQLAlchemyEquipmentRepository(session),
        rental_repo=SQLAlchemyRentalRepository(session),
    )


def get_rental_service(
    session: SessionDep,
    payment_gateway: PaymentGatewayDep,
) -> RentalService:
    """Instancia RentalService conectando repositorios, disponibilidade e gateway."""
    equipment_repo = SQLAlchemyEquipmentRepository(session)
    rental_repo = SQLAlchemyRentalRepository(session)
    return RentalService(
        rental_repo=rental_repo,
        customer_repo=SQLAlchemyCustomerRepository(session),
        equipment_repo=equipment_repo,
        invoice_repo=SQLAlchemyInvoiceRepository(session),
        availability_service=AvailabilityService(equipment_repo, rental_repo),
        payment_gateway=payment_gateway,
    )


def get_invoice_service(
    session: SessionDep,
    payment_gateway: PaymentGatewayDep,
) -> InvoiceService:
    """Instancia InvoiceService com repositorio e gateway resiliente."""
    return InvoiceService(
        invoice_repo=SQLAlchemyInvoiceRepository(session),
        payment_gateway=payment_gateway,
    )


CustomerServiceDep = Annotated[CustomerService, Depends(get_customer_service)]
EquipmentServiceDep = Annotated[EquipmentService, Depends(get_equipment_service)]
RentalServiceDep = Annotated[RentalService, Depends(get_rental_service)]
InvoiceServiceDep = Annotated[InvoiceService, Depends(get_invoice_service)]
