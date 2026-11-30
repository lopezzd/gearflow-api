"""Padrao GoF Factory para politicas de cliente, estrategias de preco e reservas."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from uuid import uuid4

from gearflow.domain.entities import CustomerPolicy, Rental, RentalItem
from gearflow.domain.enums import AddonType, CustomerProfile, RentalStatus
from gearflow.domain.exceptions import BusinessRuleError
from gearflow.domain.pricing.decorators import build_price_calculator
from gearflow.domain.pricing.strategies import (
    CorporatePricingStrategy,
    IndividualPricingStrategy,
    PartnerStudioPricingStrategy,
    PricingContext,
    PricingStrategy,
)


class CustomerPolicyFactory:
    """Fabrica de politicas comerciais padrao por perfil de cliente."""

    _POLICIES: dict[CustomerProfile, CustomerPolicy] = {
        CustomerProfile.INDIVIDUAL: CustomerPolicy(
            credit_limit=Decimal("5000.00"),
            deposit_rate=Decimal("0.30"),
            base_discount_rate=Decimal("0.00"),
        ),
        CustomerProfile.CORPORATE: CustomerPolicy(
            credit_limit=Decimal("25000.00"),
            deposit_rate=Decimal("0.15"),
            base_discount_rate=Decimal("0.10"),
        ),
        CustomerProfile.PARTNER_STUDIO: CustomerPolicy(
            credit_limit=Decimal("60000.00"),
            deposit_rate=Decimal("0.00"),
            base_discount_rate=Decimal("0.20"),
        ),
    }

    @classmethod
    def get_default_policy(cls, profile: CustomerProfile) -> CustomerPolicy:
        """Retorna a politica comercial padrao para o perfil informado."""
        return cls._POLICIES[profile]


class PricingStrategyFactory:
    """Fabrica que instancia a Strategy de precificacao adequada ao perfil."""

    _STRATEGIES: dict[CustomerProfile, type[PricingStrategy]] = {
        CustomerProfile.INDIVIDUAL: IndividualPricingStrategy,
        CustomerProfile.CORPORATE: CorporatePricingStrategy,
        CustomerProfile.PARTNER_STUDIO: PartnerStudioPricingStrategy,
    }

    @classmethod
    def create(cls, profile: CustomerProfile) -> PricingStrategy:
        """Cria a instancia da estrategia de preco para o perfil do cliente."""
        strategy_cls = cls._STRATEGIES[profile]
        return strategy_cls()


class RentalFactory:
    """Fabrica de agregados Rental validando datas, itens e composicao de preco."""

    @staticmethod
    def validate_dates(start_date: date, end_date: date) -> int:
        """Valida janela de locacao e retorna quantidade inclusiva de diarias."""
        if end_date < start_date:
            raise BusinessRuleError(
                "A data de termino deve ser igual ou posterior a data de inicio.",
                code="INVALID_RENTAL_DATES",
            )
        days = (end_date - start_date).days + 1
        if days > 90:
            raise BusinessRuleError(
                "Locacoes nao podem ultrapassar 90 dias corridos.",
                code="RENTAL_DURATION_EXCEEDED",
            )
        return days

    @staticmethod
    def validate_items(items: list[RentalItem]) -> None:
        """Garante que haja ao menos um item e sem equipamentos duplicados."""
        if not items:
            raise BusinessRuleError(
                "A reserva deve conter ao menos um equipamento.",
                code="EMPTY_RENTAL_ITEMS",
            )
        ids = [item.equipment_id for item in items]
        if len(ids) != len(set(ids)):
            raise BusinessRuleError(
                "Nao e permitido repetir o mesmo equipamento na mesma reserva.",
                code="DUPLICATE_RENTAL_ITEM",
            )

    @classmethod
    def create_draft(
        cls,
        *,
        customer_id: str,
        customer_profile: CustomerProfile,
        start_date: date,
        end_date: date,
        items: list[RentalItem],
        addons: list[AddonType],
        notes: str | None = None,
    ) -> Rental:
        """Constroi uma reserva em rascunho com demonstrativo financeiro calculado."""
        days = cls.validate_dates(start_date, end_date)
        cls.validate_items(items)
        unique_addons = list(dict.fromkeys(addons))
        strategy = PricingStrategyFactory.create(customer_profile)
        calculator = build_price_calculator(strategy, unique_addons)
        breakdown = calculator.calculate(
            PricingContext(
                customer_profile=customer_profile,
                items=items,
                days=days,
                start_date=start_date,
                end_date=end_date,
            )
        )
        return Rental(
            id=str(uuid4()),
            customer_id=customer_id,
            start_date=start_date,
            end_date=end_date,
            status=RentalStatus.DRAFT,
            items=items,
            addons=unique_addons,
            pricing=breakdown,
            notes=notes,
        )
