# 5. Clean Code e Qualidade de Código

A base de código foi estruturada com foco em legibilidade, funções curtas com baixa complexidade ciclomática (`C901 <= 10` verificada pelo `ruff`), prevenção de duplicação e tratamento explícito de invariantes.

## 5.1 Nomes Significativos e Linguagem Ubíqua

Todos os módulos, enums e métodos refletem diretamente os conceitos do negócio audiovisual: `CustomerProfile.PARTNER_STUDIO`, `EquipmentStatus.IN_MAINTENANCE`, `Rental.complete_return`, `AvailabilityService.ensure_equipments_available` e `calculate_cancellation_fee`.

## 5.2 Funções Pequenas, Coesas e Sem Duplicação

Nos decorators de precificação (`src/gearflow/domain/pricing/decorators.py`), a lógica comum de reconstrução imutável do `PricingBreakdown` foi extraída para o método auxiliar protegido `_append_addon`, eliminando repetição entre `DamageInsuranceDecorator`, `ExpressDeliveryDecorator` e `OperatorTechnicianDecorator`:

```python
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
```
[INSERIR_PERMALINK_GITHUB_AQUI]

## 5.3 Tratamento Centralizado de Erros (Sem Códigos Mágicos Espalhados)

Em vez de lançar `HTTPException` dentro dos serviços de domínio/aplicação, o domínio lança exceções expressivas (`EntityNotFoundError`, `ConflictError`, `BusinessRuleError`, `InvalidStateTransitionError`, `CircuitBreakerOpenError`), convertidas uniformemente em respostas JSON estruturadas por `register_exception_handlers` (`src/gearflow/api/error_handlers.py`).

## 5.4 Verificação Automatizada por Ferramental (`ruff`)

O `pyproject.toml` impõe as categorias `E`, `F`, `I`, `N`, `UP`, `B`, `SIM` e `C90` (`max-complexity = 10`). O uso de `Annotated[..., Depends(...)]`, `Annotated[..., Query(...)]` e retornos antecipados (*early returns*) mantém 100% do código em conformidade com zero avisos ou supressões desnecessárias.
