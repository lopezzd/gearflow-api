# 4. Aplicação Prática dos Princípios SOLID

Cada princípio SOLID foi aplicado de maneira concreta no código da GearFlow API para reduzir acoplamento e facilitar evolução segura.

## 4.1 Single Responsibility Principle (SRP)

A validação de disponibilidade e conflito de agenda (*anti-overbooking*) foi isolada em `AvailabilityService` (`src/gearflow/application/availability_service.py`), evitando sobrecarregar `RentalService` ou `EquipmentService` com regras de interseção de datas:

```python
class AvailabilityService:
    """Valida estado operacional e agenda dos equipamentos sem sobreposicao de datas."""

    _UNAVAILABLE_STATUSES = {EquipmentStatus.IN_MAINTENANCE, EquipmentStatus.RETIRED}

    def __init__(
        self,
        equipment_repo: EquipmentRepository,
        rental_repo: RentalRepository,
    ) -> None:
        self._equipment_repo = equipment_repo
        self._rental_repo = rental_repo
```
[INSERIR_PERMALINK_GITHUB_AQUI]

## 4.2 Open-Closed Principle (OCP)

O motor de precificação (`src/gearflow/domain/pricing/strategies.py` e `decorators.py`) permite adicionar novos perfis de clientes ou novos serviços opcionais sem modificar o fluxo de cálculo existente em `RentalFactory` ou `RentalService` — basta registrar uma nova subclasse de `PricingStrategy` ou `PricingDecorator`:

```python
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
```
[INSERIR_PERMALINK_GITHUB_AQUI]

## 4.3 Liskov Substitution Principle (LSP)

Todas as implementações de `PricingStrategy` (`IndividualPricingStrategy`, `CorporatePricingStrategy`, `PartnerStudioPricingStrategy`) e de `PriceCalculator` (`StrategyPriceCalculator` e os três `PricingDecorator`) respeitam o mesmo pré e pós-contrato (`PricingContext -> PricingBreakdown`), podendo ser substituídas transparentemente sem quebrar o consumidor `RentalFactory.create_draft`.

## 4.4 Interface Segregation Principle (ISP)

Em vez de um repositório genérico único (`GenericRepository`), `src/gearflow/domain/ports.py` segrega interfaces específicas por agregado (`CustomerRepository`, `EquipmentRepository`, `RentalRepository`, `InvoiceRepository`) e `PaymentGatewayPort`. Assim, `CustomerService` depende apenas de `CustomerRepository`, sem conhecer métodos de busca de sobreposição de agenda ou cobrança financeira.

## 4.5 Dependency Inversion Principle (DIP)

Os serviços da camada `application` dependem exclusivamente das abstrações definidas em `src/gearflow/domain/ports.py`, nunca de SQLAlchemy ou de detalhes HTTP. A ligação concreta ocorre apenas na raiz de composição (`src/gearflow/api/dependencies.py`):

```python
def get_rental_service(
    session: SessionDep,
    payment_gateway: PaymentGatewayDep,
) -> RentalService:
    """Instancia RentalService conectando repositorios, disponibilidade e gateway."""
    equipment_repo = SQLAlchemyEquipmentRepository(session)
    rental_repo = SQLAlchemyRentalRepository(session)
    return RentalService(
        rental_repo=rental_repo,
        customer_repo=SQLAlchemyCustomerRepository(session),
        equipment_repo=equipment_repo,
        invoice_repo=SQLAlchemyInvoiceRepository(session),
        availability_service=AvailabilityService(equipment_repo, rental_repo),
        payment_gateway=payment_gateway,
    )
```
[INSERIR_PERMALINK_GITHUB_AQUI]
