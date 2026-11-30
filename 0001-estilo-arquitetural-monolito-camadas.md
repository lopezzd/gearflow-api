# ADR 0001 — Estilo Arquitetural: Monólito em Camadas

- **Status:** Aceito
- **Data:** 2026-11-29
- **Contexto Arquitetural:** *Fundamentos da Arquitetura de Software* (Richards & Ford), Capítulos 9 e 10.

## Contexto

A GearFlow API gerencia clientes, catálogo de equipamentos audiovisuais serializados, agenda de reservas com prevenção estrita de *overbooking*, máquina de estados de locação e faturamento dinâmico. Esse domínio apresenta forte acoplamento transacional entre verificação de disponibilidade, reserva de agenda, cálculo de crédito e geração de faturas.

## Decisão

Adotar o estilo **Monólito em Camadas (Layered Architecture)** como topologia de implantação única, evitando decomposição prematura em microsserviços.

## Alternativas Consideradas

1. **Microsserviços (Clientes, Catálogo, Reservas, Faturamento separados):** descartado nesta fase por introduzir transações distribuídas (Saga/2PC), latência de rede entre agregados fortemente consistentes e sobrecarga operacional desproporcional ao tamanho da equipe.
2. **Monólito Modular simples sem separação de camadas:** rejeitado por dificultar o isolamento das regras de domínio em relação ao framework HTTP e ao ORM.

## Consequências

- **Positivas:**
  - Consistência ACID local ao confirmar uma locação e emitir a fatura correspondente.
  - Simplicidade operacional, *deploy* único e depuração direta com baixa latência intra-processo.
  - Excelente *fitness* para testabilidade e custo reduzido de manutenção inicial.
- **Negativas / Trade-offs:**
  - Escalabilidade acoplada em uma única unidade de implantação.
  - Exige disciplina rígida de fronteiras internas (mitigada pela ADR 0003) para evitar a degradação em *Big Ball of Mud*.
