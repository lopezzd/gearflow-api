"""Endpoints CRUD e maquina de estados de reservas/locacoes (/api/v1/rentals)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Body, Query, Response, status

from gearflow.api.dependencies import RentalServiceDep
from gearflow.api.schemas import (
    InvoiceResponse,
    PaginatedRentalsResponse,
    RentalCancelRequest,
    RentalConfirmRequest,
    RentalCreateRequest,
    RentalLifecycleWithInvoiceResponse,
    RentalResponse,
    RentalReturnRequest,
    RentalUpdateRequest,
)
from gearflow.domain.enums import RentalStatus

router = APIRouter(prefix="/api/v1/rentals", tags=["Rentals"])


@router.post("", response_model=RentalResponse, status_code=status.HTTP_201_CREATED)
def create_rental(
    payload: RentalCreateRequest,
    service: RentalServiceDep,
) -> RentalResponse:
    """Cria uma reserva em rascunho (DRAFT) com demonstrativo financeiro calculado."""
    rental = service.create_rental(
        customer_id=payload.customer_id,
        equipment_ids=payload.equipment_ids,
        start_date=payload.start_date,
        end_date=payload.end_date,
        addons=payload.addons,
        notes=payload.notes,
    )
    return RentalResponse.from_entity(rental)


@router.get("", response_model=PaginatedRentalsResponse)
def list_rentals(
    service: RentalServiceDep,
    rental_status: Annotated[RentalStatus | None, Query(alias="status")] = None,
    customer_id: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PaginatedRentalsResponse:
    """Lista reservas com filtros por status e cliente."""
    rentals, total = service.list_rentals(
        status=rental_status,
        customer_id=customer_id,
        limit=limit,
        offset=offset,
    )
    return PaginatedRentalsResponse(
        items=[RentalResponse.from_entity(r) for r in rentals],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{rental_id}", response_model=RentalResponse)
def get_rental(rental_id: str, service: RentalServiceDep) -> RentalResponse:
    """Consulta detalhes de uma locacao com demonstrativo financeiro itemizado."""
    return RentalResponse.from_entity(service.get_rental(rental_id))


@router.put("/{rental_id}", response_model=RentalResponse)
def update_rental(
    rental_id: str,
    payload: RentalUpdateRequest,
    service: RentalServiceDep,
) -> RentalResponse:
    """Atualiza janela, equipamentos ou adicionais enquanto a reserva esta em DRAFT."""
    rental = service.update_rental(
        rental_id,
        equipment_ids=payload.equipment_ids,
        start_date=payload.start_date,
        end_date=payload.end_date,
        addons=payload.addons,
        notes=payload.notes,
    )
    return RentalResponse.from_entity(rental)


@router.delete("/{rental_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_rental(rental_id: str, service: RentalServiceDep) -> Response:
    """Exclui fisicamente uma reserva que ainda esteja em rascunho (DRAFT)."""
    service.delete_rental(rental_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{rental_id}/confirm", response_model=RentalLifecycleWithInvoiceResponse)
def confirm_rental(
    rental_id: str,
    service: RentalServiceDep,
    payload: Annotated[RentalConfirmRequest | None, Body()] = None,
) -> RentalLifecycleWithInvoiceResponse:
    """Confirma a reserva, bloqueia a agenda, aciona gateway resiliente e gera fatura."""
    resolved = payload or RentalConfirmRequest()
    rental, invoice = service.confirm_rental(
        rental_id,
        payment_method=resolved.payment_method,
        pay_immediately=resolved.pay_immediately,
    )
    return RentalLifecycleWithInvoiceResponse(
        rental=RentalResponse.from_entity(rental),
        invoice=InvoiceResponse.from_entity(invoice),
    )


@router.post("/{rental_id}/pickup", response_model=RentalResponse)
def pickup_rental(rental_id: str, service: RentalServiceDep) -> RentalResponse:
    """Registra a retirada dos equipamentos e inicia o periodo ativo de locacao."""
    return RentalResponse.from_entity(service.pickup_rental(rental_id))


@router.post("/{rental_id}/return", response_model=RentalLifecycleWithInvoiceResponse)
def return_rental(
    rental_id: str,
    service: RentalServiceDep,
    payload: Annotated[RentalReturnRequest | None, Body()] = None,
) -> RentalLifecycleWithInvoiceResponse:
    """Registra devolucao, calcula multa automatica por atraso e libera equipamentos."""
    resolved = payload or RentalReturnRequest()
    rental, invoice = service.return_rental(
        rental_id,
        actual_return_date=resolved.actual_return_date,
    )
    return RentalLifecycleWithInvoiceResponse(
        rental=RentalResponse.from_entity(rental),
        invoice=InvoiceResponse.from_entity(invoice) if invoice is not None else None,
    )


@router.post("/{rental_id}/cancel", response_model=RentalLifecycleWithInvoiceResponse)
def cancel_rental(
    rental_id: str,
    service: RentalServiceDep,
    payload: Annotated[RentalCancelRequest | None, Body()] = None,
) -> RentalLifecycleWithInvoiceResponse:
    """Cancela a reserva aplicando politica de antecedencia e estorno quando devido."""
    resolved = payload or RentalCancelRequest()
    rental, invoice = service.cancel_rental(
        rental_id,
        cancellation_date=resolved.cancellation_date,
    )
    return RentalLifecycleWithInvoiceResponse(
        rental=RentalResponse.from_entity(rental),
        invoice=InvoiceResponse.from_entity(invoice) if invoice is not None else None,
    )
