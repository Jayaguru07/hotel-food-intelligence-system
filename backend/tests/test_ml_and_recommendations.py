from datetime import date, timedelta
import pandas as pd


def test_ml_no_future_leakage_training_prediction_and_recommendations(client):
    client.post(
        "/api/auth/register-admin",
        json={
            "username": "admin_ml",
            "email": "admin_ml@grandhorizon.com",
            "full_name": "ML Admin",
            "password": "AdminPassword123!",
        },
    )
    hdr = {"Authorization": f"Bearer {client.post('/api/auth/login', json={'identifier': 'admin_ml', 'password': 'AdminPassword123!'}).json()['access_token']}"}
    cats = client.get("/api/foods/categories", headers=hdr).json()
    cat_id = cats[0]["id"]

    pongal = client.post(
        "/api/foods",
        headers=hdr,
        json={
            "category_id": cat_id,
            "name": "Ven Pongal",
            "meal_period": "breakfast",
            "serving_unit": "portions",
            "selling_price": 60.00,
            "cost_per_portion": 20.00,
        },
    ).json()

    # Seed 45 days of historical data ending yesterday
    end_date = date.today() - timedelta(days=1)
    start_date = end_date - timedelta(days=44)
    for i in range(45):
        d = start_date + timedelta(days=i)
        is_we = d.weekday() >= 5
        sold = 85 if is_we else 45
        prep = 90 if is_we else 50
        client.post(
            "/api/records",
            headers=hdr,
            json={
                "business_date": d.isoformat(),
                "food_item_id": pongal["id"],
                "meal_period": "breakfast",
                "quantity_prepared": prep,
                "quantity_sold": sold,
                "edible_leftover": 3,
                "discarded_quantity": 2,
                "is_stockout": is_we,
                "stockout_time": "10:15:00" if is_we else None,
            },
        )

    # Also test causal feature builder directly: future rows must NOT alter features for earlier date
    from ml.features.engineer import build_single_target_feature_row

    df = pd.DataFrame(
        [
            {"business_date": "2026-01-01", "food_item_id": 1, "meal_period": "breakfast", "quantity_sold": 40, "selling_price": 60, "cost_per_portion": 20, "is_stockout": False, "is_holiday": False},
            {"business_date": "2026-01-02", "food_item_id": 1, "meal_period": "breakfast", "quantity_sold": 50, "selling_price": 60, "cost_per_portion": 20, "is_stockout": False, "is_holiday": False},
            {"business_date": "2026-01-10", "food_item_id": 1, "meal_period": "breakfast", "quantity_sold": 999, "selling_price": 60, "cost_per_portion": 20, "is_stockout": False, "is_holiday": False},
        ]
    )
    feat_jan03, stats_jan03 = build_single_target_feature_row(
        df,
        food_item_id=1,
        meal_period="breakfast",
        target_date=pd.Timestamp("2026-01-03"),
        selling_price=60,
        cost_per_portion=20,
    )
    assert stats_jan03["history_count"] == 2
    assert feat_jan03["item_historical_mean"] == 45.0  # 999 on Jan 10 strictly excluded!

    # Train hotel-specific ML model
    train_res = client.post("/api/ml/train", headers=hdr, json={"source": "hotel_specific"})
    assert train_res.status_code == 200
    assert train_res.json()["status"] == "completed"
    assert len(train_res.json()["candidate_models_json"]) >= 4

    # Generate tomorrow predictions
    pred_res = client.post("/api/ml/predict", headers=hdr, json={"horizon": "tomorrow"})
    assert pred_res.status_code == 200
    preds = pred_res.json()
    assert len(preds) == 1
    assert preds[0]["prediction_mode"] == "ml_hotel"
    assert preds[0]["predicted_demand"] > 0

    # Generate preparation recommendations & approve modified quantity
    rec_res = client.post("/api/recommendations/generate", headers=hdr, json={})
    assert rec_res.status_code == 200
    recs = rec_res.json()
    assert len(recs) == 1
    rec_id = recs[0]["id"]
    assert recs[0]["recommended_quantity"] >= 1

    approve = client.patch(
        f"/api/recommendations/{rec_id}/approve",
        headers=hdr,
        json={"approved_quantity": 75, "actual_prepared_quantity": 75},
    )
    assert approve.status_code == 200
    assert approve.json()["status"] == "modified"
    assert approve.json()["approved_quantity"] == 75.0

