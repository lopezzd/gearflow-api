"""Schemas Pydantic v2 para contratos de entrada e saida da API REST."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from gearflow.domain.entities import (
    Customer,
    Equipment,
    Invoice,
    PriceLineItem,
    PricingBreakdown,
    Rental,
    RentalItem,
)
from gearflow.domain.enums import (
    AddonType,
    CustomerProfile,
    EquipmentCategory,
    EquipmentStatus,
    InvoiceStatus,
    PaymentMethod,
    RentalStatus,
)


class CustomerCreateRequest(BaseModel):
    """Payload de cadastro de cliente."""

    name: str = Field(min_length=2, max_length=150)
    email: str = Field(min_length=5, max_length=150)
    document: str = Field(min_length=5, max_length=32)
    profile: CustomerProfile
    credit_limit: Decimal | None = Field(default=None, gt=0)


class CustomerUpdateRequest(BaseModel):
    """Payload de atualizacao parcial/completa de cliente."""

    name: str | None = Field(default=None, min_length=2, max_length=150)
    email: str | None = Field(default=None, min_length=5, max_length=150)
    profile: CustomerProfile | None = None
    credit_limit: Decimal | None = Field(default=None, gt=0)


class CustomerResponse(BaseModel):
    """Representacao publica de um cliente."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    email: str
    document: str
    profile: CustomerProfile
    credit_limit: Decimal
    active: bool
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_entity(cls, entity: Customer) -> CustomerResponse:
        """Converte entidade de dominio Customer para DTO de resposta."""
        return cls.model_validate(entity)


class PaginatedCustomersResponse(BaseModel):
    """Envelope paginado para listagem de clientes."""

    items: list[CustomerResponse]
    total: int
    limit: int
    offset: int


class EquipmentCreateRequest(BaseModel):
    """Payload de cadastro de equipamento audiovisual."""

    name: str = Field(min_length=2, max_length=150)
    category: EquipmentCategory
    serial_number: str = Field(min_length=3, max_length=64)
    daily_rate: Decimal = Field(gt=0)
    replacement_value: Decimal = Field(gt=0)


class EquipmentUpdateRequest(BaseModel):
    """Payload de atualizacao de equipamento."""

    name: str | None = Field(default=None, min_length=2, max_length=150)
    category: EquipmentCategory | None = None
    daily_rate: Decimal | None = Field(default=None, gt=0)
    replacement_value: Decimal | None = Field(default=None, gt=0)
    status: EquipmentStatus | None = None


class EquipmentResponse(BaseModel):
    """Representacao publica de equipamento."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    category: EquipmentCategory
    serial_number: str
    daily_rate: Decimal
    replacement_value: Decimal
    status: EquipmentStatus
    active: bool
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_entity(cls, entity: Equipment) -> EquipmentResponse:
        """Converte entidade Equipment para DTO de resposta."""
        return cls.model_validate(entity)


class PaginatedEquipmentsResponse(BaseModel):
    """Envelope paginado para listagem de equipamentos."""

    items: list[EquipmentResponse]
    total: int
    limit: int
    offset: int


class RentalCreateRequest(BaseModel):
    """Payload para criacao de reserva em rascunho."""

    customer_id: str
    equipment_ids: list[str] = Field(min_length=1)
    start_date: date
    end_date: date
    addons: list[AddonType] = Field(default_factory=list)
    notes: str | None = Field(default=None, max_length=500)


class RentalUpdateRequest(BaseModel):
    """Payload para atualizacao de reserva enquanto em DRAFT."""

    equipment_ids: list[str] | None = Field(default=None, min_length=1)
    start_date: date | None = None
    end_date: date | None = None
    addons: list[AddonType] | None = None
    notes: str | None = Field(default=None, max_length=500)


class RentalConfirmRequest(BaseModel):
    """Payload para confirmacao de reserva e pre-autorizacao/faturamento."""

    payment_method: PaymentMethod = PaymentMethod.CREDIT_CARD
    pay_immediately: bool = False


class RentalReturnRequest(BaseModel):
    """Payload opcional para devolucao permitindo informar data efetiva."""

    actual_return_date: date | None = None


class RentalCancelRequest(BaseModel):
    """Payload opcional para cancelamento permitindo informar data de referencia."""

    cancellation_date: date | None = None


class RentalItemResponse(BaseModel):
    """DTO de item de locacao."""

    model_config = ConfigDict(from_attributes=True)

    equipment_id: str
    equipment_name: str
    daily_rate: Decimal
    replacement_value: Decimal

    @classmethod
    def from_entity(cls, entity: RentalItem) -> RentalItemResponse:
        """Converte RentalItem para DTO."""
        return cls.model_validate(entity)


class PriceLineItemResponse(BaseModel):
    """Linha de demonstrativo financeiro."""

    model_config = ConfigDict(from_attributes=True)

    code: str
    description: str
    amount: Decimal

    @classmethod
    def from_entity(cls, entity: PriceLineItem) -> PriceLineItemResponse:
        """Converte PriceLineItem para DTO."""
        return cls.model_validate(entity)


class PricingBreakdownResponse(BaseModel):
    """Demonstrativo financeiro completo de uma reserva."""

    model_config = ConfigDict(from_attributes=True)

    days: int
    base_subtotal: Decimal
    discount_amount: Decimal
    addons_amount: Decimal
    deposit_amount: Decimal
    late_fee_amount: Decimal
    cancellation_fee_amount: Decimal
    total_amount: Decimal
    lines: list[PriceLineItemResponse]

    @classmethod
    def from_entity(cls, entity: PricingBreakdown) -> PricingBreakdownResponse:
        """Converte PricingBreakdown para DTO."""
        return cls(
            days=entity.days,
            base_subtotal=entity.base_subtotal,
            discount_amount=entity.discount_amount,
            addons_amount=entity.addons_amount,
            deposit_amount=entity.deposit_amount,
            late_fee_amount=entity.late_fee_amount,
            cancellation_fee_amount=entity.cancellation_fee_amount,
            total_amount=entity.total_amount,
            lines=[PriceLineItemResponse.from_entity(line) for line in entity.lines],
        )


class RentalResponse(BaseModel):
    """Representacao detalhada de uma locacao com demonstrativo financeiro."""

    id: str
    customer_id: str
    start_date: date
    end_date: date
    status: RentalStatus
    items: list[RentalItemResponse]
    addons: list[AddonType]
    pricing: PricingBreakdownResponse
    notes: str | None
    picked_up_at: datetime | None
    returned_at: datetime | None
    cancelled_at: datetime | None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_entity(cls, entity: Rental) -> RentalResponse:
        """Converte agregado Rental para DTO de resposta."""
        return cls(
            id=entity.id,
            customer_id=entity.customer_id,
            start_date=entity.start_date,
            end_date=entity.end_date,
            status=entity.status,
            items=[RentalItemResponse.from_entity(item) for item in entity.items],
            addons=entity.addons,
            pricing=PricingBreakdownResponse.from_entity(entity.pricing),
            notes=entity.notes,
            picked_up_at=entity.picked_up_at,
            returned_at=entity.returned_at,
            cancelled_at=entity.cancelled_at,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
        )


class PaginatedRentalsResponse(BaseModel):
    """Envelope paginado para listagem de reservas."""

    items: list[RentalResponse]
    total: int
    limit: int
    offset: int


class InvoicePayRequest(BaseModel):
    """Payload de processamento de pagamento de fatura."""

    payment_method: PaymentMethod


class InvoiceResponse(BaseModel):
    """Representacao detalhada de fatura."""

    id: str
    rental_id: str
    customer_id: str
    subtotal: Decimal
    discount_amount: Decimal
    addons_amount: Decimal
    late_fee_amount: Decimal
    cancellation_fee_amount: Decimal
    deposit_amount: Decimal
    total_amount: Decimal
    paid_amount: Decimal
    refunded_amount: Decimal
    status: InvoiceStatus
    payment_method: PaymentMethod | None
    transaction_id: str | None
    line_items: list[PriceLineItemResponse]
    issued_at: datetime
    paid_at: datetime | None

    @classmethod
    def from_entity(cls, entity: Invoice) -> InvoiceResponse:
        """Converte entidade Invoice para DTO de resposta."""
        return cls(
            id=entity.id,
            rental_id=entity.rental_id,
            customer_id=entity.customer_id,
            subtotal=entity.subtotal,
            discount_amount=entity.discount_amount,
            addons_amount=entity.addons_amount,
            late_fee_amount=entity.late_fee_amount,
            cancellation_fee_amount=entity.cancellation_fee_amount,
            deposit_amount=entity.deposit_amount,
            total_amount=entity.total_amount,
            paid_amount=entity.paid_amount,
            refunded_amount=entity.refunded_amount,
            status=entity.status,
            payment_method=entity.payment_method,
            transaction_id=entity.transaction_id,
            line_items=[PriceLineItemResponse.from_entity(li) for li in entity.line_items],
            issued_at=entity.issued_at,
            paid_at=entity.paid_at,
        )


class PaginatedInvoicesResponse(BaseModel):
    """Envelope paginado para listagem de faturas."""

    items: list[InvoiceResponse]
    total: int
    limit: int
    offset: int


class RentalLifecycleWithInvoiceResponse(BaseModel):
    """Resposta composta para transicoes que geram ou atualizam fatura."""

    rental: RentalResponse
    invoice: InvoiceResponse | None = None


class HealthResponse(BaseModel):
    """Resposta do endpoint /health."""

    status: str
    database: str
    payment_circuit_breaker: dict[str, object]


class MetricsResponse(BaseModel):
    """Resposta do endpoint /metrics."""

    total_requests: int
    failed_requests: int
    average_latency_ms: float
    requests_by_status: dict[str, int]
    payment_circuit_breaker: dict[str, object]
