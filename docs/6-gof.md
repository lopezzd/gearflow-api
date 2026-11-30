# 6. Padrões de Projeto (GoF) Aplicados

O diagrama completo das classes e relacionamentos GoF encontra-se em `diagrams/gof-classes.mmd`.

## 6.1 Padrão Comportamental — Strategy (`src/gearflow/domain/pricing/strategies.py`)

**Problema:** cada perfil comercial (`INDIVIDUAL`, `CORPORATE`, `PARTNER_STUDIO`) aplica regras próprias de desconto base, desconto por duração prolongada e taxa de caução.

**Solução:** a classe abstrata `PricingStrategy` encapsula o algoritmo geral de cálculo do subtotal e caução, delegando a variação da alíquota de desconto ao método `_resolve_discount_rate` nas implementações `IndividualPricingStrategy`, `CorporatePricingStrategy` e `PartnerStudioPricingStrategy`.

```python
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
```
[INSERIR_PERMALINK_GITHUB_AQUI]

## 6.2 Padrão Estrutural — Decorator (`src/gearflow/domain/pricing/decorators.py`)

**Problema:** os adicionais opcionais (`DAMAGE_INSURANCE`, `EXPRESS_DELIVERY`, `OPERATOR_TECHNICIAN`) podem ser combinados em qualquer subconjunto e precisam alterar dinamicamente linhas do demonstrativo, total e até a caução (o seguro contra danos reduz a caução em 50%).

**Solução:** `StrategyPriceCalculator` adapta uma `PricingStrategy` à interface `PriceCalculator`, permitindo que `DamageInsuranceDecorator`, `ExpressDeliveryDecorator` e `OperatorTechnicianDecorator` envolvam dinamicamente o cálculo base por composição.

```python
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
```
[INSERIR_PERMALINK_GITHUB_AQUI]

## 6.3 Padrões Criacionais — Factory (`src/gearflow/domain/factories.py`)

**Problema:** evitar que roteadores ou serviços conheçam regras de instanciação de políticas de crédito, mapeamento de estratégias ou montagem inicial válida de uma reserva (`Rental`).

**Solução:**
- `CustomerPolicyFactory`: fornece `CustomerPolicy` padrão para cada `CustomerProfile`.
- `PricingStrategyFactory`: seleciona e instancia a `PricingStrategy` correspondente ao perfil.
- `RentalFactory`: valida janela de datas (1 a 90 dias), não-duplicidade de equipamentos e cria o agregado `Rental` em estado `DRAFT` já com `PricingBreakdown` calculado.
