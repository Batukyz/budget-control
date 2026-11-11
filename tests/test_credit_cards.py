from datetime import date

TODAY = date.today()


def test_credit_cards_require_auth(anon_client):
    assert anon_client.get("/credit-cards").status_code == 401


def test_create_credit_card(client):
    response = client.post(
        "/credit-cards",
        json={
            "bank_name": "Garanti BBVA",
            "card_name": "Bonus",
            "limit_amount": 20000,
            "current_debt": 5000,
            "statement_day": 15,
            "due_day": 25,
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["bank_name"] == "Garanti BBVA"
    assert body["available_limit"] == 15000
    assert "next_statement_date" in body
    assert "next_due_date" in body


def test_create_credit_card_defaults_current_debt_to_zero(client):
    response = client.post(
        "/credit-cards",
        json={"bank_name": "Akbank", "limit_amount": 10000, "statement_day": 5, "due_day": 20},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["current_debt"] == 0
    assert body["available_limit"] == 10000


def test_create_credit_card_rejects_invalid_day(client):
    response = client.post(
        "/credit-cards",
        json={"bank_name": "Akbank", "limit_amount": 10000, "statement_day": 32, "due_day": 20},
    )
    assert response.status_code == 422


def test_create_credit_card_rejects_empty_bank_name(client):
    response = client.post(
        "/credit-cards",
        json={"bank_name": "", "limit_amount": 10000, "statement_day": 5, "due_day": 20},
    )
    assert response.status_code == 422


def test_next_occurrence_of_day_rolls_to_next_month_when_day_passed(client):
    past_day = TODAY.day - 1 if TODAY.day > 1 else 28
    response = client.post(
        "/credit-cards",
        json={"bank_name": "Akbank", "limit_amount": 10000, "statement_day": past_day, "due_day": past_day},
    )
    body = response.json()
    assert date.fromisoformat(body["next_statement_date"]) >= TODAY
    assert date.fromisoformat(body["next_due_date"]) >= TODAY


def test_update_credit_card(client):
    created = client.post(
        "/credit-cards",
        json={"bank_name": "Akbank", "limit_amount": 10000, "statement_day": 5, "due_day": 20},
    ).json()
    response = client.put(f"/credit-cards/{created['id']}", json={"current_debt": 2500})
    assert response.status_code == 200
    body = response.json()
    assert body["current_debt"] == 2500
    assert body["available_limit"] == 7500
    assert body["bank_name"] == "Akbank"


def test_delete_credit_card(client):
    created = client.post(
        "/credit-cards",
        json={"bank_name": "Akbank", "limit_amount": 10000, "statement_day": 5, "due_day": 20},
    ).json()
    response = client.delete(f"/credit-cards/{created['id']}")
    assert response.status_code == 204
    assert client.get(f"/credit-cards/{created['id']}").status_code == 404


def test_credit_cards_scoped_to_owner(make_authed_client):
    alice = make_authed_client(email="alice_card@example.com")
    bob = make_authed_client(email="bob_card@example.com")

    alice.post("/credit-cards", json={"bank_name": "Alice Bank", "limit_amount": 1000, "statement_day": 1, "due_day": 10})
    bob.post("/credit-cards", json={"bank_name": "Bob Bank", "limit_amount": 2000, "statement_day": 1, "due_day": 10})

    cards = alice.get("/credit-cards").json()
    assert len(cards) == 1
    assert cards[0]["bank_name"] == "Alice Bank"


def test_pay_credit_card_debt_success(client):
    card = client.post(
        "/credit-cards",
        json={"bank_name": "Garanti BBVA", "limit_amount": 20000, "current_debt": 5000, "statement_day": 5, "due_day": 20},
    ).json()

    res = client.post(
        f"/credit-cards/{card['id']}/pay-debt",
        json={"amount": 2000.0, "note": "Kısmi borç ödeme"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["card"]["current_debt"] == 3000.0
    assert data["card"]["available_limit"] == 17000.0
    assert data["transaction"]["amount"] == 2000.0
    assert data["transaction"]["type"] == "expense"
    assert data["transaction"]["category"] == "Kredi Kartı Ödemesi"
    assert data["transaction"]["credit_card_id"] is None

    # Verify transaction is in activity list
    txs = client.get("/transactions").json()
    assert len(txs) == 1
    assert txs[0]["amount"] == 2000.0


def test_pay_credit_card_debt_rejects_overpayment(client):
    card = client.post(
        "/credit-cards",
        json={"bank_name": "Garanti BBVA", "limit_amount": 20000, "current_debt": 1000, "statement_day": 5, "due_day": 20},
    ).json()

    res = client.post(
        f"/credit-cards/{card['id']}/pay-debt",
        json={"amount": 1500.0},
    )
    assert res.status_code == 400
    assert "büyük olamaz" in res.json()["detail"]


def test_pay_credit_card_debt_rejects_zero_debt(client):
    card = client.post(
        "/credit-cards",
        json={"bank_name": "Garanti BBVA", "limit_amount": 20000, "current_debt": 0, "statement_day": 5, "due_day": 20},
    ).json()

    res = client.post(
        f"/credit-cards/{card['id']}/pay-debt",
        json={"amount": 100.0},
    )
    assert res.status_code == 400


def test_pay_credit_card_debt_scoped_to_owner(make_authed_client):
    alice = make_authed_client(email="alice_debt@example.com")
    bob = make_authed_client(email="bob_debt@example.com")

    card = alice.post(
        "/credit-cards",
        json={"bank_name": "Alice Bank", "limit_amount": 1000, "current_debt": 500, "statement_day": 1, "due_day": 10},
    ).json()

    res = bob.post(f"/credit-cards/{card['id']}/pay-debt", json={"amount": 100.0})
    assert res.status_code == 404



def test_credit_cards_summary_requires_auth(anon_client):
    assert anon_client.get("/credit-cards/summary").status_code == 401


def test_credit_cards_summary_empty(client):
    res = client.get("/credit-cards/summary")
    assert res.status_code == 200
    data = res.json()
    assert data["total_cards"] == 0
    assert data["total_limit"] == 0.0
    assert data["total_debt"] == 0.0
    assert data["total_available_limit"] == 0.0
    assert data["total_installment_debt"] == 0.0
    assert data["total_active_installments"] == 0
    assert data["overall_utilization_rate"] == 0.0
    assert data["next_payment_due"] is None
    assert data["next_statement"] is None


def test_credit_cards_summary_calculations(client):
    # Card 1: 50,000 limit, 10,000 debt (20% utilization)
    client.post(
        "/credit-cards",
        json={"bank_name": "Garanti", "card_name": "Bonus", "limit_amount": 50000.0, "current_debt": 10000.0, "statement_day": 10, "due_day": 20},
    )
    # Card 2: 50,000 limit, 20,000 debt (40% utilization)
    client.post(
        "/credit-cards",
        json={"bank_name": "Yapı Kredi", "card_name": "World", "limit_amount": 50000.0, "current_debt": 20000.0, "statement_day": 15, "due_day": 25},
    )

    res = client.get("/credit-cards/summary")
    assert res.status_code == 200
    data = res.json()
    assert data["total_cards"] == 2
    assert data["total_limit"] == 100000.0
    assert data["total_debt"] == 30000.0
    assert data["total_available_limit"] == 70000.0
    # 30,000 / 100,000 = 30.0%
    assert data["overall_utilization_rate"] == 30.0
    assert data["next_payment_due"] is not None
    assert data["next_statement"] is not None


def test_credit_cards_summary_scoped_to_owner(make_authed_client):
    alice = make_authed_client(email="alice_cc_sum@example.com")
    bob = make_authed_client(email="bob_cc_sum@example.com")

    alice.post(
        "/credit-cards",
        json={"bank_name": "Alice Bank", "limit_amount": 10000.0, "current_debt": 2000.0, "statement_day": 1, "due_day": 10},
    )
    bob.post(
        "/credit-cards",
        json={"bank_name": "Bob Bank", "limit_amount": 50000.0, "current_debt": 15000.0, "statement_day": 1, "due_day": 10},
    )

    alice_sum = alice.get("/credit-cards/summary").json()
    bob_sum = bob.get("/credit-cards/summary").json()

    assert alice_sum["total_cards"] == 1
    assert alice_sum["total_debt"] == 2000.0
    assert alice_sum["overall_utilization_rate"] == 20.0

    assert bob_sum["total_cards"] == 1
    assert bob_sum["total_debt"] == 15000.0
    assert bob_sum["overall_utilization_rate"] == 30.0
