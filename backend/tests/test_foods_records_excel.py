from io import BytesIO
import openpyxl


def _auth_header(client, identifier, password):
    r = client.post("/api/auth/login", json={"identifier": identifier, "password": password})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_food_crud_daily_records_validation_and_excel_import(client):
    # Setup admin + staff
    client.post(
        "/api/auth/register-admin",
        json={
            "username": "admin_ops",
            "email": "admin_ops@grandhorizon.com",
            "full_name": "Ops Admin",
            "password": "AdminPassword123!",
        },
    )
    admin_hdr = _auth_header(client, "admin_ops", "AdminPassword123!")

    client.post(
        "/api/staff",
        headers=admin_hdr,
        json={
            "username": "staff_ops",
            "email": "staff_ops@grandhorizon.com",
            "full_name": "Ops Staff",
            "password": "StaffPassword123!",
            "can_import_excel": True,
            "can_edit_own_records": True,
        },
    )
    staff_hdr = _auth_header(client, "staff_ops", "StaffPassword123!")

    # Create food items
    cats = client.get("/api/foods/categories", headers=admin_hdr).json()
    breakfast_cat = next(c["id"] for c in cats if c["name"] == "Breakfast")

    f1 = client.post(
        "/api/foods",
        headers=admin_hdr,
        json={
            "category_id": breakfast_cat,
            "name": "Idly",
            "meal_period": "breakfast",
            "serving_unit": "portions",
            "selling_price": 45.00,
            "cost_per_portion": 15.00,
        },
    )
    assert f1.status_code == 201
    idly_id = f1.json()["id"]

    # Staff food listing omits cost_per_portion
    staff_foods = client.get("/api/foods", headers=staff_hdr).json()["items"]
    assert staff_foods[0]["cost_per_portion"] is None

    # Quantity validation: sold > available must fail (422)
    bad_rec = client.post(
        "/api/records",
        headers=staff_hdr,
        json={
            "business_date": "2026-12-01",
            "food_item_id": idly_id,
            "meal_period": "breakfast",
            "quantity_prepared": 50,
            "quantity_sold": 60,
        },
    )
    assert bad_rec.status_code == 422

    # Valid daily record by staff (with edible leftover != discarded)
    ok_rec = client.post(
        "/api/records",
        headers=staff_hdr,
        json={
            "business_date": "2026-12-01",
            "food_item_id": idly_id,
            "meal_period": "breakfast",
            "quantity_prepared": 100,
            "quantity_sold": 85,
            "edible_leftover": 10,
            "discarded_quantity": 5,
            "is_stockout": False,
        },
    )
    assert ok_rec.status_code == 201
    assert float(ok_rec.json()["wastage_percentage"]) == 5.0
    assert ok_rec.json()["sales_revenue"] is None  # Staff cannot see financial revenue

    # Duplicate date+food+meal must be rejected (409)
    dup_rec = client.post(
        "/api/records",
        headers=staff_hdr,
        json={
            "business_date": "2026-12-01",
            "food_item_id": idly_id,
            "meal_period": "breakfast",
            "quantity_prepared": 50,
            "quantity_sold": 40,
        },
    )
    assert dup_rec.status_code == 409

    # Excel template download
    tpl = client.get("/api/import/template", headers=staff_hdr)
    assert tpl.status_code == 200

    # Excel upload with one valid row and one invalid row (sold > prepared)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["business_date", "food_item_id", "meal_period", "quantity_prepared", "quantity_sold", "edible_leftover", "discarded_quantity", "is_stockout"])
    ws.append(["2026-12-02", idly_id, "breakfast", 100, 90, 6, 4, "FALSE"])
    ws.append(["2026-12-03", idly_id, "breakfast", 50, 75, 0, 0, "FALSE"])  # invalid
    buf = BytesIO()
    wb.save(buf)

    # Dry run shows 1 valid, 1 rejected
    preview = client.post(
        "/api/import/excel?dry_run=true",
        headers=staff_hdr,
        files={"file": ("test.xlsx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert preview.status_code == 200
    assert preview.json()["valid_rows"] == 1
    assert preview.json()["rejected_rows"] == 1

    # Commit with invalid row must fail transactionally (status='failed', 0 committed)
    commit_bad = client.post(
        "/api/import/excel?dry_run=false",
        headers=staff_hdr,
        files={"file": ("test.xlsx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert commit_bad.status_code == 200
    assert commit_bad.json()["status"] == "failed"

    # Valid Excel file commits cleanly
    wb2 = openpyxl.Workbook()
    ws2 = wb2.active
    ws2.append(["business_date", "food_item_id", "meal_period", "quantity_prepared", "quantity_sold", "edible_leftover", "discarded_quantity", "is_stockout"])
    ws2.append(["2026-12-02", idly_id, "breakfast", 100, 90, 6, 4, "FALSE"])
    buf2 = BytesIO()
    wb2.save(buf2)

    commit_ok = client.post(
        "/api/import/excel?dry_run=false",
        headers=staff_hdr,
        files={"file": ("valid.xlsx", buf2.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert commit_ok.status_code == 200
    assert commit_ok.json()["status"] == "committed"
    assert commit_ok.json()["valid_rows"] == 1

