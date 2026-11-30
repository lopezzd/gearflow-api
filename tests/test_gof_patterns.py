"""Testes unitarios para os padroes GoF Strategy, Decorator e Factory."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from gearflow.domain.entities import RentalItem
from gearflow.domain.enums import AddonType, CustomerProfile, RentalStatus
from gearflow.domain.exceptions import BusinessRuleError
from gearflow.domain.factories import (
    CustomerPolicyFactory,
    PricingStrategyFactory,
    RentalFactory,
)
from gearflow.domain.pricing.decorators import build_price_calculator
from gearflow.domain.pricing.strategies import (
    CorporatePricingStrategy,
    IndividualPricingStrategy,
    PartnerStudioPricingStrategy,
    PricingContext,
    calculate_cancellation_fee,
    calculate_late_fee,
)


def _sample_items() -> list[RentalItem]:
    return [
        RentalItem(
            equipment_id="eq-1",
            equipment_name="Sony FX6",
            daily_rate=Decimal("1000.00"),
            replacement_value=Decimal("45000.00"),
        ),
        RentalItem(
            equipment_id="eq-2",
            equipment_name="Lente 24-70mm GM",
            daily_rate=Decimal("200.00"),
            replacement_value=Decimal("14000.00"),
        ),
    ]


def test_pricing_strategy_factory_selects_expected_strategies() -> None:
    """Factory deve mapear cada perfil para sua Strategy concreta."""
    assert isinstance(
        PricingStrategyFactory.create(CustomerProfile.INDIVIDUAL),
        IndividualPricingStrategy,
    )
    assert isinstance(
        PricingStrategyFactory.create(CustomerProfile.CORPORATE),
        CorporatePricingStrategy,
    )
    assert isinstance(
        PricingStrategyFactory.create(CustomerProfile.PARTNER_STUDIO),
        PartnerStudioPricingStrategy,
    )


def test_strategies_apply_distinct_discounts_and_deposits() -> None:
    """Strategies devem aplicar descontos por prazo e taxas de caucao distintas."""
    items = _sample_items()
    short_ctx = PricingContext(
        customer_profile=CustomerProfile.INDIVIDUAL,
        items=items,
        days=2,
        start_date=date(2026, 5, 1),
        end_date=date(2026, 5, 2),
    )

    ind = IndividualPricingStrategy().calculate(short_ctx)
    assert ind.base_subtotal == Decimal("2400.00")
    assert ind.discount_amount == Decimal("0.00")
    assert ind.deposit_amount == Decimal("720.00")
    assert ind.total_amount == Decimal("2400.00")

    corp = CorporatePricingStrategy().calculate(short_ctx)
    assert corp.discount_amount == Decimal("240.00")
    assert corp.total_amount == Decimal("2160.00")
    assert corp.deposit_amount == Decimal("324.00")

    partner_long_ctx = PricingContext(
        customer_profile=CustomerProfile.PARTNER_STUDIO,
        items=items,
        days=5,
        start_date=date(2026, 5, 1),
        end_date=date(2026, 5, 5),
    )
    partner = PartnerStudioPricingStrategy().calculate(partner_long_ctx)
    # 5 dias * 1200 = 6000; 25% desconto = 1500; caucao isenta = 0
    assert partner.base_subtotal == Decimal("6000.00")
    assert partner.discount_amount == Decimal("1500.00")
    assert partner.total_amount == Decimal("4500.00")
    assert partner.deposit_amount == Decimal("0.00")


def test_decorator_chain_composes_addons_and_reduces_deposit() -> None:
    """Decorators devem empilhar taxas de adicionais e reduzir caucao com seguro."""
    items = _sample_items()
    ctx = PricingContext(
        customer_profile=CustomerProfile.INDIVIDUAL,
        items=items,
        days=2,
        start_date=date(2026, 5, 1),
        end_date=date(2026, 5, 2),
    )
    calculator = build_price_calculator(
        IndividualPricingStrategy(),
        [
            AddonType.DAMAGE_INSURANCE,
            AddonType.EXPRESS_DELIVERY,
            AddonType.OPERATOR_TECHNICIAN,
            AddonType.DAMAGE_INSURANCE,  # duplicado deve ser ignorado
        ],
    )
    breakdown = calculator.calculate(ctx)
    # Base = 2400; Seguro 12% = 288 (caucao 720 -> 360); Entrega = 120; Tecnico 2*350 = 700
    assert breakdown.addons_amount == Decimal("1108.00")
    assert breakdown.deposit_amount == Decimal("360.00")
    assert breakdown.total_amount == Decimal("3508.00")
    assert len(breakdown.lines) == 4


def test_rental_factory_and_customer_policy_validations() -> None:
    """Factories devem validar limites de datas, itens duplicados e politicas padrao."""
    partner_policy = CustomerPolicyFactory.get_default_policy(CustomerProfile.PARTNER_STUDIO)
    assert partner_policy.credit_limit == Decimal("60000.00")
    assert partner_policy.deposit_rate == Decimal("0.00")

    with pytest.raises(BusinessRuleError):
        RentalFactory.validate_dates(date(2026, 5, 10), date(2026, 5, 5))

    with pytest.raises(BusinessRuleError):
        RentalFactory.validate_dates(date(2026, 1, 1), date(2026, 5, 1))

    with pytest.raises(BusinessRuleError):
        RentalFactory.validate_items([])

    item = _sample_items()[0]
    with pytest.raises(BusinessRuleError):
        RentalFactory.validate_items([item, item])


def test_late_fee_and_cancellation_policies() -> None:
    """Politicas de multa e cancelamento devem calcular valores conforme prazo."""
    items = _sample_items()
    overdue_days, late_fee = calculate_late_fee(
        items, expected_end=date(2026, 5, 5), actual_return=date(2026, 5, 7)
    )
    assert overdue_days == 2
    # 1200 * 1.5 * 2 = 3600
    assert late_fee == Decimal("3600.00")

    fee_early, _ = calculate_cancellation_fee(
        status=RentalStatus.CONFIRMED,
        start_date=date(2026, 5, 10),
        cancellation_date=date(2026, 5, 7),
        rental_total=Decimal("1000.00"),
    )
    assert fee_early == Decimal("0.00")

    fee_24h, _ = calculate_cancellation_fee(
        status=RentalStatus.CONFIRMED,
        start_date=date(2026, 5, 10),
        cancellation_date=date(2026, 5, 9),
        rental_total=Decimal("1000.00"),
    )
    assert fee_24h == Decimal("200.00")

    fee_same_day, _ = calculate_cancellation_fee(
        status=RentalStatus.CONFIRMED,
        start_date=date(2026, 5, 10),
        cancellation_date=date(2026, 5, 10),
        rental_total=Decimal("1000.00"),
    )
    assert fee_same_day == Decimal("500.00")
