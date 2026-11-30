# ADR 0006 — Motor de Precificação Combinando GoF Strategy e Decorator

- **Status:** Aceito
- **Data:** 2026-11-29

## Contexto

O cálculo financeiro da GearFlow possui duas dimensões ortogonais que variam com frequência:
1. **Perfil comercial do cliente e duração** (`INDIVIDUAL`, `CORPORATE`, `PARTNER_STUDIO`), determinando descontos progressivos e taxa de caução.
2. **Combinações arbitrárias de serviços adicionais** (`DAMAGE_INSURANCE`, `EXPRESS_DELIVERY`, `OPERATOR_TECHNICIAN`), em que o seguro inclusive reduz a caução calculada pela política base em 50%.

## Decisão

Implementar o cálculo base via **Strategy** (`PricingStrategy` e subclasses selecionadas por `PricingStrategyFactory`) e compor adicionais opcionais em cadeia via **Decorator** (`PriceCalculator` / `PricingDecorator` encapsulados em `build_price_calculator`).

## Alternativas Consideradas

1. **Herança combinatória (`CorporateWithInsuranceAndDeliveryCalculator`):** gera explosão exponencial de subclasses (3 perfis × 2³ adicionais = 24 classes).
2. **Cadeia monolítica de `if/elif` em um único método:** viola OCP (*Open-Closed Principle*) e dificulta testes isolados de cada regra.

## Consequências

- **Positivas:**
  - Cada política de perfil e cada serviço adicional reside em uma classe coesa e extensível sem alterar código existente (OCP).
  - O demonstrativo `PricingBreakdown.lines` é montado passo a passo de forma transparente e auditável.
- **Negativas / Trade-offs:**
  - Maior quantidade de pequenas classes e necessidade de manter ordem/unicidade controlada na função `build_price_calculator`.
