# ADR 0004 — Implantação Containerizada e Execução Local Simplificada

- **Status:** Aceito
- **Data:** 2026-11-29

## Contexto

A API precisa ser executável tanto diretamente em ambiente de desenvolvimento Python 3.12+ (via Uvicorn e ambiente virtual local) quanto pronta para empacotamento em contêiner OCI stateless em ambientes de homologação/produção.

## Decisão

Manter a aplicação **stateless no plano HTTP** (com exceção opcional das métricas em memória em `/metrics`), externalizando parâmetros via variáveis de ambiente (`GEARFLOW_*` em `src/gearflow/config.py`) e inicializando o servidor ASGI com `uvicorn gearflow.main:app`.

## Alternativas Consideradas

1. **Arquivo de configuração rígido acoplado ao código:** impede reutilização da mesma imagem/artefato entre desenvolvimento, testes e produção.

## Consequências

- **Positivas:**
  - Mesma função fábrica `create_app(settings=...)` atende execução local, contêineres e testes automatizados isolados.
  - Endpoints `/health` e `/metrics` funcionam como *probes* nativas de *liveness/readiness* para orquestradores.
- **Negativas / Trade-offs:**
  - Métricas armazenadas em memória (`MetricsRegistry`) são reiniciadas a cada restart do processo e têm escopo por instância.
