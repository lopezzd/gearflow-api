"""Casos de uso de reservas, maquina de estados de locacao e faturamento."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from gearflow.application.availability_service import AvailabilityService
from gearflow.domain.entities import Customer, Equipment, Invoice, Rental, RentalItem
from gearflow.domain.enums import (
    AddonType,
    EquipmentStatus,
    InvoiceStatus,
    PaymentMethod,
    RentalStatus,
)
from gearflow.domain.exceptions import BusinessRuleError, EntityNotFoundError
from gearflow.domain.factories import PricingStrategyFactory, RentalFactory
from gearflow.domain.ports import (
    CustomerRepository,
    EquipmentRepository,
    InvoiceRepository,
    PaymentGatewayPort,
    RentalRepository,
)
from gearflow.domain.pricing.decorators import build_price_calculator
from gearflow.domain.pricing.strategies import (
    PricingContext,
    calculate_cancellation_fee,
    calculate_late_fee,
)


class RentalService:
    """Orquestra CRUD de reservas, transicoes de ciclo de vida e faturamento."""

    def __init__(
        self,
        *,
        rental_repo: RentalRepository,
        customer_repo: CustomerRepository,
        equipment_repo: EquipmentRepository,
        invoice_repo: InvoiceRepository,
        availability_service: AvailabilityService,
        payment_gateway: PaymentGatewayPort,
    ) -> None:
        self._rental_repo = rental_repo
        self._customer_repo = customer_repo
        self._equipment_repo = equipment_repo
        self._invoice_repo = invoice_repo
        self._availability = availability_service
        self._payment_gateway = payment_gateway

    def create_rental(
        self,
        *,
        customer_id: str,
        equipment_ids: list[str],
        start_date: date,
        end_date: date,
        addons: list[AddonType] | None = None,
        notes: str | None = None,
    ) -> Rental:
        """Cria uma reserva em rascunho (DRAFT) validando agenda, perfil e credito."""
        customer = self._get_active_customer(customer_id)
        RentalFactory.validate_dates(start_date, end_date)
        equipments = self._availability.ensure_equipments_available(
            equipment_ids=equipment_ids,
            start_date=start_date,
            end_date=end_date,
        )
        items = self._to_rental_items(equipments)
        rental = RentalFactory.create_draft(
            customer_id=customer.id,
            customer_profile=customer.profile,
            start_date=start_date,
            end_date=end_date,
            items=items,
            addons=addons or [],
            notes=notes,
        )
        customer.ensure_credit_available(rental.pricing.credit_exposure)
        return self._rental_repo.save(rental)

    def get_rental(self, rental_id: str) -> Rental:
        """Busca reserva por ID ou lanca EntityNotFoundError."""
        rental = self._rental_repo.get_by_id(rental_id)
        if rental is None:
            raise EntityNotFoundError("Locacao", rental_id)
        return rental

    def list_rentals(
        self,
        *,
        status: RentalStatus | None = None,
        customer_id: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Rental], int]:
        """Lista reservas com filtros por status e cliente."""
        return self._rental_repo.list_all(
            status=status,
            customer_id=customer_id,
            limit=limit,
            offset=offset,
        )

    def update_rental(
        self,
        rental_id: str,
        *,
        equipment_ids: list[str] | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        addons: list[AddonType] | None = None,
        notes: str | None = None,
    ) -> Rental:
        """Atualiza reserva enquanto estiver em DRAFT recalculando todo o demonstrativo."""
        rental = self.get_rental(rental_id)
        rental.ensure_draft()
        customer = self._get_active_customer(rental.customer_id)

        new_start = start_date or rental.start_date
        new_end = end_date or rental.end_date
        days = RentalFactory.validate_dates(new_start, new_end)

        target_eq_ids = (
            equipment_ids
            if equipment_ids is not None
            else [item.equipment_id for item in rental.items]
        )
        equipments = self._availability.ensure_equipments_available(
            equipment_ids=target_eq_ids,
            start_date=new_start,
            end_date=new_end,
            exclude_rental_id=rental.id,
        )
        new_items = self._to_rental_items(equipments)
        RentalFactory.validate_items(new_items)

        new_addons = list(dict.fromkeys(addons)) if addons is not None else rental.addons
        strategy = PricingStrategyFactory.create(customer.profile)
        breakdown = build_price_calculator(strategy, new_addons).calculate(
            PricingContext(
                customer_profile=customer.profile,
                items=new_items,
                days=days,
                start_date=new_start,
                end_date=new_end,
            )
        )
        customer.ensure_credit_available(breakdown.credit_exposure)
        rental.update_draft(
            start_date=new_start,
            end_date=new_end,
            items=new_items,
            addons=new_addons,
            pricing=breakdown,
            notes=notes if notes is not None else rental.notes,
        )
        return self._rental_repo.save(rental)

    def delete_rental(self, rental_id: str) -> None:
        """Exclui fisicamente uma reserva em rascunho (DRAFT)."""
        rental = self.get_rental(rental_id)
        rental.ensure_draft()
        self._rental_repo.delete(rental.id)

    def confirm_rental(
        self,
        rental_id: str,
        *,
        payment_method: PaymentMethod = PaymentMethod.CREDIT_CARD,
        pay_immediately: bool = False,
    ) -> tuple[Rental, Invoice]:
        """Confirma reserva, valida credito via gateway resiliente e gera fatura."""
        rental = self.get_rental(rental_id)
        rental.ensure_draft()
        customer = self._get_active_customer(rental.customer_id)

        equipment_ids = [item.equipment_id for item in rental.items]
        equipments = self._availability.ensure_equipments_available(
            equipment_ids=equipment_ids,
            start_date=rental.start_date,
            end_date=rental.end_date,
            exclude_rental_id=rental.id,
        )
        customer.ensure_credit_available(rental.pricing.credit_exposure)

        invoice = Invoice.from_rental(rental)
        if pay_immediately:
            result = self._payment_gateway.charge(
                invoice_id=invoice.id,
                customer_id=customer.id,
                amount=invoice.total_amount,
                method=payment_method,
            )
            invoice.mark_paid(payment_method=payment_method, transaction_id=result.transaction_id)
        else:
            auth = self._payment_gateway.authorize(
                rental_id=rental.id,
                customer_id=customer.id,
                amount=rental.pricing.credit_exposure,
                method=payment_method,
            )
            invoice.transaction_id = auth.transaction_id
            invoice.payment_method = payment_method

        rental.confirm()
        saved_rental = self._rental_repo.save(rental)
        saved_invoice = self._invoice_repo.save(invoice)
        self._mark_equipments_reserved(equipments)
        return saved_rental, saved_invoice

    def pickup_rental(self, rental_id: str) -> Rental:
        """Registra retirada dos equipamentos e inicia a locacao (ACTIVE)."""
        rental = self.get_rental(rental_id)
        rental.pickup()
        saved = self._rental_repo.save(rental)
        equipments = self._equipment_repo.get_many_by_ids(
            [item.equipment_id for item in rental.items]
        )
        self._mark_equipments_reserved(equipments)
        return saved

    def return_rental(
        self,
        rental_id: str,
        *,
        actual_return_date: date | None = None,
    ) -> tuple[Rental, Invoice | None]:
        """Registra devolucao, aplica multa por atraso se houver e libera equipamentos."""
        rental = self.get_rental(rental_id)
        effective_date = actual_return_date or date.today()
        overdue_days, late_fee = calculate_late_fee(
            rental.items,
            rental.end_date,
            effective_date,
        )
        rental.complete_return(late_fee=late_fee, overdue_days=overdue_days)
        saved_rental = self._rental_repo.save(rental)

        invoice = self._invoice_repo.get_by_rental_id(rental.id)
        if invoice is not None and late_fee > Decimal("0"):
            invoice.add_late_fee(late_fee=late_fee, overdue_days=overdue_days)
            invoice = self._invoice_repo.save(invoice)

        self._release_equipments_if_idle([item.equipment_id for item in rental.items])
        return saved_rental, invoice

    def cancel_rental(
        self,
        rental_id: str,
        *,
        cancellation_date: date | None = None,
    ) -> tuple[Rental, Invoice | None]:
        """Cancela reserva aplicando politica de antecedencia e eventual estorno."""
        rental = self.get_rental(rental_id)
        effective_date = cancellation_date or date.today()
        fee, reason_label = calculate_cancellation_fee(
            status=rental.status,
            start_date=rental.start_date,
            cancellation_date=effective_date,
            rental_total=rental.pricing.total_amount,
        )
        rental.cancel(cancellation_fee=fee, reason_label=reason_label)
        saved_rental = self._rental_repo.save(rental)

        invoice = self._invoice_repo.get_by_rental_id(rental.id)
        if invoice is not None:
            refund_due = invoice.apply_cancellation(
                cancellation_fee=fee,
                reason_label=reason_label,
            )
            if refund_due > Decimal("0") and invoice.transaction_id is not None:
                self._payment_gateway.refund(
                    transaction_id=invoice.transaction_id,
                    amount=refund_due,
                )
            invoice = self._invoice_repo.save(invoice)

        self._release_equipments_if_idle([item.equipment_id for item in rental.items])
        return saved_rental, invoice

    def _get_active_customer(self, customer_id: str) -> Customer:
        customer = self._customer_repo.get_by_id(customer_id)
        if customer is None:
            raise EntityNotFoundError("Cliente", customer_id)
        if not customer.active:
            raise BusinessRuleError(
                "Cliente inativo nao pode operar reservas.",
                code="INACTIVE_CUSTOMER",
            )
        return customer

    @staticmethod
    def _to_rental_items(equipments: list[Equipment]) -> list[RentalItem]:
        return [
            RentalItem(
                equipment_id=eq.id,
                equipment_name=eq.name,
                daily_rate=eq.daily_rate,
                replacement_value=eq.replacement_value,
            )
            for eq in equipments
        ]

    def _mark_equipments_reserved(self, equipments: list[Equipment]) -> None:
        for equipment in equipments:
            if equipment.status == EquipmentStatus.AVAILABLE:
                equipment.transition_status(EquipmentStatus.RESERVED)
                self._equipment_repo.save(equipment)

    def _release_equipments_if_idle(self, equipment_ids: list[str]) -> None:
        equipments = self._equipment_repo.get_many_by_ids(equipment_ids)
        for equipment in equipments:
            if equipment.status == EquipmentStatus.RESERVED and (
                not self._rental_repo.has_open_rentals_for_equipment(equipment.id)
            ):
                equipment.transition_status(EquipmentStatus.AVAILABLE)
                self._equipment_repo.save(equipment)


class InvoiceService:
    """Casos de uso de consulta e liquidacao de faturas."""

    def __init__(
        self,
        invoice_repo: InvoiceRepository,
        payment_gateway: PaymentGatewayPort,
    ) -> None:
        self._invoice_repo = invoice_repo
        self._payment_gateway = payment_gateway

    def get_invoice(self, invoice_id: str) -> Invoice:
        """Recupera fatura por ID ou lanca EntityNotFoundError."""
        invoice = self._invoice_repo.get_by_id(invoice_id)
        if invoice is None:
            raise EntityNotFoundError("Fatura", invoice_id)
        return invoice

    def list_invoices(
        self,
        *,
        status: InvoiceStatus | None = None,
        customer_id: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Invoice], int]:
        """Lista faturas com filtros por status e cliente."""
        return self._invoice_repo.list_all(
            status=status,
            customer_id=customer_id,
            limit=limit,
            offset=offset,
        )

    def pay_invoice(
        self,
        invoice_id: str,
        *,
        payment_method: PaymentMethod,
    ) -> Invoice:
        """Processa o pagamento de uma fatura pendente via gateway resiliente."""
        invoice = self.get_invoice(invoice_id)
        if invoice.status == InvoiceStatus.PAID:
            raise BusinessRuleError("Fatura ja se encontra paga.", code="INVOICE_ALREADY_PAID")
        if invoice.status in (InvoiceStatus.CANCELLED, InvoiceStatus.REFUNDED):
            raise BusinessRuleError(
                "Fatura cancelada ou estornada nao pode ser paga.",
                code="INVOICE_NOT_PAYABLE",
            )
        amount_to_charge = invoice.total_amount - invoice.paid_amount
        result = self._payment_gateway.charge(
            invoice_id=invoice.id,
            customer_id=invoice.customer_id,
            amount=amount_to_charge,
            method=payment_method,
        )
        invoice.mark_paid(payment_method=payment_method, transaction_id=result.transaction_id)
        return self._invoice_repo.save(invoice)
