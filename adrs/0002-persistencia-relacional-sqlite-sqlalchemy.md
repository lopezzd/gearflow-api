# ADR 0002 — Persistência Relacional com SQLite e SQLAlchemy 2.0

- **Status:** Aceito
- **Data:** 2026-11-29

## Contexto

O sistema precisa persistir relacionamentos entre clientes, equipamentos, itens de reserva e faturas com consultas de interseção de datas (`start_date <= end_date_req` e `end_date >= start_date_req`) e garantias transacionais, mantendo execução local imediata sem dependência de infraestrutura externa (servidores de banco ou Docker obrigatório).

## Decisão

Utilizar **SQLAlchemy 2.0** como camada de mapeamento objeto-relacional sobre **SQLite** (`gearflow.db`), com criação automática do schema na inicialização da aplicação (`init_db`).

## Alternativas Consideradas

1. **PostgreSQL dedicado:** ideal para alta concorrência em produção, porém exige servidor externo ativo para rodar a aplicação e os testes locais.
2. **Persistência puramente em memória:** inviabiliza retenção entre reinicializações e não valida consultas relacionais reais de anti-*overbooking*.

## Consequências

- **Positivas:**
  - Execução imediata (*zero-config*) em qualquer máquina com Python 3.12+.
  - Consultas SQL tipadas (SQLAlchemy 2.0 `select(...)`) portáveis para PostgreSQL apenas alterando `GEARFLOW_DATABASE_URL`.
  - Suporte nativo a bancos isolados por teste (`tmp_path / "test_gearflow.db"`).
- **Negativas / Trade-offs:**
  - Escritas concorrentes no SQLite sofrem bloqueio em nível de arquivo; caso haja múltiplas réplicas em produção futura, será necessário migrar a URL de conexão para PostgreSQL.
