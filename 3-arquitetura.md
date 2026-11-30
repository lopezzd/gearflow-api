# 3. Arquitetura do Sistema e Decisões (C4 & ADRs)

## 3.1 Estilo Arquitetural e Organização em Camadas

A GearFlow adota o estilo **Monólito em Camadas com Isolamento de Domínio (Layered Architecture + Ports & Adapters)**, detalhado na [ADR 0001](../adrs/0001-estilo-arquitetural-monolito-camadas.md) e na [ADR 0003](../adrs/0003-organizacao-interna-camadas-e-portas.md).

A regra de dependência aponta sempre para dentro, em direção ao domínio:

```text
API (FastAPI / Pydantic) ──▶ Application (Casos de Uso) ──▶ Domain (Entidades, GoF, Portas)
                                                                      ▲
Infrastructure (SQLAlchemy, ResilientPaymentGateway, Observability) ──┘
```

### Responsabilidade de Cada Camada

1. **`src/gearflow/domain/` (Núcleo Puro):**
   - Não importa `fastapi`, `pydantic` nem `sqlalchemy`.
   - Contém entidades e invariantes (`Customer`, `Equipment`, `Rental`, `Invoice`), enumerações (`enums.py`), exceções semânticas (`exceptions.py`), o motor de precificação (`pricing/strategies.py`, `pricing/decorators.py`), fábricas (`factories.py`) e interfaces abstratas (`ports.py`).
2. **`src/gearflow/application/` (Orquestração de Casos de Uso):**
   - `CustomerService`, `EquipmentService`, `AvailabilityService`, `RentalService` e `InvoiceService`.
   - Coordena validações entre agregados (ex.: verificar limite de crédito do cliente e ausência de conflito de agenda antes de confirmar locação) utilizando exclusivamente as portas de `domain/ports.py`.
3. **`src/gearflow/infrastructure/` (Adaptadores Concretos):**
   - `SQLAlchemyCustomerRepository`, `SQLAlchemyEquipmentRepository`, `SQLAlchemyRentalRepository`, `SQLAlchemyInvoiceRepository`.
   - `ResilientPaymentGateway` e `CircuitBreaker` (`payment_gateway.py`).
   - `ObservabilityMiddleware`, `MetricsRegistry` e logging JSON (`observability.py`).
4. **`src/gearflow/api/` (Fronteira HTTP e Composition Root):**
   - Roteadores REST (`/api/v1/customers`, `/api/v1/equipments`, `/api/v1/rentals`, `/api/v1/invoices`, `/health`, `/metrics`).
   - Contratos Pydantic v2 (`schemas.py`), mapeamento global de erros (`error_handlers.py`) e injeção de dependências (`dependencies.py`).

## 3.2 Visões C4 e Fluxos Críticos

Os diagramas completos encontram-se no diretório `diagrams/`:

- **Nível 1 — Contexto:** `diagrams/c4-contexto.mmd` (atores, GearFlow API e Gateway externo).
- **Nível 2 — Contêineres:** `diagrams/c4-conteineres.mmd` (processo ASGI FastAPI/Uvicorn, SQLite `gearflow.db`, observabilidade e gateway).
- **Nível 3 — Componentes:** `diagrams/c4-componentes.mmd` (módulos internos e inversão de dependência nas portas).
- **Sequência Crítica:** `diagrams/sequencia-confirmacao-locacao.mmd` (fluxo `POST /api/v1/rentals/{id}/confirm` com anti-*overbooking*, Circuit Breaker e emissão de fatura).

## 3.3 Catálogo de ADRs

- [ADR 0001 — Estilo Arquitetural: Monólito em Camadas](../adrs/0001-estilo-arquitetural-monolito-camadas.md)
- [ADR 0002 — Persistência Relacional com SQLite e SQLAlchemy 2.0](../adrs/0002-persistencia-relacional-sqlite-sqlalchemy.md)
- [ADR 0003 — Organização Interna: Camadas com Portas e Adaptadores](../adrs/0003-organizacao-interna-camadas-e-portas.md)
- [ADR 0004 — Implantação Containerizada e Execução Local](../adrs/0004-implantacao-containerizada-e-execucao-local.md)
- [ADR 0005 — Precificação Síncrona Inicial e Resiliência no Gateway](../adrs/0005-precificacao-sincrona-inicial.md)
- [ADR 0006 — Motor de Precificação Combinando GoF Strategy e Decorator](../adrs/0006-motor-precificacao-strategy-decorator.md)
