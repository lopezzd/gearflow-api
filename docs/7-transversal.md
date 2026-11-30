# 7. Padrões Transversais: Resiliência, Observabilidade e Tratamento Global de Erros

## 7.1 Resiliência na Integração Externa: Retry + Circuit Breaker

Implementado em `src/gearflow/infrastructure/payment_gateway.py` (`ResilientPaymentGateway` e `CircuitBreaker`):

- **Retry com Backoff Exponencial:** falhas transitórias (`GatewayTransientError`) disparam até `max_retries` tentativas adicionais com atraso `base_delay * (2 ** attempt)`.
- **Circuit Breaker:** ao atingir `failure_threshold` falhas consecutivas, o circuito passa para `OPEN`, bloqueando chamadas subsequentes com `CircuitBreakerOpenError` (HTTP `503`) sem sobrecarregar o provedor. Após `recovery_timeout_seconds`, transita para `HALF_OPEN` e fecha (`CLOSED`) caso a chamada de sonda seja bem-sucedida.

```python
    def _execute_with_resilience(self, operation: Callable[[], T]) -> T:
        """Executa operacao protegida por disjuntor e retentativas com backoff exponencial."""
        self._circuit_breaker.before_call()
        last_error: PaymentGatewayError | None = None
        for attempt in range(self._max_retries + 1):
            try:
                result = operation()
                self._circuit_breaker.record_success()
                return result
            except GatewayTransientError as exc:
                last_error = exc
                if attempt < self._max_retries:
                    delay = self._base_delay * (2**attempt)
                    self._sleeper(delay)
                    continue
            except PaymentGatewayError as exc:
                self._circuit_breaker.record_failure()
                raise exc

        self._circuit_breaker.record_failure()
        assert last_error is not None
        raise last_error
```
[INSERIR_PERMALINK_GITHUB_AQUI]

## 7.2 Observabilidade: Logs JSON, Rastreamento e Métricas

Implementado em `src/gearflow/infrastructure/observability.py` e `src/gearflow/api/routers/system.py`:

- **Correlação (`X-Request-ID`):** `ObservabilityMiddleware` lê ou gera um UUID por requisição, grava em `request.state.request_id`, devolve no cabeçalho de resposta `X-Request-ID` e injeta no log estruturado em JSON (`JsonLogFormatter`).
- **Métricas em Memória (`GET /metrics`):** `MetricsRegistry` registra de forma *thread-safe* o total de requisições, falhas `5xx`, latência média em milissegundos, contagem por status HTTP e o estado do Circuit Breaker.
- **Health Check (`GET /health`):** verifica conectividade real com o SQLite (`SELECT 1` via `check_db_health`) e inclui o retrato do disjuntor (`healthy`, `degraded` se `OPEN`, ou `503 unhealthy` se o banco estiver indisponível).

## 7.3 Tratamento Global e Uniforme de Erros

Em `src/gearflow/api/error_handlers.py`, todas as exceções são convertidas para o envelope único `{"error": {"code", "message", "details", "request_id"}}` com mapeamento determinístico:

- `EntityNotFoundError` -> `404 Not Found`
- `ConflictError` -> `409 Conflict`
- `BusinessRuleError` / `InvalidStateTransitionError` / `RequestValidationError` -> `422 Unprocessable Content`
- `PaymentGatewayError` -> `502 Bad Gateway`
- `CircuitBreakerOpenError` -> `503 Service Unavailable`
- Exceções inesperadas -> `500 Internal Server Error`
