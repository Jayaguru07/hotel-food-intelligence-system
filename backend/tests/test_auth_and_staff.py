def test_admin_setup_login_and_staff_rbac(client):
    # 1. Before initial setup, admin_exists is False
    res = client.get("/api/auth/setup-status")
    assert res.status_code == 200
    assert res.json()["admin_exists"] is False

    # 2. Register initial admin
    res = client.post(
        "/api/auth/register-admin",
        json={
            "username": "hoteladmin",
            "email": "admin@grandhorizon.com",
            "full_name": "Hotel Manager",
            "password": "AdminPassword123!",
            "hotel_name": "Grand Horizon Hotel",
        },
    )
    assert res.status_code == 201
    admin_token = res.json()["access_token"]
    assert res.json()["user"]["role"] == "admin"

    # 3. Public admin registration must now be blocked
    res2 = client.post(
        "/api/auth/register-admin",
        json={
            "username": "attacker",
            "email": "attacker@grandhorizon.com",
            "full_name": "Attacker",
            "password": "Password123!",
        },
    )
    assert res2.status_code == 403

    # 4. Admin creates a staff user
    res_staff = client.post(
        "/api/staff",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "username": "kitchenstaff1",
            "email": "staff1@grandhorizon.com",
            "full_name": "Ravi Kumar",
            "password": "StaffPassword123!",
            "can_import_excel": False,
            "can_edit_own_records": True,
        },
    )
    assert res_staff.status_code == 201
    staff_id = res_staff.json()["id"]

    # 5. Staff logs in securely
    res_login = client.post(
        "/api/auth/login",
        json={"identifier": "kitchenstaff1", "password": "StaffPassword123!"},
    )
    assert res_login.status_code == 200
    staff_token = res_login.json()["access_token"]
    assert res_login.json()["user"]["role"] == "staff"

    # 6. Staff MUST NOT access admin-only APIs
    assert client.get("/api/staff", headers={"Authorization": f"Bearer {staff_token}"}).status_code == 403
    assert client.get("/api/analytics/daily", headers={"Authorization": f"Bearer {staff_token}"}).status_code == 403
    assert client.get("/api/analytics/wastage", headers={"Authorization": f"Bearer {staff_token}"}).status_code == 403
    assert client.post("/api/ml/train", json={"source": "hotel_specific"}, headers={"Authorization": f"Bearer {staff_token}"}).status_code == 403
    assert client.post("/api/recommendations/generate", json={}, headers={"Authorization": f"Bearer {staff_token}"}).status_code == 403
    assert client.put("/api/settings", json={"hotel_name": "Hacked"}, headers={"Authorization": f"Bearer {staff_token}"}).status_code == 403
    assert client.get("/api/settings/audit-logs", headers={"Authorization": f"Bearer {staff_token}"}).status_code == 403
    assert client.post("/api/import/excel", headers={"Authorization": f"Bearer {staff_token}"}).status_code == 403

    # 7. Deactivated staff cannot log in
    client.patch(
        f"/api/staff/{staff_id}/status",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"is_active": False},
    )
    assert client.post("/api/auth/login", json={"identifier": "kitchenstaff1", "password": "StaffPassword123!"}).status_code == 403

    # Re-activate staff for subsequent tests
    client.patch(
        f"/api/staff/{staff_id}/status",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"is_active": True},
    )

