"""Endpoints de consulta e pagamento de faturas (/api/v1/invoices)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query

from gearflow.api.dependencies import InvoiceServiceDep
from gearflow.api.schemas import (
    InvoicePayRequest,
    InvoiceResponse,
    PaginatedInvoicesResponse,
)
from gearflow.domain.enums import InvoiceStatus

router = APIRouter(prefix="/api/v1/invoices", tags=["Invoices"])


@router.get("", response_model=PaginatedInvoicesResponse)
def list_invoices(
    service: InvoiceServiceDep,
    invoice_status: Annotated[InvoiceStatus | None, Query(alias="status")] = None,
    customer_id: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PaginatedInvoicesResponse:
    """Lista faturas emitidas com filtros por status e cliente."""
    invoices, total = service.list_invoices(
        status=invoice_status,
        customer_id=customer_id,
        limit=limit,
        offset=offset,
    )
    return PaginatedInvoicesResponse(
        items=[InvoiceResponse.from_entity(inv) for inv in invoices],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{invoice_id}", response_model=InvoiceResponse)
def get_invoice(invoice_id: str, service: InvoiceServiceDep) -> InvoiceResponse:
    """Consulta uma fatura detalhada pelo ID."""
    return InvoiceResponse.from_entity(service.get_invoice(invoice_id))


@router.post("/{invoice_id}/pay", response_model=InvoiceResponse)
def pay_invoice(
    invoice_id: str,
    payload: InvoicePayRequest,
    service: InvoiceServiceDep,
) -> InvoiceResponse:
    """Processa o pagamento de uma fatura pendente via gateway resiliente."""
    invoice = service.pay_invoice(invoice_id, payment_method=payload.payment_method)
    return InvoiceResponse.from_entity(invoice)
