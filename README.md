# GearFlow API

API REST desenvolvida em **Python 3.12+** e **FastAPI** para gestão operacional e financeira de locadoras de equipamentos audiovisuais profissionais (câmeras de cinema, lentes, iluminação, áudio, *rigging* e drones).

O projeto combina **Arquitetura em Camadas com Portas e Adaptadores**, **Padrões de Projeto GoF** (*Strategy*, *Decorator* e *Factory*), prevenção estrita de *overbooking*, máquina de estados completa de locação e mecanismos de resiliência (**Retry com backoff exponencial** e **Circuit Breaker**) e observabilidade.

---

## Principais Funcionalidades

- **Gestão de Clientes (`/api/v1/customers`):**
  - Cadastro, consulta, listagem paginada com filtros, atualização e desativação lógica (*soft delete*).
  - Perfis comerciais (`INDIVIDUAL`, `CORPORATE`, `PARTNER_STUDIO`) com limites de crédito padrão, alíquotas de caução e descontos progressivos distintos.
- **Catálogo Serializado de Equipamentos (`/api/v1/equipments`):**
  - Controle por número de série único e categorias (`CAMERA`, `LENS`, `LIGHTING`, `AUDIO`, `RIGGING`, `DRONE`).
  - Ciclo operacional (`AVAILABLE`, `RESERVED`, `IN_MAINTENANCE`, `RETIRED`).
- **Reservas e Locações (`/api/v1/rentals`):**
  - Ciclo de vida controlado: `DRAFT -> CONFIRMED -> ACTIVE -> RETURNED`, além de cancelamento (`DRAFT | CONFIRMED -> CANCELLED`).
  - **Prevenção de *overbooking*:** bloqueio de interseção de datas entre locações `CONFIRMED` e `ACTIVE` para o mesmo equipamento (duração de 1 a 90 dias).
  - **Serviços adicionais combináveis:** `DAMAGE_INSURANCE`, `EXPRESS_DELIVERY` e `OPERATOR_TECHNICIAN`.
  - **Multas e estornos:** multa automática por atraso na devolução (`1,5x` da diária por dia excedente) e política de taxa de cancelamento por antecedência (gratuito em `DRAFT` ou `>= 48h`, `20%` entre `24h` e `48h`, `50%` com `< 24h`).
- **Faturamento e Pagamentos (`/api/v1/invoices`):**
  - Emissão automática de fatura detalhada na confirmação da locação e atualização em devoluções com atraso ou cancelamentos.
  - Meios de pagamento suportados: `CREDIT_CARD`, `PIX` e `CORPORATE_INVOICE`.
  - Estados financeiros: `PENDING`, `PAID`, `PARTIALLY_REFUNDED`, `REFUNDED` e `CANCELLED`.
- **Resiliência e Observabilidade (`/health`, `/metrics`):**
  - `ResilientPaymentGateway` protegido por **Retry exponencial** e **Circuit Breaker** (`CLOSED`, `OPEN`, `HALF_OPEN`).
  - Middleware com correlação via `X-Request-ID`, logs estruturados em JSON e tratamento global uniforme de exceções.

---

## Arquitetura e Padrões de Projeto

A aplicação adota um **Monólito em Camadas com Isolamento de Domínio (Ports & Adapters)**, garantindo que o núcleo de negócio em `src/gearflow/domain/` não dependa de FastAPI, Pydantic ou SQLAlchemy:

```text
API (FastAPI / Pydantic) ──▶ Application (Casos de Uso) ──▶ Domain (Entidades, GoF, Portas)
                                                                      ▲
Infrastructure (SQLAlchemy, ResilientPaymentGateway, Observability) ──┘
```

### Padrões GoF Aplicados

| Padrão | Implementação | Responsabilidade |
|---|---|---|
| **Strategy** | `src/gearflow/domain/pricing/strategies.py` | Regras de desconto e caução por perfil (`IndividualPricingStrategy`, `CorporatePricingStrategy`, `PartnerStudioPricingStrategy`). |
| **Decorator** | `src/gearflow/domain/pricing/decorators.py` | Composição dinâmica de adicionais (`DamageInsuranceDecorator`, `ExpressDeliveryDecorator`, `OperatorTechnicianDecorator`). |
| **Factory** | `src/gearflow/domain/factories.py` | Instanciação de políticas comerciais (`CustomerPolicyFactory`), estratégias (`PricingStrategyFactory`) e reservas (`RentalFactory`). |

---

## Estrutura do Projeto

```text
gearflow-api/
├── src/
│   └── gearflow/
│       ├── api/                  # Roteadores REST, schemas Pydantic, dependências e error handlers
│       ├── application/          # Serviços e casos de uso (Customer, Equipment, Availability, Rental, Invoice)
│       ├── domain/               # Entidades, enums, exceções, portas, factories e motor GoF de precificação
│       ├── infrastructure/       # SQLAlchemy 2.0 (SQLite), gateway resiliente e observabilidade
│       ├── config.py             # Configurações via variáveis de ambiente (GEARFLOW_*)
│       └── main.py               # Fábrica create_app() e ponto de entrada ASGI
├── tests/
│   ├── conftest.py               # Fixtures com banco SQLite temporário isolado
│   ├── test_gof_patterns.py      # Testes unitários do motor de precificação, multas e factories
│   ├── test_resilience.py        # Testes do Retry, Circuit Breaker e degradação controlada
│   └── test_rentals_api.py       # Testes de integração ponta a ponta dos fluxos da API
├── docs/                         # Documentação arquitetural e coleção Insomnia (docs/insomnia-collection.json)
├── adrs/                         # Architecture Decision Records (ADR 0001 a ADR 0006)
├── diagrams/                     # Diagramas C4, sequência e classes GoF em Mermaid (.mmd)
├── requirements.txt
└── README.md
```

---

## Pré-requisitos e Instalação

- **Python 3.12** ou superior
- `pip` e `venv`

1. Clone o repositório e acesse o diretório do projeto:

```bash
git clone <url-do-repositorio>
cd gearflow-api
```

2. Crie e ative um ambiente virtual:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

3. Instale as dependências:

```bash
pip install -r requirements.txt
```

---

## Executando a Aplicação

Inicie o servidor ASGI com o Uvicorn apontando para o diretório `src`:

```bash
uvicorn --app-dir src gearflow.main:app --reload
```

> Alternativamente, utilizando `PYTHONPATH`:
> ```bash
> PYTHONPATH=src uvicorn gearflow.main:app --reload
> ```

Após iniciar, a API estará disponível em `http://127.0.0.1:8000`:

- **Swagger UI (OpenAPI):** `http://127.0.0.1:8000/docs`
- **ReDoc:** `http://127.0.0.1:8000/redoc`
- **Health Check:** `http://127.0.0.1:8000/health`
- **Métricas em memória:** `http://127.0.0.1:8000/metrics`

---

## Variáveis de Ambiente

Todas as configurações em `src/gearflow/config.py` possuem valores padrão funcionais para execução local e podem ser sobrescritas via variáveis de ambiente:

| Variável | Padrão | Descrição |
|---|---|---|
| `GEARFLOW_APP_NAME` | `GearFlow API` | Nome exibido na especificação OpenAPI. |
| `GEARFLOW_APP_VERSION` | `1.0.0` | Versão da aplicação. |
| `GEARFLOW_DATABASE_URL` | `sqlite:///./gearflow.db` | String de conexão do banco relacional SQLAlchemy. |
| `GEARFLOW_PAYMENT_MAX_RETRIES` | `2` | Quantidade máxima de retentativas em falhas transitórias do gateway. |
| `GEARFLOW_PAYMENT_RETRY_DELAY` | `0.05` | Atraso base (em segundos) para o backoff exponencial. |
| `GEARFLOW_CB_FAILURE_THRESHOLD` | `3` | Número de falhas consecutivas para abrir o Circuit Breaker. |
| `GEARFLOW_CB_RECOVERY_TIMEOUT` | `30.0` | Tempo (em segundos) até o Circuit Breaker entrar em `HALF_OPEN`. |
| `GEARFLOW_LOG_LEVEL` | `INFO` | Nível de log da aplicação (`DEBUG`, `INFO`, `WARNING`, `ERROR`). |

---

## Principais Endpoints

| Recurso | Rota Base | Operações |
|---|---|---|
| **Clientes** | `/api/v1/customers` | `POST`, `GET`, `GET /{id}`, `PUT /{id}`, `DELETE /{id}` |
| **Equipamentos** | `/api/v1/equipments` | `POST`, `GET`, `GET /{id}`, `PUT /{id}`, `DELETE /{id}` |
| **Locações** | `/api/v1/rentals` | `POST`, `GET`, `GET /{id}`, `PUT /{id}`, `DELETE /{id}`, `POST /{id}/confirm`, `POST /{id}/pickup`, `POST /{id}/return`, `POST /{id}/cancel` |
| **Faturas** | `/api/v1/invoices` | `GET`, `GET /{id}`, `POST /{id}/pay` |
| **Observabilidade** | `/` | `GET /health`, `GET /metrics` |

Para testes manuais no Insomnia, importe a coleção pronta em `docs/insomnia-collection.json`.

---

## Testes e Qualidade de Código

Execute a suíte de testes automatizados com `pytest`:

```bash
PYTHONPATH=src pytest
```

Execute as verificações de lint e formatação com `ruff`:

```bash
ruff check .
ruff format --check .
```

---

## Documentação Complementar

- **Documentação Técnica:** [`docs/`](docs/)
- **Decisões Arquiteturais (ADRs):** [`adrs/`](adrs/)
- **Diagramas (C4, Sequência e GoF):** [`diagrams/`](diagrams/)
