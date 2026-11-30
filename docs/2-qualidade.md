# 2. Características Arquiteturais (Atributos de Qualidade) e Trade-offs

Seguindo a metodologia de Mark Richards & Neal Ford (*Fundamentos da Arquitetura de Software*), a arquitetura da GearFlow foi direcionada por um conjunto enxuto e explícito de características arquiteturais (*-ilities*), evitando otimizações prematuras e documentando os respectivos *trade-offs*.

## 2.1 Top 5 Características Arquiteturais

| Característica | Motivação no Domínio GearFlow | Mecanismo Implementado |
|---|---|---|
| **Integridade Transacional / Consistência** | Prevenir *overbooking* de equipamentos e manter sincronia entre `Rental`, `Equipment` e `Invoice`. | Persistência relacional ACID em SQLite/SQLAlchemy 2.0 dentro de um único processo monolítico (ADR 0001 e ADR 0002). |
| **Manutenibilidade e Extensibilidade** | Novas políticas comerciais de clientes ou novos serviços adicionais surgem com frequência. | Separação em camadas com Inversão de Dependência (ADR 0003) e motor GoF Strategy + Decorator (ADR 0006). |
| **Resiliência e Tolerância a Falhas** | O gateway de pagamento externo é sujeito a instabilidades transitórias ou indisponibilidade prolongada. | `ResilientPaymentGateway` com Retry exponencial e Circuit Breaker (`CLOSED`, `OPEN`, `HALF_OPEN`) (ADR 0005). |
| **Testabilidade** | Regras financeiras, de agenda e de resiliência precisam de verificação automática rápida e determinística. | Domínio puro sem I/O (`test_gof_patterns.py`), transporte/relógio injetáveis (`test_resilience.py`) e API isolada (`test_rentals_api.py`). |
| **Observabilidade** | Operadores precisam rastrear falhas por requisição e monitorar degradação do provedor de pagamentos. | `ObservabilityMiddleware` (`X-Request-ID`, logs JSON), `/health` e `/metrics`. |

## 2.2 Análise de Trade-offs Conscientes

1. **Consistência ACID vs. Escalabilidade Distribuída (ADR 0001):** optou-se por um Monólito em Camadas (um único *Architectural Quantum*). Ganha-se atomicidade na confirmação de locação e zero latência de rede entre módulos, aceitando que o escalonamento futuro exigirá réplicas stateless conectadas a um banco cliente-servidor (PostgreSQL).
2. **Simplicidade Operacional vs. Concorrência de Escrita (ADR 0002):** o uso de SQLite elimina dependências externas para execução imediata, ao custo de *locking* de escrita em nível de arquivo sob altíssima concorrência simultânea.
3. **Desacoplamento via Ports & Adapters vs. Volume de Código (ADR 0003):** manter entidades puras separadas de modelos ORM (`models.py`) e DTOs Pydantic (`schemas.py`) introduz mapeamento explícito nos repositórios e roteadores, mas blinda o núcleo de negócio contra mudanças de framework ou banco.

## 2.3 Funções de Aptidão (*Fitness Functions*) Aplicadas

- **Lint e Complexidade Ciclomática:** `ruff check .` com regras `E, F, I, N, UP, B, SIM, C90` (`max-complexity = 10`) impede degradação estrutural de funções e acoplamento excessivo.
- **Padronização de Formatação:** `ruff format --check .` garante consistência sintática automatizada.
- **Regressão Funcional e de Resiliência:** execução contínua de `pytest` cobrindo regras de domínio, máquina de estados, anti-*overbooking* e abertura/fechamento do Circuit Breaker.
