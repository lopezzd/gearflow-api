"""Padrao GoF Strategy para politicas de precificacao, multa e cancelamento."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from gearflow.domain.entities import PriceLineItem, PricingBreakdown, RentalItem, quantize_money
from gearflow.domain.enums import CustomerProfile, RentalStatus


@dataclass(frozen=True)
class PricingContext:
    """Dados de entrada necessarios para calcular o demonstrativo de locacao."""

    customer_profile: CustomerProfile
    items: list[RentalItem]
    days: int
    start_date: date
    end_date: date


class PricingStrategy(ABC):
    """Interface Strategy para calculo da tarifa base, descontos e caucao."""

    profile_name: str
    base_discount_rate: Decimal
    deposit_rate: Decimal
    long_rental_threshold_days: int
    long_rental_extra_discount: Decimal

    def calculate(self, ctx: PricingContext) -> PricingBreakdown:
        """Executa o template de calculo usando os parametros da estrategia concreta."""
        daily_sum = sum((item.daily_rate for item in ctx.items), start=Decimal("0.00"))
        base_subtotal = quantize_money(daily_sum * Decimal(ctx.days))
        discount_rate = self._resolve_discount_rate(ctx.days)
        discount_amount = quantize_money(base_subtotal * discount_rate)
        net_rental = quantize_money(base_subtotal - discount_amount)
        deposit_amount = quantize_money(net_rental * self.deposit_rate)

        lines = [
            PriceLineItem(
                code="BASE_RENTAL",
                description=(f"Locacao base ({len(ctx.items)} equipamento(s) x {ctx.days} dia(s))"),
                amount=base_subtotal,
            )
        ]
        if discount_amount > Decimal("0"):
            pct = int(discount_rate * 100)
            lines.append(
                PriceLineItem(
                    code="PROFILE_DISCOUNT",
                    description=f"Desconto {self.profile_name} ({pct}%)",
                    amount=-discount_amount,
                )
            )
        return PricingBreakdown(
            days=ctx.days,
            base_subtotal=base_subtotal,
            discount_amount=discount_amount,
            addons_amount=Decimal("0.00"),
            deposit_amount=deposit_amount,
            late_fee_amount=Decimal("0.00"),
            cancellation_fee_amount=Decimal("0.00"),
            total_amount=net_rental,
            lines=lines,
        )

    @abstractmethod
    def _resolve_discount_rate(self, days: int) -> Decimal:
        """Define a aliquota total de desconto aplicavel conforme perfil e prazo."""


class IndividualPricingStrategy(PricingStrategy):
    """Estrategia para Pessoa Fisica: caucao padrao de 30% e bonus semanal de 5%."""

    profile_name = "Pessoa Fisica"
    base_discount_rate = Decimal("0.00")
    deposit_rate = Decimal("0.30")
    long_rental_threshold_days = 7
    long_rental_extra_discount = Decimal("0.05")

    def _resolve_discount_rate(self, days: int) -> Decimal:
        if days >= self.long_rental_threshold_days:
            return self.long_rental_extra_discount
        return self.base_discount_rate


class CorporatePricingStrategy(PricingStrategy):
    """Estrategia Corporativa: 10% base (+5% a partir de 7 dias) e caucao de 15%."""

    profile_name = "Corporativo"
    base_discount_rate = Decimal("0.10")
    deposit_rate = Decimal("0.15")
    long_rental_threshold_days = 7
    long_rental_extra_discount = Decimal("0.05")

    def _resolve_discount_rate(self, days: int) -> Decimal:
        if days >= self.long_rental_threshold_days:
            return self.base_discount_rate + self.long_rental_extra_discount
        return self.base_discount_rate


class PartnerStudioPricingStrategy(PricingStrategy):
    """Estrategia Produtora Parceira: 20% base (+5% em 5+ dias) e isencao de caucao."""

    profile_name = "Produtora Parceira"
    base_discount_rate = Decimal("0.20")
    deposit_rate = Decimal("0.00")
    long_rental_threshold_days = 5
    long_rental_extra_discount = Decimal("0.05")

    def _resolve_discount_rate(self, days: int) -> Decimal:
        if days >= self.long_rental_threshold_days:
            return self.base_discount_rate + self.long_rental_extra_discount
        return self.base_discount_rate


def calculate_late_fee(
    items: list[RentalItem], expected_end: date, actual_return: date
) -> tuple[int, Decimal]:
    """Calcula dias de atraso e multa automatica (1.5x da diaria por dia excedente)."""
    overdue_days = (actual_return - expected_end).days
    if overdue_days <= 0:
        return 0, Decimal("0.00")
    daily_sum = sum((item.daily_rate for item in items), start=Decimal("0.00"))
    fee = quantize_money(daily_sum * Decimal("1.5") * Decimal(overdue_days))
    return overdue_days, fee


def calculate_cancellation_fee(
    *,
    status: RentalStatus,
    start_date: date,
    cancellation_date: date,
    rental_total: Decimal,
) -> tuple[Decimal, str]:
    """Calcula taxa de cancelamento de acordo com o estado e antecedencia em dias."""
    if status == RentalStatus.DRAFT:
        return Decimal("0.00"), "Cancelamento gratuito em rascunho"

    days_before_start = (start_date - cancellation_date).days
    if days_before_start >= 2:
        return Decimal("0.00"), "Cancelamento gratuito (>= 48h de antecedencia)"
    if days_before_start == 1:
        fee = quantize_money(rental_total * Decimal("0.20"))
        return fee, "Taxa de cancelamento de 20% (entre 24h e 48h antes do inicio)"
    fee = quantize_money(rental_total * Decimal("0.50"))
    return fee, "Taxa de cancelamento de 50% (< 24h ou no dia de inicio)"
