from datetime import date, timedelta


def test_analytics_financials_weekend_and_wastage(client):
    client.post(
        "/api/auth/register-admin",
        json={
            "username": "admin_ana",
            "email": "admin_ana@grandhorizon.com",
            "full_name": "Analytics Admin",
            "password": "AdminPassword123!",
        },
    )
    hdr = {"Authorization": f"Bearer {client.post('/api/auth/login', json={'identifier': 'admin_ana', 'password': 'AdminPassword123!'}).json()['access_token']}"}
    cats = client.get("/api/foods/categories", headers=hdr).json()
    cat_id = cats[0]["id"]

    dosa = client.post(
        "/api/foods",
        headers=hdr,
        json={
            "category_id": cat_id,
            "name": "Masala Dosa",
            "meal_period": "breakfast",
            "serving_unit": "portions",
            "selling_price": 80.00,
            "cost_per_portion": 25.00,
        },
    ).json()

    # Seed 14 consecutive days: Mon-Fri sold=60 (prep=70, disc=10), Sat-Sun sold=110 (prep=120, disc=5)
    start = date(2026, 11, 2)  # Monday
    for i in range(14):
        d = start + timedelta(days=i)
        is_we = d.weekday() >= 5
        prep = 120 if is_we else 70
        sold = 110 if is_we else 60
        disc = 5 if is_we else 10
        left = prep - sold - disc
        res = client.post(
            "/api/records",
            headers=hdr,
            json={
                "business_date": d.isoformat(),
                "food_item_id": dosa["id"],
                "meal_period": "breakfast",
                "quantity_prepared": prep,
                "quantity_sold": sold,
                "edible_leftover": left,
                "discarded_quantity": disc,
            },
        )
        assert res.status_code == 201

    # Daily analytics financial check:
    # Weekdays: 10 days * 60 sold = 600, prep=700, disc=100
    # Weekends: 4 days * 110 sold = 440, prep=480, disc=20
    # Totals: sold=1040, prep=1180, disc=120
    # Revenue = 1040 * 80 = 83200; Prep Cost = 1180 * 25 = 29500; Wastage Cost = 120 * 25 = 3000; Gross Contrib = 53700
    daily = client.get(
        "/api/analytics/daily",
        headers=hdr,
        params={"date_from": "2026-11-02", "date_to": "2026-11-15"},
    ).json()
    assert daily["total_sold"] == 1040.0
    assert daily["total_prepared"] == 1180.0
    assert daily["total_discarded"] == 120.0
    assert daily["sales_revenue"] == 83200.0
    assert daily["prep_cost"] == 29500.0
    assert daily["wastage_cost"] == 3000.0
    assert daily["gross_contribution"] == 53700.0

    # Weekend analytics check
    weekend = client.get(
        "/api/analytics/weekend",
        headers=hdr,
        params={"date_from": "2026-11-02", "date_to": "2026-11-15"},
    ).json()
    item = weekend["items"][0]
    assert item["weekday_avg"] == 60.0
    assert item["weekend_avg"] == 110.0
    assert item["pct_change"] > 80.0

    # Wastage analytics check
    wastage = client.get(
        "/api/analytics/wastage",
        headers=hdr,
        params={"date_from": "2026-11-02", "date_to": "2026-11-15"},
    ).json()
    assert wastage["total_wastage_cost"] == 3000.0
    assert len(wastage["insights"]) >= 1

    # Yearly analytics does NOT fabricate prior-year data
    yearly = client.get("/api/analytics/yearly", headers=hdr, params={"year": 2026}).json()
    assert yearly["yoy_comparison"] is None

