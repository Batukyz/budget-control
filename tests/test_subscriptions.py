from datetime import date, timedelta

from app.main import _is_paid_this_cycle

TODAY = date.today().isoformat()
IN_3_DAYS = (date.today() + timedelta(days=3)).isoformat()
IN_30_DAYS = (date.today() + timedelta(days=30)).isoformat()


def test_subscriptions_require_auth(anon_client):
    assert anon_client.get("/subscriptions").status_code == 401


def test_create_subscription(client):
    response = client.post(
        "/subscriptions",
        json={"name": "Netflix", "amount": 199.99, "billing_cycle": "monthly", "next_due_date": IN_3_DAYS},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Netflix"
    assert body["is_active"] is True
    assert body["billing_cycle"] == "monthly"


def test_create_subscription_defaults_billing_cycle_to_monthly(client):
    response = client.post("/subscriptions", json={"name": "Spotify", "amount": 55, "next_due_date": IN_3_DAYS})
    assert response.status_code == 201
    assert response.json()["billing_cycle"] == "monthly"


def test_list_subscriptions_sorted_by_next_due_date(client):
    client.post("/subscriptions", json={"name": "B", "amount": 10, "next_due_date": IN_30_DAYS})
    client.post("/subscriptions", json={"name": "A", "amount": 10, "next_due_date": IN_3_DAYS})

    response = client.get("/subscriptions")
    names = [s["name"] for s in response.json()]
    assert names == ["A", "B"]


def test_update_subscription(client):
    created = client.post(
        "/subscriptions", json={"name": "Netflix", "amount": 199.99, "next_due_date": IN_3_DAYS}
    ).json()
    response = client.put(f"/subscriptions/{created['id']}", json={"is_active": False})
    assert response.status_code == 200
    assert response.json()["is_active"] is False
    assert response.json()["name"] == "Netflix"


def test_delete_subscription(client):
    created = client.post(
        "/subscriptions", json={"name": "Netflix", "amount": 199.99, "next_due_date": IN_3_DAYS}
    ).json()
    response = client.delete(f"/subscriptions/{created['id']}")
    assert response.status_code == 204
    assert client.get(f"/subscriptions/{created['id']}").status_code == 404


def test_list_subscriptions_filters_by_active_status(client):
    active = client.post("/subscriptions", json={"name": "Active", "amount": 10, "next_due_date": IN_3_DAYS}).json()
    cancelled = client.post(
        "/subscriptions", json={"name": "Cancelled", "amount": 10, "next_due_date": IN_3_DAYS}
    ).json()
    client.put(f"/subscriptions/{cancelled['id']}", json={"is_active": False})

    response = client.get("/subscriptions", params={"is_active": True})
    names = [s["name"] for s in response.json()]
    assert names == ["Active"]


def test_list_subscriptions_paginates(client):
    for i in range(5):
        client.post("/subscriptions", json={"name": f"Sub{i}", "amount": 10, "next_due_date": IN_3_DAYS})

    first_page = client.get("/subscriptions", params={"limit": 2, "skip": 0}).json()
    second_page = client.get("/subscriptions", params={"limit": 2, "skip": 2}).json()
    assert len(first_page) == 2
    assert len(second_page) == 2
    assert {s["id"] for s in first_page}.isdisjoint({s["id"] for s in second_page})


def test_subscriptions_scoped_to_owner(make_authed_client):
    alice = make_authed_client(email="alice_sub@example.com")
    bob = make_authed_client(email="bob_sub@example.com")

    alice.post("/subscriptions", json={"name": "Netflix", "amount": 10, "next_due_date": IN_3_DAYS})
    bob.post("/subscriptions", json={"name": "Spotify", "amount": 10, "next_due_date": IN_3_DAYS})

    assert len(alice.get("/subscriptions").json()) == 1
    assert alice.get("/subscriptions").json()[0]["name"] == "Netflix"


def test_pay_subscription_requires_auth(anon_client):
    assert anon_client.post("/subscriptions/1/pay").status_code == 401


def test_pay_subscription_creates_transaction_and_advances_due_date(client):
    created = client.post(
        "/subscriptions",
        json={"name": "Netflix", "amount": 199.99, "category": "Eğlence", "billing_cycle": "monthly", "next_due_date": TODAY},
    ).json()

    response = client.post(f"/subscriptions/{created['id']}/pay")
    assert response.status_code == 200
    body = response.json()

    assert body["transaction"]["amount"] == 199.99
    assert body["transaction"]["type"] == "expense"
    assert body["transaction"]["category"] == "Eğlence"
    assert body["transaction"]["note"] == "Netflix"
    assert body["transaction"]["occurred_on"] == TODAY

    assert body["subscription"]["next_due_date"] > TODAY

    transactions = client.get("/transactions").json()
    assert len(transactions) == 1


def test_pay_subscription_advances_weekly_by_seven_days(client):
    created = client.post(
        "/subscriptions", json={"name": "Weekly", "amount": 10, "billing_cycle": "weekly", "next_due_date": TODAY}
    ).json()
    response = client.post(f"/subscriptions/{created['id']}/pay")
    body = response.json()
    expected = (date.today() + timedelta(days=7)).isoformat()
    assert body["subscription"]["next_due_date"] == expected


def test_pay_subscription_not_found(client):
    assert client.post("/subscriptions/999/pay").status_code == 404


def test_new_subscription_starts_unpaid(client):
    created = client.post(
        "/subscriptions", json={"name": "Netflix", "amount": 10, "next_due_date": TODAY}
    ).json()
    assert created["is_paid_this_cycle"] is False
    assert created["last_paid_date"] is None


def test_pay_subscription_marks_it_paid_this_cycle(client):
    created = client.post(
        "/subscriptions", json={"name": "Netflix", "amount": 10, "next_due_date": TODAY}
    ).json()
    response = client.post(f"/subscriptions/{created['id']}/pay")
    body = response.json()["subscription"]
    assert body["is_paid_this_cycle"] is True
    assert body["last_paid_date"] == TODAY

    refetched = client.get(f"/subscriptions/{created['id']}").json()
    assert refetched["is_paid_this_cycle"] is True


def test_is_paid_this_cycle_monthly_resets_on_new_month():
    today = date(2026, 3, 15)
    assert _is_paid_this_cycle(date(2026, 3, 1), "monthly", today) is True
    assert _is_paid_this_cycle(date(2026, 2, 28), "monthly", today) is False


def test_is_paid_this_cycle_weekly_resets_after_seven_days():
    today = date(2026, 3, 15)
    assert _is_paid_this_cycle(date(2026, 3, 10), "weekly", today) is True
    assert _is_paid_this_cycle(date(2026, 3, 8), "weekly", today) is False


def test_is_paid_this_cycle_yearly_resets_on_new_year():
    today = date(2026, 1, 5)
    assert _is_paid_this_cycle(date(2026, 1, 1), "yearly", today) is True
    assert _is_paid_this_cycle(date(2025, 12, 31), "yearly", today) is False


def test_is_paid_this_cycle_none_is_unpaid():
    assert _is_paid_this_cycle(None, "monthly", date(2026, 3, 15)) is False


def test_pay_subscription_scoped_to_owner(make_authed_client):
    alice = make_authed_client(email="alice_pay@example.com")
    bob = make_authed_client(email="bob_pay@example.com")
    created = alice.post("/subscriptions", json={"name": "Netflix", "amount": 10, "next_due_date": TODAY}).json()

    response = bob.post(f"/subscriptions/{created['id']}/pay")
    assert response.status_code == 404



def test_subscriptions_summary_requires_auth(anon_client):
    assert anon_client.get("/subscriptions/summary").status_code == 401


def test_subscriptions_summary_empty(client):
    res = client.get("/subscriptions/summary")
    assert res.status_code == 200
    data = res.json()
    assert data["active_count"] == 0
    assert data["inactive_count"] == 0
    assert data["total_count"] == 0
    assert data["monthly_commitment"] == 0.0
    assert data["yearly_commitment"] == 0.0
    assert data["renewals_next_30_days"] == 0
    assert data["next_renewal"] is None
    assert data["by_category"] == []


def test_subscriptions_summary_calculations(client):
    today = date.today()
    in_5_days = (today + timedelta(days=5)).isoformat()
    in_20_days = (today + timedelta(days=20)).isoformat()
    in_45_days = (today + timedelta(days=45)).isoformat()

    client.post(
        "/subscriptions",
        json={"name": "Spotify", "amount": 100.0, "billing_cycle": "monthly", "category": "Müzik", "next_due_date": in_5_days},
    )
    client.post(
        "/subscriptions",
        json={"name": "Amazon Prime", "amount": 1200.0, "billing_cycle": "yearly", "category": "Alışveriş", "next_due_date": in_20_days},
    )
    client.post(
        "/subscriptions",
        json={"name": "Hosting", "amount": 200.0, "billing_cycle": "monthly", "category": "İş", "next_due_date": in_45_days},
    )
    s4 = client.post(
        "/subscriptions",
        json={"name": "Gym", "amount": 500.0, "billing_cycle": "monthly", "category": "Spor", "next_due_date": in_5_days},
    ).json()
    client.put(f"/subscriptions/{s4['id']}", json={"is_active": False})

    res = client.get("/subscriptions/summary")
    assert res.status_code == 200
    data = res.json()
    assert data["active_count"] == 3
    assert data["inactive_count"] == 1
    assert data["total_count"] == 4
    assert data["monthly_commitment"] == 400.0
    assert data["yearly_commitment"] == 4800.0
    assert data["renewals_next_30_days"] == 2
    assert data["next_renewal"]["name"] == "Spotify"
    assert data["next_renewal"]["amount"] == 100.0

    categories = {c["category"]: c["monthly_amount"] for c in data["by_category"]}
    assert categories["İş"] == 200.0
    assert categories["Müzik"] == 100.0
    assert categories["Alışveriş"] == 100.0
    assert "Spor" not in categories


def test_subscriptions_summary_scoped_to_owner(make_authed_client):
    alice = make_authed_client(email="alice_summary@example.com")
    bob = make_authed_client(email="bob_summary@example.com")

    alice.post(
        "/subscriptions",
        json={"name": "Alice Sub", "amount": 50.0, "billing_cycle": "monthly", "next_due_date": TODAY},
    )
    bob.post(
        "/subscriptions",
        json={"name": "Bob Sub", "amount": 200.0, "billing_cycle": "monthly", "next_due_date": TODAY},
    )

    res_alice = alice.get("/subscriptions/summary").json()
    res_bob = bob.get("/subscriptions/summary").json()

    assert res_alice["active_count"] == 1
    assert res_alice["monthly_commitment"] == 50.0
    assert res_bob["active_count"] == 1
    assert res_bob["monthly_commitment"] == 200.0
