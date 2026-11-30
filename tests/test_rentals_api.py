"""Testes de integracao end-to-end para todos os fluxos CRUD e regras da GearFlow API."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi.testclient import TestClient


def _create_customer(
    client: TestClient,
    *,
    name: str = "Studio Luz",
    email: str = "studio@luz.com",
    document: str = "11222333000181",
    profile: str = "CORPORATE",
    credit_limit: str | None = None,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "name": name,
        "email": email,
        "document": document,
        "profile": profile,
    }
    if credit_limit is not None:
        payload["credit_limit"] = credit_limit
    res = client.post("/api/v1/customers", json=payload)
    assert res.status_code == 201
    return res.json()  # type: ignore[no-any-return]


def _create_equipment(
    client: TestClient,
    *,
    name: str = "RED V-Raptor 8K",
    category: str = "CAMERA",
    serial_number: str = "RED-8K-001",
    daily_rate: str = "1200.00",
    replacement_value: str = "120000.00",
) -> dict[str, object]:
    res = client.post(
        "/api/v1/equipments",
        json={
            "name": name,
            "category": category,
            "serial_number": serial_number,
            "daily_rate": daily_rate,
            "replacement_value": replacement_value,
        },
    )
    assert res.status_code == 201
    return res.json()  # type: ignore[no-any-return]


def test_customers_crud_and_soft_delete(client: TestClient) -> None:
    """Deve executar CRUD completo de clientes, filtros e soft delete."""
    created = _create_customer(client)
    customer_id = str(created["id"])
    assert created["credit_limit"] == "25000.00"

    # Duplicidade de e-mail gera 409
    dup = client.post(
        "/api/v1/customers",
        json={
            "name": "Outro",
            "email": "studio@luz.com",
            "document": "99888777000100",
            "profile": "INDIVIDUAL",
        },
    )
    assert dup.status_code == 409

    listed = client.get("/api/v1/customers", params={"profile": "CORPORATE", "active": True})
    assert listed.status_code == 200
    assert listed.json()["total"] == 1

    updated = client.put(
        f"/api/v1/customers/{customer_id}",
        json={"name": "Studio Luz Ltda", "credit_limit": "30000.00"},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Studio Luz Ltda"
    assert updated.json()["credit_limit"] == "30000.00"

    deactivated = client.delete(f"/api/v1/customers/{customer_id}")
    assert deactivated.status_code == 200
    assert deactivated.json()["active"] is False

    fetched = client.get(f"/api/v1/customers/{customer_id}")
    assert fetched.status_code == 200
    assert fetched.json()["active"] is False


def test_equipments_crud_maintenance_and_retire(client: TestClient) -> None:
    """Deve executar CRUD de equipamentos com filtros e controle de estado."""
    eq = _create_equipment(client)
    eq_id = str(eq["id"])

    listed = client.get("/api/v1/equipments", params={"category": "CAMERA", "status": "AVAILABLE"})
    assert listed.status_code == 200
    assert listed.json()["total"] == 1

    maint = client.put(
        f"/api/v1/equipments/{eq_id}",
        json={"daily_rate": "1350.00", "status": "IN_MAINTENANCE"},
    )
    assert maint.status_code == 200
    assert maint.json()["status"] == "IN_MAINTENANCE"
    assert maint.json()["daily_rate"] == "1350.00"

    retired = client.delete(f"/api/v1/equipments/{eq_id}")
    assert retired.status_code == 200
    assert retired.json()["status"] == "RETIRED"
    assert retired.json()["active"] is False


def test_rental_full_lifecycle_anti_overbooking_and_late_return(client: TestClient) -> None:
    """Deve cobrir reserva, bloqueio anti-overbooking, retirada, devolucao com multa e fatura."""
    cust = _create_customer(client, profile="PARTNER_STUDIO")
    eq1 = _create_equipment(client, serial_number="CAM-100", daily_rate="1000.00")
    eq2 = _create_equipment(
        client,
        name="Microfone Sennheiser MKH416",
        category="AUDIO",
        serial_number="AUD-200",
        daily_rate="200.00",
        replacement_value="6500.00",
    )

    start = date.today() + timedelta(days=3)
    end = start + timedelta(days=1)  # 2 dias

    draft = client.post(
        "/api/v1/rentals",
        json={
            "customer_id": cust["id"],
            "equipment_ids": [eq1["id"]],
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "addons": ["EXPRESS_DELIVERY"],
            "notes": "Set externo",
        },
    )
    assert draft.status_code == 201
    rental_id = draft.json()["id"]
    assert draft.json()["status"] == "DRAFT"

    # Atualiza rascunho incluindo segundo equipamento e seguro
    updated = client.put(
        f"/api/v1/rentals/{rental_id}",
        json={
            "equipment_ids": [eq1["id"], eq2["id"]],
            "addons": ["EXPRESS_DELIVERY", "DAMAGE_INSURANCE"],
        },
    )
    assert updated.status_code == 200
    assert len(updated.json()["items"]) == 2
    assert updated.json()["pricing"]["addons_amount"] == "408.00"

    # Confirma reserva e gera fatura
    confirmed = client.post(
        f"/api/v1/rentals/{rental_id}/confirm",
        json={"payment_method": "PIX", "pay_immediately": False},
    )
    assert confirmed.status_code == 200
    assert confirmed.json()["rental"]["status"] == "CONFIRMED"
    invoice_id = confirmed.json()["invoice"]["id"]
    assert confirmed.json()["invoice"]["status"] == "PENDING"

    # Overbooking no mesmo periodo deve retornar 409
    overbooking = client.post(
        "/api/v1/rentals",
        json={
            "customer_id": cust["id"],
            "equipment_ids": [eq1["id"]],
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
        },
    )
    assert overbooking.status_code == 409
    assert overbooking.json()["error"]["code"] == "EQUIPMENT_OVERBOOKING"

    # Reserva em janela nao conflitante deve ser aceita
    next_window = client.post(
        "/api/v1/rentals",
        json={
            "customer_id": cust["id"],
            "equipment_ids": [eq1["id"]],
            "start_date": (end + timedelta(days=2)).isoformat(),
            "end_date": (end + timedelta(days=3)).isoformat(),
        },
    )
    assert next_window.status_code == 201
    # Exclui o segundo rascunho
    assert client.delete(f"/api/v1/rentals/{next_window.json()['id']}").status_code == 204

    # Retirada e pagamento da fatura
    picked = client.post(f"/api/v1/rentals/{rental_id}/pickup")
    assert picked.status_code == 200
    assert picked.json()["status"] == "ACTIVE"

    paid = client.post(
        f"/api/v1/invoices/{invoice_id}/pay",
        json={"payment_method": "PIX"},
    )
    assert paid.status_code == 200
    assert paid.json()["status"] == "PAID"

    # Devolucao com 1 dia de atraso gera multa automatica e libera equipamento
    returned = client.post(
        f"/api/v1/rentals/{rental_id}/return",
        json={"actual_return_date": (end + timedelta(days=1)).isoformat()},
    )
    assert returned.status_code == 200
    assert returned.json()["rental"]["status"] == "RETURNED"
    assert returned.json()["rental"]["pricing"]["late_fee_amount"] == "1800.00"
    assert returned.json()["invoice"]["late_fee_amount"] == "1800.00"
    assert client.get(f"/api/v1/equipments/{eq1['id']}").json()["status"] == "AVAILABLE"


def test_rental_cancellation_refund_credit_limit_and_observability(client: TestClient) -> None:
    """Deve aplicar politica de cancelamento com estorno, limite de credito e metricas."""
    cust = _create_customer(
        client,
        email="pf@cine.com",
        document="12345678900",
        profile="INDIVIDUAL",
        credit_limit="3000.00",
    )
    eq = _create_equipment(client, serial_number="LENS-50", daily_rate="1000.00")

    # Excede limite de credito (3 dias * 1000 + 30% caucao = 3900 > 3000)
    over_limit = client.post(
        "/api/v1/rentals",
        json={
            "customer_id": cust["id"],
            "equipment_ids": [eq["id"]],
            "start_date": (date.today() + timedelta(days=5)).isoformat(),
            "end_date": (date.today() + timedelta(days=7)).isoformat(),
        },
    )
    assert over_limit.status_code == 422
    assert over_limit.json()["error"]["code"] == "CREDIT_LIMIT_EXCEEDED"

    # Locacao dentro do limite (1 dia * 1000 + 30% caucao = 1300 <= 3000)
    start = date.today() + timedelta(days=5)
    draft = client.post(
        "/api/v1/rentals",
        json={
            "customer_id": cust["id"],
            "equipment_ids": [eq["id"]],
            "start_date": start.isoformat(),
            "end_date": start.isoformat(),
        },
    ).json()
    confirm = client.post(
        f"/api/v1/rentals/{draft['id']}/confirm",
        json={"payment_method": "CREDIT_CARD", "pay_immediately": True},
    )
    assert confirm.status_code == 200
    assert confirm.json()["invoice"]["status"] == "PAID"

    # Cancelamento com 1 dia de antecedencia cobra 20% e estorna 80%
    cancelled = client.post(
        f"/api/v1/rentals/{draft['id']}/cancel",
        json={"cancellation_date": (start - timedelta(days=1)).isoformat()},
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["rental"]["status"] == "CANCELLED"
    assert cancelled.json()["rental"]["pricing"]["cancellation_fee_amount"] == "200.00"
    assert cancelled.json()["invoice"]["refunded_amount"] == "800.00"
    assert cancelled.json()["invoice"]["status"] == "PARTIALLY_REFUNDED"

    # Verifica listagem de faturas, /health e /metrics
    invoices = client.get("/api/v1/invoices", params={"customer_id": cust["id"]})
    assert invoices.status_code == 200
    assert invoices.json()["total"] == 1

    health = client.get("/health")
    assert health.status_code == 200
    assert "X-Request-ID" in health.headers
    assert health.json()["database"] == "up"

    metrics = client.get("/metrics")
    assert metrics.status_code == 200
    assert metrics.json()["total_requests"] >= 5
