from datetime import date

TODAY = date.today()
THIS_MONTH = TODAY.replace(day=1).isoformat()


def _months_ago(months: int) -> str:
    total = TODAY.year * 12 + (TODAY.month - 1) - months
    year, month = divmod(total, 12)
    return date(year, month + 1, 1).isoformat()


def test_monthly_trend_requires_auth(anon_client):
    assert anon_client.get("/reports/monthly-trend").status_code == 401


def test_monthly_trend_defaults_to_six_months(client):
    response = client.get("/reports/monthly-trend")
    assert response.status_code == 200
    assert len(response.json()) == 6


def test_monthly_trend_last_entry_is_current_month(client):
    client.post("/transactions", json={"amount": 1000, "type": "income", "occurred_on": THIS_MONTH})
    client.post("/transactions", json={"amount": 300, "type": "expense", "occurred_on": THIS_MONTH})

    response = client.get("/reports/monthly-trend", params={"months": 3})
    entries = response.json()
    current_key = f"{TODAY.year:04d}-{TODAY.month:02d}"
    assert entries[-1]["month"] == current_key
    assert entries[-1]["income"] == 1000
    assert entries[-1]["expense"] == 300


def test_monthly_trend_includes_empty_months_as_zero(client):
    response = client.get("/reports/monthly-trend", params={"months": 3})
    entries = response.json()
    assert all(e["income"] == 0 and e["expense"] == 0 for e in entries)


def test_monthly_trend_excludes_older_months(client):
    client.post("/transactions", json={"amount": 999, "type": "income", "occurred_on": _months_ago(5)})
    response = client.get("/reports/monthly-trend", params={"months": 2})
    total_income = sum(e["income"] for e in response.json())
    assert total_income == 0


def test_category_breakdown_requires_auth(anon_client):
    assert anon_client.get("/reports/category-breakdown").status_code == 401


def test_category_breakdown_defaults_to_current_month_expenses(client):
    client.post("/transactions", json={"amount": 200, "type": "expense", "category": "Market", "occurred_on": THIS_MONTH})
    client.post("/transactions", json={"amount": 100, "type": "expense", "category": "Ulaşım", "occurred_on": THIS_MONTH})
    client.post("/transactions", json={"amount": 5000, "type": "income", "occurred_on": THIS_MONTH})

    response = client.get("/reports/category-breakdown")
    assert response.status_code == 200
    body = response.json()
    assert body == [{"category": "Market", "amount": 200}, {"category": "Ulaşım", "amount": 100}]


def test_category_breakdown_groups_missing_category_as_diger(client):
    client.post("/transactions", json={"amount": 50, "type": "expense", "occurred_on": THIS_MONTH})
    response = client.get("/reports/category-breakdown")
    assert response.json() == [{"category": "Diğer", "amount": 50}]


def test_category_breakdown_supports_income_type(client):
    client.post("/transactions", json={"amount": 5000, "type": "income", "category": "Maaş", "occurred_on": THIS_MONTH})
    client.post("/transactions", json={"amount": 200, "type": "expense", "category": "Market", "occurred_on": THIS_MONTH})

    response = client.get("/reports/category-breakdown", params={"type": "income"})
    assert response.json() == [{"category": "Maaş", "amount": 5000}]


def test_category_breakdown_rejects_bad_month_format(client):
    response = client.get("/reports/category-breakdown", params={"month": "not-a-month"})
    assert response.status_code == 400
    out_of_range = client.get("/reports/category-breakdown", params={"month": "2026-15"})
    assert out_of_range.status_code == 400


def test_category_breakdown_scoped_to_owner(make_authed_client):
    alice = make_authed_client(email="alice_report@example.com")
    bob = make_authed_client(email="bob_report@example.com")

    alice.post("/transactions", json={"amount": 100, "type": "expense", "category": "Market", "occurred_on": THIS_MONTH})
    bob.post("/transactions", json={"amount": 999, "type": "expense", "category": "Ulaşım", "occurred_on": THIS_MONTH})

    response = alice.get("/reports/category-breakdown")
    assert response.json() == [{"category": "Market", "amount": 100}]


def test_report_summary_requires_auth(anon_client):
    assert anon_client.get("/reports/summary").status_code == 401


def test_report_summary_empty_month(client):
    response = client.get("/reports/summary")
    assert response.status_code == 200
    data = response.json()
    assert data["total_income"] == 0.0
    assert data["total_expense"] == 0.0
    assert data["net_savings"] == 0.0
    assert data["savings_rate"] == 0.0
    assert data["transaction_count"] == 0
    assert data["income_count"] == 0
    assert data["expense_count"] == 0
    assert data["average_expense"] == 0.0
    assert data["largest_expense"] is None
    assert data["top_expense_category"] is None


def test_report_summary_calculations(client):
    client.post("/transactions", json={"amount": 5000, "type": "income", "occurred_on": THIS_MONTH})
    client.post("/transactions", json={"amount": 3000, "type": "income", "occurred_on": THIS_MONTH})
    client.post("/transactions", json={"amount": 1200, "type": "expense", "category": "Market", "occurred_on": THIS_MONTH})
    client.post("/transactions", json={"amount": 800, "type": "expense", "category": "Fatura", "occurred_on": THIS_MONTH})
    client.post("/transactions", json={"amount": 2000, "type": "expense", "category": "Kira", "occurred_on": THIS_MONTH})

    response = client.get("/reports/summary")
    assert response.status_code == 200
    data = response.json()
    assert data["total_income"] == 8000.0
    assert data["total_expense"] == 4000.0
    assert data["net_savings"] == 4000.0
    assert data["savings_rate"] == 50.0
    assert data["transaction_count"] == 5
    assert data["income_count"] == 2
    assert data["expense_count"] == 3
    assert data["average_expense"] == 1333.33
    assert data["largest_expense"] == 2000.0
    assert data["top_expense_category"] == "Kira"


def test_report_summary_rejects_bad_month_format(client):
    response = client.get("/reports/summary", params={"month": "bad-month"})
    assert response.status_code == 400


def test_report_summary_scoped_to_owner(make_authed_client):
    alice = make_authed_client(email="alice_summary@example.com")
    bob = make_authed_client(email="bob_summary@example.com")

    alice.post("/transactions", json={"amount": 1000, "type": "income", "occurred_on": THIS_MONTH})
    bob.post("/transactions", json={"amount": 5000, "type": "income", "occurred_on": THIS_MONTH})

    res = alice.get("/reports/summary")
    assert res.status_code == 200
    assert res.json()["total_income"] == 1000.0



def test_daily_spending_requires_auth(anon_client):
    assert anon_client.get("/reports/daily-spending").status_code == 401


def test_daily_spending_rejects_bad_month_format(client):
    res = client.get("/reports/daily-spending", params={"month": "bad-month"})
    assert res.status_code == 400


def test_daily_spending_empty_month(client):
    res = client.get("/reports/daily-spending", params={"month": "2026-02"})
    assert res.status_code == 200
    data = res.json()
    assert data["month"] == "2026-02"
    assert data["days_in_month"] == 28
    assert data["total_income"] == 0.0
    assert data["total_expense"] == 0.0
    assert data["net_savings"] == 0.0
    assert data["average_daily_expense"] == 0.0
    assert data["peak_spending_day"] is None
    assert data["peak_spending_amount"] == 0.0
    assert len(data["daily_records"]) == 28
    assert all(r["income"] == 0 and r["expense"] == 0 and r["net"] == 0 for r in data["daily_records"])


def test_daily_spending_calculations_and_peak_day(client):
    target_month = "2026-05"
    # Income on May 1st: 10,000
    client.post("/transactions", json={"amount": 10000.0, "type": "income", "occurred_on": "2026-05-01"})
    # Expense on May 5th: 500
    client.post("/transactions", json={"amount": 500.0, "type": "expense", "occurred_on": "2026-05-05"})
    # Expenses on May 15th: 1200 + 800 = 2000 (peak day)
    client.post("/transactions", json={"amount": 1200.0, "type": "expense", "occurred_on": "2026-05-15"})
    client.post("/transactions", json={"amount": 800.0, "type": "expense", "occurred_on": "2026-05-15"})
    # Expense on May 20th: 300
    client.post("/transactions", json={"amount": 300.0, "type": "expense", "occurred_on": "2026-05-20"})

    res = client.get("/reports/daily-spending", params={"month": target_month})
    assert res.status_code == 200
    data = res.json()
    assert data["month"] == "2026-05"
    assert data["days_in_month"] == 31
    assert data["total_income"] == 10000.0
    assert data["total_expense"] == 2800.0
    assert data["net_savings"] == 7200.0
    assert data["average_daily_expense"] == round(2800.0 / 31, 2)
    assert data["peak_spending_day"] == "2026-05-15"
    assert data["peak_spending_amount"] == 2000.0

    day_15 = next(r for r in data["daily_records"] if r["day"] == 15)
    assert day_15["expense"] == 2000.0
    assert day_15["income"] == 0.0
    assert day_15["net"] == -2000.0

    day_1 = next(r for r in data["daily_records"] if r["day"] == 1)
    assert day_1["income"] == 10000.0
    assert day_1["net"] == 10000.0


def test_daily_spending_scoped_to_owner(make_authed_client):
    alice = make_authed_client(email="alice_daily@example.com")
    bob = make_authed_client(email="bob_daily@example.com")

    alice.post("/transactions", json={"amount": 300.0, "type": "expense", "occurred_on": "2026-06-10"})
    bob.post("/transactions", json={"amount": 900.0, "type": "expense", "occurred_on": "2026-06-10"})

    alice_res = alice.get("/reports/daily-spending", params={"month": "2026-06"}).json()
    bob_res = bob.get("/reports/daily-spending", params={"month": "2026-06"}).json()

    assert alice_res["total_expense"] == 300.0
    assert bob_res["total_expense"] == 900.0
