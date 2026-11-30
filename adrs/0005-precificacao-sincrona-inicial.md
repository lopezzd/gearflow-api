# ADR 0005 — Precificação Síncrona Inicial e Resiliência no Gateway

- **Status:** Aceito
- **Data:** 2026-11-29

## Contexto

Na criação e atualização de reservas (`POST/PUT /api/v1/rentals`), o cliente espera visualizar imediatamente o demonstrativo financeiro detalhado. Na confirmação (`POST /api/v1/rentals/{id}/confirm`), é necessário validar crédito/pagamento em um provedor externo sujeito a instabilidades transitórias.

## Decisão

Executar o cálculo de precificação de forma **síncrona** em memória no domínio, e integrar o gateway de pagamento de forma síncrona protegida por **Retry com Backoff Exponencial** e **Circuit Breaker** (`ResilientPaymentGateway`), retornando HTTP `502` em falha de provedor ou `503` quando o disjuntor estiver `OPEN`.

## Alternativas Consideradas

1. **Processamento totalmente assíncrono via fila de mensageria:** aumenta a complexidade de UX e exige *polling* ou *webhooks* para um fluxo CRUD síncrono.

## Consequências

- **Positivas:**
  - Resposta imediata do demonstrativo financeiro e da confirmação de agenda.
  - Proteção contra falhas em cascata (*fail-fast* em estado `OPEN`) e recuperação automática via estado `HALF_OPEN`.
- **Negativas / Trade-offs:**
  - A latência do endpoint `/confirm` é sensível ao tempo de resposta do provedor externo durante retentativas.
