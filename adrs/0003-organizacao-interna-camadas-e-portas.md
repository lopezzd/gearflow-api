# ADR 0003 — Organização Interna: Camadas com Portas e Adaptadores (DIP)

- **Status:** Aceito
- **Data:** 2026-11-29

## Contexto

Em arquiteturas em camadas tradicionais (*closed layered*), a camada de negócio costuma depender diretamente dos modelos ORM e bibliotecas de rede na infraestrutura, violando o Princípio da Inversão de Dependência (DIP) e dificultando testes unitários puros.

## Decisão

Combinar a **Arquitetura em Camadas** (`api` -> `application` -> `domain` <- `infrastructure`) com o padrão **Ports & Adapters**:
- `domain/` contém entidades puras, políticas, estratégias, decorators, fábricas e **portas abstratas** (`ports.py`), sem importar FastAPI, Pydantic ou SQLAlchemy.
- `application/` orquestra casos de uso recebendo apenas abstrações (`CustomerRepository`, `EquipmentRepository`, `RentalRepository`, `InvoiceRepository`, `PaymentGatewayPort`).
- `infrastructure/` implementa as portas (`SQLAlchemy*Repository`, `ResilientPaymentGateway`) e é conectada na raiz de composição (`api/dependencies.py` e `main.py`).

## Alternativas Consideradas

1. **Modelos SQLAlchemy como entidades de domínio:** reduz código de mapeamento, mas acopla invariantes de negócio ao ciclo de sessão do ORM.

## Consequências

- **Positivas:**
  - Domínio 100% testável sem banco de dados ou servidor HTTP (`tests/test_gof_patterns.py`).
  - Troca transparente de adaptadores (ex.: `SimulatedPaymentTransport` vs. provedor real, ou SQLite vs. PostgreSQL).
- **Negativas / Trade-offs:**
  - Exige código explícito de conversão entre entidades de domínio e modelos ORM/DTOs Pydantic.
