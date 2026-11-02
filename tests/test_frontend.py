def test_homepage_serves_clinic_demo(client):
    response = client.get("/")

    assert response.status_code == 200
    assert "CarePoint Clinic Demo" in response.text
    assert "/static/app.js" in response.text


def test_frontend_assets_are_served(client):
    response = client.get("/static/app.js")

    assert response.status_code == 200
    assert 'const API = "/api/v1";' in response.text
