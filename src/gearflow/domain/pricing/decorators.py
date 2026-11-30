"""Padrao GoF Decorator para composicao dinamica de adicionais de locacao."""

from __future__ import annotations

from abc import ABC, abstractmethod
from decimal import Decimal

from gearflow.domain.entities import PriceLineItem, PricingBreakdown, quantize_money
from gearflow.domain.enums import AddonType
from gearflow.domain.pricing.strategies import PricingContext, PricingStrategy


class PriceCalculator(ABC):
    """Componente abstrato que calcula o demonstrativo financeiro de locacao."""

    @abstractmethod
    def calculate(self, ctx: PricingContext) -> PricingBreakdown:
        """Executa o calculo e retorna o demonstrativo financeiro."""


class StrategyPriceCalculator(PriceCalculator):
    """Adaptador base que delega o calculo inicial a uma PricingStrategy."""

    def __init__(self, strategy: PricingStrategy) -> None:
        self._strategy = strategy

    def calculate(self, ctx: PricingContext) -> PricingBreakdown:
        """Calcula a base do demonstrativo via estrategia de perfil."""
        return self._strategy.calculate(ctx)


class PricingDecorator(PriceCalculator, ABC):
    """Decorator abstrato que envolve outro PriceCalculator para acrescentar servicos."""

    def __init__(self, wrapped: PriceCalculator) -> None:
        self._wrapped = wrapped

    def _append_addon(
        self,
        breakdown: PricingBreakdown,
        *,
        code: str,
        description: str,
        addon_fee: Decimal,
        deposit_multiplier: Decimal = Decimal("1.00"),
    ) -> PricingBreakdown:
        """Retorna novo demonstrativo acrescido da taxa do adicional e ajuste de caucao."""
        fee = quantize_money(addon_fee)
        new_addons = quantize_money(breakdown.addons_amount + fee)
        new_deposit = quantize_money(breakdown.deposit_amount * deposit_multiplier)
        new_total = quantize_money(breakdown.total_amount + fee)
        new_lines = list(breakdown.lines)
        new_lines.append(PriceLineItem(code=code, description=description, amount=fee))
        return PricingBreakdown(
            days=breakdown.days,
            base_subtotal=breakdown.base_subtotal,
            discount_amount=breakdown.discount_amount,
            addons_amount=new_addons,
            deposit_amount=new_deposit,
            late_fee_amount=breakdown.late_fee_amount,
            cancellation_fee_amount=breakdown.cancellation_fee_amount,
            total_amount=new_total,
            lines=new_lines,
        )


class DamageInsuranceDecorator(PricingDecorator):
    """Seguro contra danos: +12% do subtotal base (minimo R$ 50) e reduz caucao em 50%."""

    RATE = Decimal("0.12")
    MIN_FEE = Decimal("50.00")

    def calculate(self, ctx: PricingContext) -> PricingBreakdown:
        """Calcula demonstrativo adicionando cobertura de seguro contra danos."""
        breakdown = self._wrapped.calculate(ctx)
        fee = max(self.MIN_FEE, quantize_money(breakdown.base_subtotal * self.RATE))
        return self._append_addon(
            breakdown,
            code=AddonType.DAMAGE_INSURANCE.value,
            description="Seguro contra danos (12% da base, reduz caucao em 50%)",
            addon_fee=fee,
            deposit_multiplier=Decimal("0.50"),
        )


class ExpressDeliveryDecorator(PricingDecorator):
    """Entrega expressa: taxa fixa de R$ 120,00 mais R$ 30,00 por item extra acima de 3."""

    BASE_FEE = Decimal("120.00")
    EXTRA_ITEM_FEE = Decimal("30.00")

    def calculate(self, ctx: PricingContext) -> PricingBreakdown:
        """Calcula demonstrativo adicionando logistica de entrega expressa."""
        breakdown = self._wrapped.calculate(ctx)
        extra_items = max(0, len(ctx.items) - 3)
        fee = self.BASE_FEE + (self.EXTRA_ITEM_FEE * Decimal(extra_items))
        return self._append_addon(
            breakdown,
            code=AddonType.EXPRESS_DELIVERY.value,
            description="Entrega e retirada expressa no set",
            addon_fee=fee,
        )


class OperatorTechnicianDecorator(PricingDecorator):
    """Tecnico operador dedicado: R$ 350,00 por diaria da locacao."""

    DAILY_TECHNICIAN_RATE = Decimal("350.00")

    def calculate(self, ctx: PricingContext) -> PricingBreakdown:
        """Calcula demonstrativo adicionando diaria de tecnico operador."""
        breakdown = self._wrapped.calculate(ctx)
        fee = self.DAILY_TECHNICIAN_RATE * Decimal(ctx.days)
        return self._append_addon(
            breakdown,
            code=AddonType.OPERATOR_TECHNICIAN.value,
            description=f"Tecnico operador audiovisual ({ctx.days} dia(s))",
            addon_fee=fee,
        )


_DECORATOR_REGISTRY: dict[AddonType, type[PricingDecorator]] = {
    AddonType.DAMAGE_INSURANCE: DamageInsuranceDecorator,
    AddonType.EXPRESS_DELIVERY: ExpressDeliveryDecorator,
    AddonType.OPERATOR_TECHNICIAN: OperatorTechnicianDecorator,
}


def build_price_calculator(
    strategy: PricingStrategy,
    addons: list[AddonType],
) -> PriceCalculator:
    """Encadeia dinamicamente a estrategia base com os decorators dos adicionais."""
    calculator: PriceCalculator = StrategyPriceCalculator(strategy)
    for addon in dict.fromkeys(addons):
        decorator_cls = _DECORATOR_REGISTRY[addon]
        calculator = decorator_cls(calculator)
    return calculator
