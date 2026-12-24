"""API tests: every endpoint is called through FastAPI's test client."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_reports_ok():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_index_is_the_web_page_with_every_calculator():
    response = client.get("/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    for path in ("/bmi", "/energy", "/macros", "/simulate/error"):
        assert f'data-path="{path}"' in response.text


def test_the_font_of_the_page_is_served_but_not_counted():
    assert client.get("/static/fonts/ZalandoSans.woff2").status_code == 200
    assert "/static" not in client.get("/metrics").text


def test_bmi_of_a_normal_weight_adult():
    response = client.get("/bmi", params={"weight_kg": 70, "height_cm": 175})
    assert response.status_code == 200
    body = response.json()
    assert body["bmi"] == 22.9
    assert body["category"] == "normal"


def test_bmi_rejects_a_height_outside_the_supported_range():
    response = client.get("/bmi", params={"weight_kg": 70, "height_cm": 20})
    assert response.status_code == 422


def test_bmi_rejects_a_missing_parameter():
    response = client.get("/bmi", params={"weight_kg": 70})
    assert response.status_code == 422


def test_energy_for_a_moderately_active_man():
    response = client.get(
        "/energy",
        params={
            "sex": "male",
            "age": 25,
            "weight_kg": 70,
            "height_cm": 175,
            "activity": "moderate",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["resting_kcal"] == 1674  # 1673.75 rounded
    assert body["activity_factor"] == 1.75
    assert body["daily_kcal"] == 2929  # 1673.75 * 1.75 = 2929.06


def test_energy_rejects_an_unknown_activity_level():
    response = client.get(
        "/energy",
        params={
            "sex": "male",
            "age": 25,
            "weight_kg": 70,
            "height_cm": 175,
            "activity": "astronaut",
        },
    )
    assert response.status_code == 422


def test_macros_for_maintenance():
    response = client.get(
        "/macros", params={"target_kcal": 2500, "weight_kg": 70, "goal": "maintain"}
    )
    assert response.status_code == 200
    body = response.json()
    assert (body["protein_g"], body["fat_g"], body["carbohydrate_g"]) == (112, 83, 326)


def test_simulated_error_answers_500():
    response = client.get("/simulate/error")
    assert response.status_code == 500
    assert response.json() == {"detail": "Internal Server Error"}


def test_unknown_address_answers_404():
    response = client.get("/no-such-page")
    assert response.status_code == 404


def test_metrics_count_requests_by_route_and_status():
    client.get("/bmi", params={"weight_kg": 70, "height_cm": 175})
    client.get("/simulate/error")
    text = client.get("/metrics").text
    assert 'vitacalc_http_requests_total{method="GET",path="/bmi",status="200"}' in text
    assert (
        'vitacalc_http_requests_total{method="GET",path="/simulate/error",status="500"}'
        in text
    )
    assert "vitacalc_http_request_duration_seconds_bucket" in text
    # The scrape itself is not counted.
    assert 'path="/metrics"' not in text
