from datetime import date, timedelta

TODAY = date.today().isoformat()
YESTERDAY = (date.today() - timedelta(days=1)).isoformat()


def test_transactions_require_auth(anon_client):
    assert anon_client.get("/transactions").status_code == 401
    assert anon_client.post("/transactions", json={"amount": 10, "type": "expense"}).status_code == 401


def test_create_transaction_defaults_to_today(client):
    response = client.post("/transactions", json={"amount": 42.5, "type": "expense"})
    assert response.status_code == 201
    body = response.json()
    assert body["amount"] == 42.5
    assert body["type"] == "expense"
    assert body["occurred_on"] == TODAY


def test_create_transaction_with_all_fields(client):
    response = client.post(
        "/transactions",
        json={
            "amount": 15,
            "type": "income",
            "category": "Maaş",
            "note": "Ağustos maaşı",
            "occurred_on": YESTERDAY,
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["category"] == "Maaş"
    assert body["note"] == "Ağustos maaşı"
    assert body["occurred_on"] == YESTERDAY


def test_create_transaction_rejects_non_positive_amount(client):
    response = client.post("/transactions", json={"amount": 0, "type": "expense"})
    assert response.status_code == 422


def test_create_transaction_rejects_invalid_type(client):
    response = client.post("/transactions", json={"amount": 10, "type": "savings"})
    assert response.status_code == 422


def test_create_transaction_rejects_oversized_category_and_note(client):
    response = client.post(
        "/transactions",
        json={"amount": 10, "type": "expense", "category": "a" * 101},
    )
    assert response.status_code == 422

    response = client.post(
        "/transactions",
        json={"amount": 10, "type": "expense", "note": "a" * 1001},
    )
    assert response.status_code == 422


def test_list_transactions_sorted_newest_first(client):
    client.post("/transactions", json={"amount": 1, "type": "expense", "occurred_on": YESTERDAY})
    client.post("/transactions", json={"amount": 2, "type": "expense", "occurred_on": TODAY})

    response = client.get("/transactions")
    assert response.status_code == 200
    dates = [t["occurred_on"] for t in response.json()]
    assert dates == [TODAY, YESTERDAY]


def test_get_transaction(client):
    created = client.post("/transactions", json={"amount": 5, "type": "expense"}).json()
    response = client.get(f"/transactions/{created['id']}")
    assert response.status_code == 200
    assert response.json()["id"] == created["id"]


def test_get_transaction_not_found(client):
    assert client.get("/transactions/999").status_code == 404


def test_update_transaction(client):
    created = client.post("/transactions", json={"amount": 5, "type": "expense"}).json()
    response = client.put(f"/transactions/{created['id']}", json={"amount": 9, "note": "güncellendi"})
    assert response.status_code == 200
    body = response.json()
    assert body["amount"] == 9
    assert body["note"] == "güncellendi"
    assert body["type"] == "expense"  # untouched fields stay the same


def test_delete_transaction(client):
    created = client.post("/transactions", json={"amount": 5, "type": "expense"}).json()
    response = client.delete(f"/transactions/{created['id']}")
    assert response.status_code == 204
    assert client.get(f"/transactions/{created['id']}").status_code == 404


def test_list_transactions_filters_by_type_and_category(client):
    client.post("/transactions", json={"amount": 1, "type": "expense", "category": "Market"})
    client.post("/transactions", json={"amount": 2, "type": "expense", "category": "Ulaşım"})
    client.post("/transactions", json={"amount": 3, "type": "income", "category": "Market"})

    response = client.get("/transactions", params={"type": "expense", "category": "Market"})
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["category"] == "Market"
    assert body[0]["type"] == "expense"


def test_list_transactions_search_matches_note_case_insensitively(client):
    client.post("/transactions", json={"amount": 1, "type": "expense", "note": "Haftalık market alışverişi"})
    client.post("/transactions", json={"amount": 2, "type": "expense", "note": "Otobüs bileti"})

    response = client.get("/transactions", params={"search": "MARKET"})
    body = response.json()
    assert len(body) == 1
    assert body[0]["note"] == "Haftalık market alışverişi"


def test_list_transactions_search_matches_category(client):
    client.post("/transactions", json={"amount": 1, "type": "expense", "category": "Eğlence"})
    client.post("/transactions", json={"amount": 2, "type": "expense", "category": "Market"})

    response = client.get("/transactions", params={"search": "eğlence"})
    body = response.json()
    assert len(body) == 1
    assert body[0]["category"] == "Eğlence"


def test_list_transactions_filters_by_date_range(client):
    client.post("/transactions", json={"amount": 1, "type": "expense", "occurred_on": YESTERDAY})
    client.post("/transactions", json={"amount": 2, "type": "expense", "occurred_on": TODAY})

    response = client.get("/transactions", params={"from_date": TODAY})
    assert response.status_code == 200
    dates = [t["occurred_on"] for t in response.json()]
    assert dates == [TODAY]


def test_list_transactions_paginates(client):
    for i in range(5):
        client.post("/transactions", json={"amount": i + 1, "type": "expense", "occurred_on": TODAY})

    first_page = client.get("/transactions", params={"limit": 2, "skip": 0}).json()
    second_page = client.get("/transactions", params={"limit": 2, "skip": 2}).json()
    assert len(first_page) == 2
    assert len(second_page) == 2
    assert {t["id"] for t in first_page}.isdisjoint({t["id"] for t in second_page})


def test_transactions_scoped_to_owner(make_authed_client):
    alice = make_authed_client(email="alice_tx@example.com")
    bob = make_authed_client(email="bob_tx@example.com")

    alice_tx = alice.post("/transactions", json={"amount": 1, "type": "expense"}).json()
    bob.post("/transactions", json={"amount": 2, "type": "expense"})
    assert len(bob.get("/transactions").json()) == 1
    assert bob.get(f"/transactions/{alice_tx['id']}").status_code == 404


def test_list_transactions_filters_by_amount_range(client):
    client.post("/transactions", json={"amount": 50, "type": "expense"})
    client.post("/transactions", json={"amount": 150, "type": "expense"})
    client.post("/transactions", json={"amount": 300, "type": "expense"})

    res = client.get("/transactions", params={"min_amount": 100, "max_amount": 200}).json()
    assert len(res) == 1
    assert res[0]["amount"] == 150.0

    res_min = client.get("/transactions", params={"min_amount": 150}).json()
    assert len(res_min) == 2


def test_list_transactions_rejects_min_greater_than_max(client):
    res = client.get("/transactions", params={"min_amount": 300, "max_amount": 100})
    assert res.status_code == 400
    assert "min_amount, max_amount'tan büyük olamaz" in res.json()["detail"]


def test_list_transactions_filters_by_credit_card(client):
    card = client.post(
        "/credit-cards",
        json={"bank_name": "Garanti", "card_name": "Bonus", "limit_amount": 10000, "statement_day": 15, "due_day": 25},
    ).json()

    client.post("/transactions", json={"amount": 100, "type": "expense", "credit_card_id": card["id"]})
    client.post("/transactions", json={"amount": 200, "type": "expense"})

    res = client.get("/transactions", params={"credit_card_id": card["id"]}).json()
    assert len(res) == 1
    assert res[0]["amount"] == 100.0
    assert res[0]["credit_card_id"] == card["id"]


def test_export_transactions_with_filters(client):
    card = client.post(
        "/credit-cards",
        json={"bank_name": "Akbank", "card_name": "Axess", "limit_amount": 5000, "statement_day": 10, "due_day": 20},
    ).json()

    client.post("/transactions", json={"amount": 75, "type": "expense", "credit_card_id": card["id"]})
    client.post("/transactions", json={"amount": 500, "type": "expense"})

    res = client.get("/transactions/export", params={"credit_card_id": card["id"], "max_amount": 100})
    assert res.status_code == 200
    lines = res.text.strip().split("\r\n")
    if len(lines) == 1:
        lines = res.text.strip().split("\n")
    # header + 1 transaction row
    assert len(lines) == 2
    assert "75" in lines[1]


def test_duplicate_transaction_defaults_to_today(client):
    created = client.post(
        "/transactions",
        json={"amount": 150.0, "type": "expense", "category": "Market", "note": "Haftalık alışveriş", "occurred_on": "2026-01-01"},
    ).json()

    res = client.post(f"/transactions/{created['id']}/duplicate")
    assert res.status_code == 201
    dup = res.json()
    assert dup["id"] != created["id"]
    assert dup["amount"] == 150.0
    assert dup["type"] == "expense"
    assert dup["category"] == "Market"
    assert dup["note"] == "Haftalık alışveriş"
    assert dup["occurred_on"] == date.today().isoformat()


def test_duplicate_transaction_with_custom_date_and_note(client):
    created = client.post(
        "/transactions",
        json={"amount": 2500.0, "type": "income", "category": "Freelance", "note": "Ön ödeme"},
    ).json()

    res = client.post(
        f"/transactions/{created['id']}/duplicate",
        json={"occurred_on": "2026-05-15", "note": "Kalan bakiye ödemesi"},
    )
    assert res.status_code == 201
    dup = res.json()
    assert dup["amount"] == 2500.0
    assert dup["occurred_on"] == "2026-05-15"
    assert dup["note"] == "Kalan bakiye ödemesi"


def test_duplicate_transaction_not_found(client):
    res = client.post("/transactions/99999/duplicate")
    assert res.status_code == 404


def test_duplicate_transaction_increases_credit_card_debt(client):
    card = client.post(
        "/credit-cards",
        json={"bank_name": "Garanti", "card_name": "Bonus", "limit_amount": 10000, "statement_day": 1, "due_day": 10},
    ).json()

    tx = client.post(
        "/transactions",
        json={"amount": 300.0, "type": "expense", "credit_card_id": card["id"]},
    ).json()

    # Initial debt is 300
    card_info = client.get(f"/credit-cards/{card['id']}").json()
    assert card_info["current_debt"] == 300.0

    # Duplicate tx
    dup = client.post(f"/transactions/{tx['id']}/duplicate").json()
    assert dup["credit_card_id"] == card["id"]

    # Debt should now be 600
    card_info = client.get(f"/credit-cards/{card['id']}").json()
    assert card_info["current_debt"] == 600.0


def test_duplicate_transaction_scoped_to_owner(make_authed_client):
    alice = make_authed_client(email="alice_dup@example.com")
    bob = make_authed_client(email="bob_dup@example.com")

    tx = alice.post("/transactions", json={"amount": 50, "type": "expense"}).json()
    res = bob.post(f"/transactions/{tx['id']}/duplicate")
    assert res.status_code == 404


def test_batch_delete_transactions_success(client):
    tx1 = client.post("/transactions", json={"amount": 10, "type": "expense"}).json()
    tx2 = client.post("/transactions", json={"amount": 20, "type": "expense"}).json()
    tx3 = client.post("/transactions", json={"amount": 30, "type": "income"}).json()

    res = client.post("/transactions/batch-delete", json={"transaction_ids": [tx1["id"], tx2["id"]]})
    assert res.status_code == 200
    assert res.json()["deleted_count"] == 2

    # Verify tx1 and tx2 are gone, tx3 remains
    assert client.get(f"/transactions/{tx1['id']}").status_code == 404
    assert client.get(f"/transactions/{tx2['id']}").status_code == 404
    assert client.get(f"/transactions/{tx3['id']}").status_code == 200


def test_batch_delete_transactions_adjusts_card_debts(client):
    card = client.post(
        "/credit-cards",
        json={"bank_name": "İş Bankası", "card_name": "Maximum", "limit_amount": 20000, "statement_day": 15, "due_day": 25},
    ).json()

    tx1 = client.post("/transactions", json={"amount": 400, "type": "expense", "credit_card_id": card["id"]}).json()
    tx2 = client.post("/transactions", json={"amount": 600, "type": "expense", "credit_card_id": card["id"]}).json()

    card_info = client.get(f"/credit-cards/{card['id']}").json()
    assert card_info["current_debt"] == 1000.0

    res = client.post("/transactions/batch-delete", json={"transaction_ids": [tx1["id"]]})
    assert res.status_code == 200
    assert res.json()["deleted_count"] == 1

    card_info = client.get(f"/credit-cards/{card['id']}").json()
    assert card_info["current_debt"] == 600.0


def test_batch_delete_transactions_handles_foreign_or_missing_ids(make_authed_client):
    alice = make_authed_client(email="alice_batch@example.com")
    bob = make_authed_client(email="bob_batch@example.com")

    tx_bob = bob.post("/transactions", json={"amount": 100, "type": "income"}).json()

    # Alice tries to delete Bob's tx and a non-existent tx
    res = alice.post("/transactions/batch-delete", json={"transaction_ids": [tx_bob["id"], 99999]})
    assert res.status_code == 200
    assert res.json()["deleted_count"] == 0

    # Bob's transaction is untouched
    assert bob.get(f"/transactions/{tx_bob['id']}").status_code == 200


def test_batch_delete_transactions_rejects_empty_list(client):
    res = client.post("/transactions/batch-delete", json={"transaction_ids": []})
    assert res.status_code == 422

