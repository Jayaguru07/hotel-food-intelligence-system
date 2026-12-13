def test_reports_excel_and_pdf_export(client):
    client.post(
        "/api/auth/register-admin",
        json={
            "username": "admin_rep",
            "email": "admin_rep@grandhorizon.com",
            "full_name": "Report Admin",
            "password": "AdminPassword123!",
        },
    )
    hdr = {"Authorization": f"Bearer {client.post('/api/auth/login', json={'identifier': 'admin_rep', 'password': 'AdminPassword123!'}).json()['access_token']}"}

    for fmt, ctype in [
        ("excel", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
        ("pdf", "application/pdf"),
    ]:
        res = client.get("/api/reports/export", headers=hdr, params={"report_type": "daily_operational", "format": fmt})
        assert res.status_code == 200
        assert ctype in res.headers["content-type"]
        assert len(res.content) > 200

