"""Adaptadores concretos de repositorio usando SQLAlchemy 2.0."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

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
from gearflow.domain.ports import (
    CustomerRepository,
    EquipmentRepository,
    InvoiceRepository,
    RentalRepository,
)
from gearflow.infrastructure.models import (
    CustomerModel,
    EquipmentModel,
    InvoiceModel,
    RentalItemModel,
    RentalModel,
)


def _serialize_lines(lines: list[PriceLineItem]) -> list[dict[str, str]]:
    return [
        {"code": line.code, "description": line.description, "amount": str(line.amount)}
        for line in lines
    ]


def _deserialize_lines(raw_lines: list[dict[str, str]]) -> list[PriceLineItem]:
    return [
        PriceLineItem(
            code=item["code"],
            description=item["description"],
            amount=Decimal(item["amount"]),
        )
        for item in raw_lines
    ]


class SQLAlchemyCustomerRepository(CustomerRepository):
    """Repositorio SQLAlchemy para clientes."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def save(self, customer: Customer) -> Customer:
        """Persiste ou atualiza um cliente no banco relacional."""
        model = self._session.get(CustomerModel, customer.id)
        if model is None:
            model = CustomerModel(id=customer.id)
            self._session.add(model)
        model.name = customer.name
        model.email = customer.email
        model.document = customer.document
        model.profile = customer.profile.value
        model.credit_limit = customer.credit_limit
        model.active = customer.active
        model.created_at = customer.created_at
        model.updated_at = customer.updated_at
        self._session.commit()
        self._session.refresh(model)
        return self._to_entity(model)

    def get_by_id(self, customer_id: str) -> Customer | None:
        """Busca cliente por ID."""
        model = self._session.get(CustomerModel, customer_id)
        return self._to_entity(model) if model is not None else None

    def get_by_email(self, email: str) -> Customer | None:
        """Busca cliente por e-mail."""
        stmt = select(CustomerModel).where(CustomerModel.email == email)
        model = self._session.scalar(stmt)
        return self._to_entity(model) if model is not None else None

    def get_by_document(self, document: str) -> Customer | None:
        """Busca cliente por documento."""
        stmt = select(CustomerModel).where(CustomerModel.document == document)
        model = self._session.scalar(stmt)
        return self._to_entity(model) if model is not None else None

    def list_all(
        self,
        *,
        profile: CustomerProfile | None = None,
        active: bool | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Customer], int]:
        """Lista clientes aplicando filtros e paginacao."""
        stmt = select(CustomerModel)
        count_stmt = select(func.count(CustomerModel.id))
        if profile is not None:
            stmt = stmt.where(CustomerModel.profile == profile.value)
            count_stmt = count_stmt.where(CustomerModel.profile == profile.value)
        if active is not None:
            stmt = stmt.where(CustomerModel.active.is_(active))
            count_stmt = count_stmt.where(CustomerModel.active.is_(active))
        total = self._session.scalar(count_stmt) or 0
        models = self._session.scalars(
            stmt.order_by(CustomerModel.created_at.desc()).offset(offset).limit(limit)
        ).all()
        return [self._to_entity(m) for m in models], int(total)

    @staticmethod
    def _to_entity(model: CustomerModel) -> Customer:
        return Customer(
            id=model.id,
            name=model.name,
            email=model.email,
            document=model.document,
            profile=CustomerProfile(model.profile),
            credit_limit=Decimal(model.credit_limit),
            active=model.active,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )


class SQLAlchemyEquipmentRepository(EquipmentRepository):
    """Repositorio SQLAlchemy para equipamentos."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def save(self, equipment: Equipment) -> Equipment:
        """Persiste ou atualiza um equipamento."""
        model = self._session.get(EquipmentModel, equipment.id)
        if model is None:
            model = EquipmentModel(id=equipment.id)
            self._session.add(model)
        model.name = equipment.name
        model.category = equipment.category.value
        model.serial_number = equipment.serial_number
        model.daily_rate = equipment.daily_rate
        model.replacement_value = equipment.replacement_value
        model.status = equipment.status.value
        model.active = equipment.active
        model.created_at = equipment.created_at
        model.updated_at = equipment.updated_at
        self._session.commit()
        self._session.refresh(model)
        return self._to_entity(model)

    def get_by_id(self, equipment_id: str) -> Equipment | None:
        """Busca equipamento por ID."""
        model = self._session.get(EquipmentModel, equipment_id)
        return self._to_entity(model) if model is not None else None

    def get_by_serial(self, serial_number: str) -> Equipment | None:
        """Busca equipamento por numero de serie."""
        stmt = select(EquipmentModel).where(EquipmentModel.serial_number == serial_number)
        model = self._session.scalar(stmt)
        return self._to_entity(model) if model is not None else None

    def get_many_by_ids(self, equipment_ids: list[str]) -> list[Equipment]:
        """Busca equipamentos cujos IDs estejam na lista informada."""
        if not equipment_ids:
            return []
        stmt = select(EquipmentModel).where(EquipmentModel.id.in_(equipment_ids))
        models = self._session.scalars(stmt).all()
        return [self._to_entity(m) for m in models]

    def list_all(
        self,
        *,
        category: EquipmentCategory | None = None,
        status: EquipmentStatus | None = None,
        active: bool | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Equipment], int]:
        """Lista equipamentos com filtros e paginacao."""
        stmt = select(EquipmentModel)
        count_stmt = select(func.count(EquipmentModel.id))
        if category is not None:
            stmt = stmt.where(EquipmentModel.category == category.value)
            count_stmt = count_stmt.where(EquipmentModel.category == category.value)
        if status is not None:
            stmt = stmt.where(EquipmentModel.status == status.value)
            count_stmt = count_stmt.where(EquipmentModel.status == status.value)
        if active is not None:
            stmt = stmt.where(EquipmentModel.active.is_(active))
            count_stmt = count_stmt.where(EquipmentModel.active.is_(active))
        total = self._session.scalar(count_stmt) or 0
        models = self._session.scalars(
            stmt.order_by(EquipmentModel.created_at.desc()).offset(offset).limit(limit)
        ).all()
        return [self._to_entity(m) for m in models], int(total)

    @staticmethod
    def _to_entity(model: EquipmentModel) -> Equipment:
        return Equipment(
            id=model.id,
            name=model.name,
            category=EquipmentCategory(model.category),
            serial_number=model.serial_number,
            daily_rate=Decimal(model.daily_rate),
            replacement_value=Decimal(model.replacement_value),
            status=EquipmentStatus(model.status),
            active=model.active,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )


class SQLAlchemyRentalRepository(RentalRepository):
    """Repositorio SQLAlchemy para agregados Rental."""

    _OPEN_STATUSES = [RentalStatus.CONFIRMED.value, RentalStatus.ACTIVE.value]

    def __init__(self, session: Session) -> None:
        self._session = session

    def save(self, rental: Rental) -> Rental:
        """Persiste ou atualiza agregado Rental e seus itens."""
        model = self._session.get(RentalModel, rental.id)
        if model is None:
            model = RentalModel(id=rental.id)
            self._session.add(model)
        self._copy_fields(model, rental)
        model.items.clear()
        self._session.flush()
        for item in rental.items:
            model.items.append(
                RentalItemModel(
                    equipment_id=item.equipment_id,
                    equipment_name=item.equipment_name,
                    daily_rate=item.daily_rate,
                    replacement_value=item.replacement_value,
                )
            )
        self._session.commit()
        self._session.refresh(model)
        return self._to_entity(model)

    def get_by_id(self, rental_id: str) -> Rental | None:
        """Busca locacao por ID."""
        model = self._session.get(RentalModel, rental_id)
        return self._to_entity(model) if model is not None else None

    def delete(self, rental_id: str) -> None:
        """Remove fisicamente uma reserva em rascunho."""
        model = self._session.get(RentalModel, rental_id)
        if model is not None:
            self._session.delete(model)
            self._session.commit()

    def list_all(
        self,
        *,
        status: RentalStatus | None = None,
        customer_id: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Rental], int]:
        """Lista reservas com filtros e paginacao."""
        stmt = select(RentalModel)
        count_stmt = select(func.count(RentalModel.id))
        if status is not None:
            stmt = stmt.where(RentalModel.status == status.value)
            count_stmt = count_stmt.where(RentalModel.status == status.value)
        if customer_id is not None:
            stmt = stmt.where(RentalModel.customer_id == customer_id)
            count_stmt = count_stmt.where(RentalModel.customer_id == customer_id)
        total = self._session.scalar(count_stmt) or 0
        models = self._session.scalars(
            stmt.order_by(RentalModel.created_at.desc()).offset(offset).limit(limit)
        ).all()
        return [self._to_entity(m) for m in models], int(total)

    def find_overlapping_equipment_ids(
        self,
        *,
        equipment_ids: list[str],
        start_date: date,
        end_date: date,
        exclude_rental_id: str | None = None,
    ) -> list[str]:
        """Detecta equipamentos com agenda ocupada por reservas CONFIRMED ou ACTIVE."""
        if not equipment_ids:
            return []
        stmt = (
            select(RentalItemModel.equipment_id)
            .join(RentalModel, RentalItemModel.rental_id == RentalModel.id)
            .where(
                RentalItemModel.equipment_id.in_(equipment_ids),
                RentalModel.status.in_(self._OPEN_STATUSES),
                RentalModel.start_date <= end_date,
                RentalModel.end_date >= start_date,
            )
            .distinct()
        )
        if exclude_rental_id is not None:
            stmt = stmt.where(RentalModel.id != exclude_rental_id)
        return list(self._session.scalars(stmt).all())

    def has_open_rentals_for_equipment(self, equipment_id: str) -> bool:
        """Verifica se ha reservas CONFIRMED ou ACTIVE vinculadas ao equipamento."""
        stmt = (
            select(func.count(RentalItemModel.id))
            .join(RentalModel, RentalItemModel.rental_id == RentalModel.id)
            .where(
                RentalItemModel.equipment_id == equipment_id,
                RentalModel.status.in_(self._OPEN_STATUSES),
            )
        )
        return (self._session.scalar(stmt) or 0) > 0

    @staticmethod
    def _copy_fields(model: RentalModel, rental: Rental) -> None:
        model.customer_id = rental.customer_id
        model.start_date = rental.start_date
        model.end_date = rental.end_date
        model.status = rental.status.value
        model.addons = [addon.value for addon in rental.addons]
        model.days = rental.pricing.days
        model.base_subtotal = rental.pricing.base_subtotal
        model.discount_amount = rental.pricing.discount_amount
        model.addons_amount = rental.pricing.addons_amount
        model.deposit_amount = rental.pricing.deposit_amount
        model.late_fee_amount = rental.pricing.late_fee_amount
        model.cancellation_fee_amount = rental.pricing.cancellation_fee_amount
        model.total_amount = rental.pricing.total_amount
        model.pricing_lines = _serialize_lines(rental.pricing.lines)
        model.notes = rental.notes
        model.picked_up_at = rental.picked_up_at
        model.returned_at = rental.returned_at
        model.cancelled_at = rental.cancelled_at
        model.created_at = rental.created_at
        model.updated_at = rental.updated_at

    @staticmethod
    def _to_entity(model: RentalModel) -> Rental:
        return Rental(
            id=model.id,
            customer_id=model.customer_id,
            start_date=model.start_date,
            end_date=model.end_date,
            status=RentalStatus(model.status),
            items=[
                RentalItem(
                    equipment_id=item.equipment_id,
                    equipment_name=item.equipment_name,
                    daily_rate=Decimal(item.daily_rate),
                    replacement_value=Decimal(item.replacement_value),
                )
                for item in model.items
            ],
            addons=[AddonType(a) for a in model.addons],
            pricing=PricingBreakdown(
                days=model.days,
                base_subtotal=Decimal(model.base_subtotal),
                discount_amount=Decimal(model.discount_amount),
                addons_amount=Decimal(model.addons_amount),
                deposit_amount=Decimal(model.deposit_amount),
                late_fee_amount=Decimal(model.late_fee_amount),
                cancellation_fee_amount=Decimal(model.cancellation_fee_amount),
                total_amount=Decimal(model.total_amount),
                lines=_deserialize_lines(model.pricing_lines),
            ),
            notes=model.notes,
            picked_up_at=model.picked_up_at,
            returned_at=model.returned_at,
            cancelled_at=model.cancelled_at,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )


class SQLAlchemyInvoiceRepository(InvoiceRepository):
    """Repositorio SQLAlchemy para faturas."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def save(self, invoice: Invoice) -> Invoice:
        """Persiste ou atualiza uma fatura."""
        model = self._session.get(InvoiceModel, invoice.id)
        if model is None:
            model = InvoiceModel(id=invoice.id)
            self._session.add(model)
        model.rental_id = invoice.rental_id
        model.customer_id = invoice.customer_id
        model.subtotal = invoice.subtotal
        model.discount_amount = invoice.discount_amount
        model.addons_amount = invoice.addons_amount
        model.late_fee_amount = invoice.late_fee_amount
        model.cancellation_fee_amount = invoice.cancellation_fee_amount
        model.deposit_amount = invoice.deposit_amount
        model.total_amount = invoice.total_amount
        model.paid_amount = invoice.paid_amount
        model.refunded_amount = invoice.refunded_amount
        model.status = invoice.status.value
        model.payment_method = (
            invoice.payment_method.value if invoice.payment_method is not None else None
        )
        model.transaction_id = invoice.transaction_id
        model.line_items = _serialize_lines(invoice.line_items)
        model.issued_at = invoice.issued_at
        model.paid_at = invoice.paid_at
        self._session.commit()
        self._session.refresh(model)
        return self._to_entity(model)

    def get_by_id(self, invoice_id: str) -> Invoice | None:
        """Busca fatura por ID."""
        model = self._session.get(InvoiceModel, invoice_id)
        return self._to_entity(model) if model is not None else None

    def get_by_rental_id(self, rental_id: str) -> Invoice | None:
        """Busca fatura vinculada a uma locacao."""
        stmt = select(InvoiceModel).where(InvoiceModel.rental_id == rental_id)
        model = self._session.scalar(stmt)
        return self._to_entity(model) if model is not None else None

    def list_all(
        self,
        *,
        status: InvoiceStatus | None = None,
        customer_id: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Invoice], int]:
        """Lista faturas com filtros e paginacao."""
        stmt = select(InvoiceModel)
        count_stmt = select(func.count(InvoiceModel.id))
        if status is not None:
            stmt = stmt.where(InvoiceModel.status == status.value)
            count_stmt = count_stmt.where(InvoiceModel.status == status.value)
        if customer_id is not None:
            stmt = stmt.where(InvoiceModel.customer_id == customer_id)
            count_stmt = count_stmt.where(InvoiceModel.customer_id == customer_id)
        total = self._session.scalar(count_stmt) or 0
        models = self._session.scalars(
            stmt.order_by(InvoiceModel.issued_at.desc()).offset(offset).limit(limit)
        ).all()
        return [self._to_entity(m) for m in models], int(total)

    @staticmethod
    def _to_entity(model: InvoiceModel) -> Invoice:
        return Invoice(
            id=model.id,
            rental_id=model.rental_id,
            customer_id=model.customer_id,
            subtotal=Decimal(model.subtotal),
            discount_amount=Decimal(model.discount_amount),
            addons_amount=Decimal(model.addons_amount),
            late_fee_amount=Decimal(model.late_fee_amount),
            cancellation_fee_amount=Decimal(model.cancellation_fee_amount),
            deposit_amount=Decimal(model.deposit_amount),
            total_amount=Decimal(model.total_amount),
            paid_amount=Decimal(model.paid_amount),
            refunded_amount=Decimal(model.refunded_amount),
            status=InvoiceStatus(model.status),
            payment_method=(
                PaymentMethod(model.payment_method) if model.payment_method is not None else None
            ),
            transaction_id=model.transaction_id,
            line_items=_deserialize_lines(model.line_items),
            issued_at=model.issued_at,
            paid_at=model.paid_at,
        )
