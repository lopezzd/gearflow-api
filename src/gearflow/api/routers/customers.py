"""Endpoints CRUD para gestao de clientes (/api/v1/customers)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, status

from gearflow.api.dependencies import CustomerServiceDep
from gearflow.api.schemas import (
    CustomerCreateRequest,
    CustomerResponse,
    CustomerUpdateRequest,
    PaginatedCustomersResponse,
)
from gearflow.domain.enums import CustomerProfile

router = APIRouter(prefix="/api/v1/customers", tags=["Customers"])


@router.post("", response_model=CustomerResponse, status_code=status.HTTP_201_CREATED)
def create_customer(
    payload: CustomerCreateRequest,
    service: CustomerServiceDep,
) -> CustomerResponse:
    """Cadastra um novo cliente com perfil comercial e limite de credito."""
    customer = service.create_customer(
        name=payload.name,
        email=payload.email,
        document=payload.document,
        profile=payload.profile,
        credit_limit=payload.credit_limit,
    )
    return CustomerResponse.from_entity(customer)


@router.get("", response_model=PaginatedCustomersResponse)
def list_customers(
    service: CustomerServiceDep,
    profile: CustomerProfile | None = None,
    active: bool | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PaginatedCustomersResponse:
    """Lista clientes com filtros opcionais por perfil e status ativo."""
    customers, total = service.list_customers(
        profile=profile,
        active=active,
        limit=limit,
        offset=offset,
    )
    return PaginatedCustomersResponse(
        items=[CustomerResponse.from_entity(c) for c in customers],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{customer_id}", response_model=CustomerResponse)
def get_customer(customer_id: str, service: CustomerServiceDep) -> CustomerResponse:
    """Consulta detalhes de um cliente pelo ID."""
    return CustomerResponse.from_entity(service.get_customer(customer_id))


@router.put("/{customer_id}", response_model=CustomerResponse)
def update_customer(
    customer_id: str,
    payload: CustomerUpdateRequest,
    service: CustomerServiceDep,
) -> CustomerResponse:
    """Atualiza dados cadastrais, perfil ou limite de credito de um cliente."""
    customer = service.update_customer(
        customer_id,
        name=payload.name,
        email=payload.email,
        profile=payload.profile,
        credit_limit=payload.credit_limit,
    )
    return CustomerResponse.from_entity(customer)


@router.delete("/{customer_id}", response_model=CustomerResponse)
def deactivate_customer(customer_id: str, service: CustomerServiceDep) -> CustomerResponse:
    """Desativa logicamente (soft delete) um cliente."""
    return CustomerResponse.from_entity(service.deactivate_customer(customer_id))
