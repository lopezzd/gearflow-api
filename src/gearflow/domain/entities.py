"""Entidades e objetos de valor do dominio GearFlow."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal
from uuid import uuid4

from gearflow.domain.enums import (
    AddonType,
    CustomerProfile,
    EquipmentCategory,
    EquipmentStatus,
    InvoiceStatus,
    PaymentMethod,
    RentalStatus,
)
from gearflow.domain.exceptions import (
    BusinessRuleError,
    InvalidStateTransitionError,
)


def quantize_money(value: Decimal) -> Decimal:
    """Arredonda valores monetarios para duas casas decimais."""
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def utc_now() -> datetime:
    """Retorna o timestamp atual em UTC."""
    return datetime.now(UTC)


@dataclass(frozen=True)
class CustomerPolicy:
    """Politica comercial associada ao perfil do cliente."""

    credit_limit: Decimal
    deposit_rate: Decimal
    base_discount_rate: Decimal


@dataclass
class Customer:
    """Entidade de cliente com perfil comercial e limite de credito."""

    id: str
    name: str
    email: str
    document: str
    profile: CustomerProfile
    credit_limit: Decimal
    active: bool = True
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime = field(default_factory=utc_now)

    @classmethod
    def create(
        cls,
        *,
        name: str,
        email: str,
        document: str,
        profile: CustomerProfile,
        credit_limit: Decimal,
    ) -> Customer:
        """Cria um novo cliente validando invariantes basicos."""
        if credit_limit <= Decimal("0"):
            raise BusinessRuleError("Limite de credito deve ser maior que zero.")
        return cls(
            id=str(uuid4()),
            name=name.strip(),
            email=email.strip().lower(),
            document=document.strip(),
            profile=profile,
            credit_limit=quantize_money(credit_limit),
        )

    def update(
        self,
        *,
        name: str | None = None,
        email: str | None = None,
        profile: CustomerProfile | None = None,
        credit_limit: Decimal | None = None,
    ) -> None:
        """Atualiza dados cadastrais do cliente mantendo consistencia."""
        if name is not None:
            self.name = name.strip()
        if email is not None:
            self.email = email.strip().lower()
        if profile is not None:
            self.profile = profile
        if credit_limit is not None:
            if credit_limit <= Decimal("0"):
                raise BusinessRuleError("Limite de credito deve ser maior que zero.")
            self.credit_limit = quantize_money(credit_limit)
        self.updated_at = utc_now()

    def deactivate(self) -> None:
        """Desativa logicamente o cliente (soft delete)."""
        if not self.active:
            raise BusinessRuleError("Cliente ja esta desativado.")
        self.active = False
        self.updated_at = utc_now()

    def ensure_credit_available(self, required_exposure: Decimal) -> None:
        """Verifica se o cliente ativo possui limite suficiente para a exposicao."""
        if not self.active:
            raise BusinessRuleError("Cliente inativo nao pode realizar reservas.")
        if required_exposure > self.credit_limit:
            raise BusinessRuleError(
                "Valor da locacao com caucao excede o limite de credito do cliente.",
                code="CREDIT_LIMIT_EXCEEDED",
                details={
                    "required": str(quantize_money(required_exposure)),
                    "credit_limit": str(self.credit_limit),
                },
            )


@dataclass
class Equipment:
    """Entidade de equipamento audiovisual serializado."""

    id: str
    name: str
    category: EquipmentCategory
    serial_number: str
    daily_rate: Decimal
    replacement_value: Decimal
    status: EquipmentStatus = EquipmentStatus.AVAILABLE
    active: bool = True
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime = field(default_factory=utc_now)

    @classmethod
    def create(
        cls,
        *,
        name: str,
        category: EquipmentCategory,
        serial_number: str,
        daily_rate: Decimal,
        replacement_value: Decimal,
    ) -> Equipment:
        """Cria um equipamento validando valores positivos de tarifa e reposicao."""
        if daily_rate <= Decimal("0"):
            raise BusinessRuleError("Tarifa diaria deve ser maior que zero.")
        if replacement_value <= Decimal("0"):
            raise BusinessRuleError("Valor de reposicao deve ser maior que zero.")
        return cls(
            id=str(uuid4()),
            name=name.strip(),
            category=category,
            serial_number=serial_number.strip().upper(),
            daily_rate=quantize_money(daily_rate),
            replacement_value=quantize_money(replacement_value),
        )

    def update(
        self,
        *,
        name: str | None = None,
        category: EquipmentCategory | None = None,
        daily_rate: Decimal | None = None,
        replacement_value: Decimal | None = None,
        status: EquipmentStatus | None = None,
    ) -> None:
        """Atualiza atributos operacionais e tarifa do equipamento."""
        if name is not None:
            self.name = name.strip()
        if category is not None:
            self.category = category
        if daily_rate is not None:
            if daily_rate <= Decimal("0"):
                raise BusinessRuleError("Tarifa diaria deve ser maior que zero.")
            self.daily_rate = quantize_money(daily_rate)
        if replacement_value is not None:
            if replacement_value <= Decimal("0"):
                raise BusinessRuleError("Valor de reposicao deve ser maior que zero.")
            self.replacement_value = quantize_money(replacement_value)
        if status is not None:
            self.transition_status(status)
        self.updated_at = utc_now()

    def transition_status(self, target_status: EquipmentStatus) -> None:
        """Valida e executa mudanca de estado operacional."""
        if self.status == EquipmentStatus.RETIRED and target_status != EquipmentStatus.RETIRED:
            raise InvalidStateTransitionError(
                self.status.value, target_status.value, entity="Equipment"
            )
        self.status = target_status
        if target_status == EquipmentStatus.RETIRED:
            self.active = False
        self.updated_at = utc_now()

    def retire(self) -> None:
        """Desativa permanentemente o equipamento (soft delete operacional)."""
        self.transition_status(EquipmentStatus.RETIRED)


@dataclass(frozen=True)
class RentalItem:
    """Item pertencente a uma reserva de equipamentos."""

    equipment_id: str
    equipment_name: str
    daily_rate: Decimal
    replacement_value: Decimal


@dataclass(frozen=True)
class PriceLineItem:
    """Linha detalhada do demonstrativo financeiro de locacao ou fatura."""

    code: str
    description: str
    amount: Decimal


@dataclass(frozen=True)
class PricingBreakdown:
    """Demonstrativo financeiro completo calculado para uma locacao."""

    days: int
    base_subtotal: Decimal
    discount_amount: Decimal
    addons_amount: Decimal
    deposit_amount: Decimal
    late_fee_amount: Decimal
    cancellation_fee_amount: Decimal
    total_amount: Decimal
    lines: list[PriceLineItem]

    @property
    def credit_exposure(self) -> Decimal:
        """Exposicao financeira total considerada na analise de credito."""
        return quantize_money(self.total_amount + self.deposit_amount)


@dataclass
class Rental:
    """Raiz de agregado que governa reservas, locacoes e maquina de estados."""

    id: str
    customer_id: str
    start_date: date
    end_date: date
    status: RentalStatus
    items: list[RentalItem]
    addons: list[AddonType]
    pricing: PricingBreakdown
    notes: str | None = None
    picked_up_at: datetime | None = None
    returned_at: datetime | None = None
    cancelled_at: datetime | None = None
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime = field(default_factory=utc_now)

    def ensure_draft(self) -> None:
        """Garante que alteracoes estruturais ocorram apenas em rascunho."""
        if self.status != RentalStatus.DRAFT:
            raise BusinessRuleError(
                "Somente reservas em rascunho (DRAFT) podem ser editadas.",
                code="RENTAL_NOT_EDITABLE",
                details={"status": self.status.value},
            )

    def update_draft(
        self,
        *,
        start_date: date,
        end_date: date,
        items: list[RentalItem],
        addons: list[AddonType],
        pricing: PricingBreakdown,
        notes: str | None,
    ) -> None:
        """Atualiza janela, itens, adicionais e demonstrativo em rascunho."""
        self.ensure_draft()
        self.start_date = start_date
        self.end_date = end_date
        self.items = items
        self.addons = addons
        self.pricing = pricing
        self.notes = notes
        self.updated_at = utc_now()

    def confirm(self) -> None:
        """Transiciona a reserva de DRAFT para CONFIRMED."""
        if self.status != RentalStatus.DRAFT:
            raise InvalidStateTransitionError(self.status.value, RentalStatus.CONFIRMED.value)
        self.status = RentalStatus.CONFIRMED
        self.updated_at = utc_now()

    def pickup(self) -> None:
        """Registra retirada dos equipamentos (CONFIRMED -> ACTIVE)."""
        if self.status != RentalStatus.CONFIRMED:
            raise InvalidStateTransitionError(self.status.value, RentalStatus.ACTIVE.value)
        self.status = RentalStatus.ACTIVE
        self.picked_up_at = utc_now()
        self.updated_at = self.picked_up_at

    def complete_return(self, *, late_fee: Decimal, overdue_days: int) -> None:
        """Registra devolucao (ACTIVE -> RETURNED) e incorpora multa por atraso."""
        if self.status != RentalStatus.ACTIVE:
            raise InvalidStateTransitionError(self.status.value, RentalStatus.RETURNED.value)
        new_lines = list(self.pricing.lines)
        if late_fee > Decimal("0"):
            new_lines.append(
                PriceLineItem(
                    code="LATE_FEE",
                    description=f"Multa por atraso na devolucao ({overdue_days} dia(s))",
                    amount=quantize_money(late_fee),
                )
            )
        new_total = quantize_money(self.pricing.total_amount + late_fee)
        self.pricing = PricingBreakdown(
            days=self.pricing.days,
            base_subtotal=self.pricing.base_subtotal,
            discount_amount=self.pricing.discount_amount,
            addons_amount=self.pricing.addons_amount,
            deposit_amount=self.pricing.deposit_amount,
            late_fee_amount=quantize_money(late_fee),
            cancellation_fee_amount=self.pricing.cancellation_fee_amount,
            total_amount=new_total,
            lines=new_lines,
        )
        self.status = RentalStatus.RETURNED
        self.returned_at = utc_now()
        self.updated_at = self.returned_at

    def cancel(self, *, cancellation_fee: Decimal, reason_label: str) -> None:
        """Cancela a reserva a partir de DRAFT ou CONFIRMED aplicando taxa."""
        if self.status not in (RentalStatus.DRAFT, RentalStatus.CONFIRMED):
            raise InvalidStateTransitionError(self.status.value, RentalStatus.CANCELLED.value)
        new_lines = list(self.pricing.lines)
        if cancellation_fee > Decimal("0"):
            new_lines.append(
                PriceLineItem(
                    code="CANCELLATION_FEE",
                    description=reason_label,
                    amount=quantize_money(cancellation_fee),
                )
            )
        new_total = (
            quantize_money(cancellation_fee)
            if self.status == RentalStatus.CONFIRMED
            else Decimal("0.00")
        )
        self.pricing = PricingBreakdown(
            days=self.pricing.days,
            base_subtotal=self.pricing.base_subtotal,
            discount_amount=self.pricing.discount_amount,
            addons_amount=self.pricing.addons_amount,
            deposit_amount=Decimal("0.00"),
            late_fee_amount=self.pricing.late_fee_amount,
            cancellation_fee_amount=quantize_money(cancellation_fee),
            total_amount=new_total,
            lines=new_lines,
        )
        self.status = RentalStatus.CANCELLED
        self.cancelled_at = utc_now()
        self.updated_at = self.cancelled_at


@dataclass
class Invoice:
    """Fatura detalhada emitida na confirmacao da locacao."""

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
    payment_method: PaymentMethod | None = None
    transaction_id: str | None = None
    line_items: list[PriceLineItem] = field(default_factory=list)
    issued_at: datetime = field(default_factory=utc_now)
    paid_at: datetime | None = None

    @classmethod
    def from_rental(cls, rental: Rental) -> Invoice:
        """Gera uma fatura pendente a partir do demonstrativo da locacao."""
        p = rental.pricing
        return cls(
            id=str(uuid4()),
            rental_id=rental.id,
            customer_id=rental.customer_id,
            subtotal=p.base_subtotal,
            discount_amount=p.discount_amount,
            addons_amount=p.addons_amount,
            late_fee_amount=p.late_fee_amount,
            cancellation_fee_amount=p.cancellation_fee_amount,
            deposit_amount=p.deposit_amount,
            total_amount=p.total_amount,
            paid_amount=Decimal("0.00"),
            refunded_amount=Decimal("0.00"),
            status=InvoiceStatus.PENDING,
            line_items=list(p.lines),
        )

    def mark_paid(self, *, payment_method: PaymentMethod, transaction_id: str) -> None:
        """Liquida a fatura apos aprovacao no gateway de pagamento."""
        if self.status == InvoiceStatus.PAID:
            raise BusinessRuleError("Fatura ja se encontra paga.", code="INVOICE_ALREADY_PAID")
        if self.status in (InvoiceStatus.CANCELLED, InvoiceStatus.REFUNDED):
            raise BusinessRuleError(
                "Nao e possivel pagar uma fatura cancelada ou estornada.",
                code="INVOICE_NOT_PAYABLE",
            )
        self.status = InvoiceStatus.PAID
        self.payment_method = payment_method
        self.transaction_id = transaction_id
        self.paid_amount = self.total_amount
        self.paid_at = utc_now()

    def add_late_fee(self, *, late_fee: Decimal, overdue_days: int) -> None:
        """Incorpora multa por atraso na fatura apos devolucao tardia."""
        if late_fee <= Decimal("0"):
            return
        fee = quantize_money(late_fee)
        self.late_fee_amount = quantize_money(self.late_fee_amount + fee)
        self.total_amount = quantize_money(self.total_amount + fee)
        self.line_items.append(
            PriceLineItem(
                code="LATE_FEE",
                description=f"Multa por atraso na devolucao ({overdue_days} dia(s))",
                amount=fee,
            )
        )
        if self.status == InvoiceStatus.PAID and self.paid_amount < self.total_amount:
            # Fatura volta a ficar pendente pela diferenca da multa caso ja estivesse paga
            self.status = InvoiceStatus.PENDING

    def apply_cancellation(self, *, cancellation_fee: Decimal, reason_label: str) -> Decimal:
        """Atualiza fatura no cancelamento e retorna valor a ser estornado se aplicavel."""
        fee = quantize_money(cancellation_fee)
        self.cancellation_fee_amount = fee
        self.total_amount = fee
        self.deposit_amount = Decimal("0.00")
        if fee > Decimal("0"):
            self.line_items.append(
                PriceLineItem(code="CANCELLATION_FEE", description=reason_label, amount=fee)
            )
        if self.paid_amount == Decimal("0"):
            self.status = InvoiceStatus.CANCELLED if fee == Decimal("0") else InvoiceStatus.PENDING
            return Decimal("0.00")
        refund_due = quantize_money(max(Decimal("0.00"), self.paid_amount - fee))
        self.refunded_amount = refund_due
        self.status = (
            InvoiceStatus.REFUNDED
            if refund_due >= self.paid_amount
            else InvoiceStatus.PARTIALLY_REFUNDED
        )
        return refund_due
