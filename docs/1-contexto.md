# 1. Contexto do Problema e Requisitos Arquiteturais

## 1.1 Visão Geral do Domínio

A **GearFlow API** resolve o problema de gestão operacional e financeira de locadoras de equipamentos audiovisuais profissionais (câmeras de cinema, lentes, iluminação, áudio, *rigging* e drones). Diferentemente de um CRUD genérico, o domínio impõe invariantes críticos de negócio:

- **Perfis Comerciais Diferenciados (`CustomerProfile`):** clientes `INDIVIDUAL` (Pessoa Física), `CORPORATE` (Empresa) e `PARTNER_STUDIO` (Produtora Parceira) possuem limites de crédito padrão, alíquotas de caução e regras progressivas de desconto distintas.
- **Inventário Serializado e Máquina de Estados (`Equipment`):** cada unidade física é rastreada por número de série único e transita entre `AVAILABLE`, `RESERVED`, `IN_MAINTENANCE` e `RETIRED`.
- **Prevenção Estrita de Overbooking:** duas reservas confirmadas ou ativas (`CONFIRMED` ou `ACTIVE`) jamais podem compartilhar o mesmo equipamento em janelas de datas sobrepostas (`start_date <= end_date_req` e `end_date >= start_date_req`).
- **Ciclo de Vida da Locação (`RentalStatus`):** `DRAFT -> CONFIRMED -> ACTIVE -> RETURNED`, além de cancelamento controlado (`DRAFT | CONFIRMED -> CANCELLED`) com política de multa por antecedência e cálculo automático de multa por atraso na devolução.
- **Faturamento Dinâmico e Serviços Adicionais:** composição livre de opcionais (`DAMAGE_INSURANCE`, `EXPRESS_DELIVERY`, `OPERATOR_TECHNICIAN`) e emissão automática de fatura detalhada na confirmação.

## 1.2 Atores e Contexto Externo

Conforme representado em `diagrams/c4-contexto.mmd`:

1. **Produtora / Cliente Final:** consulta equipamentos disponíveis, solicita reservas, acompanha demonstrativos financeiros e liquida faturas.
2. **Operador de Estoque / Atendimento:** gerencia cadastro de equipamentos, coloca unidades em manutenção, registra retiradas (`pickup`) e devoluções (`return`).
3. **Gateway de Pagamentos Externo:** serviço externo responsável por pré-autorização, captura/cobrança e estorno de transações financeiras.

## 1.3 Requisitos Funcionais Principais

| Módulo | Base Route | Capacidades Principais |
|---|---|---|
| Clientes | `/api/v1/customers` | CRUD completo, validação de unicidade (e-mail/documento), perfil comercial e soft delete (`active=false`) |
| Equipamentos | `/api/v1/equipments` | CRUD completo, filtros por categoria/status, atualização de tarifa, manutenção e baixa (`RETIRED`) |
| Reservas e Locações | `/api/v1/rentals` | CRUD em rascunho (`DRAFT`), anti-*overbooking*, crédito, `confirm`, `pickup`, `return` e `cancel` |
| Faturas | `/api/v1/invoices` | Listagem, consulta detalhada por ID e pagamento (`POST /{id}/pay`) |
| Observabilidade | `/health`, `/metrics` | Saúde do SQLite e estado do Circuit Breaker; métricas HTTP em memória |
