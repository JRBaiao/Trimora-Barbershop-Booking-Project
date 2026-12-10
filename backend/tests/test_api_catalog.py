"""Service, barber and business-settings retrieval."""

import pytest

from .conftest import make_barber

pytestmark = pytest.mark.django_db


def test_services_list_returns_active_services_in_display_order(api_client, haircut, beard_trim, premium):
    premium.is_active = False
    premium.save()
    response = api_client.get("/api/v1/services/")
    assert response.status_code == 200
    body = response.json()
    assert [item["name"] for item in body] == ["Classic Haircut", "Beard Trim"]
    first = body[0]
    assert first == {
        "id": haircut.pk,
        "name": "Classic Haircut",
        "slug": "classic-haircut",
        "description": "A timeless cut.",
        "price": "25.00",
        "duration_minutes": 30,
        "image_url": None,
        "is_featured": True,
    }


def test_service_detail_and_inactive_service_is_not_found(api_client, haircut, premium):
    assert api_client.get(f"/api/v1/services/{haircut.pk}/").json()["name"] == "Classic Haircut"
    premium.is_active = False
    premium.save()
    response = api_client.get(f"/api/v1/services/{premium.pk}/")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_service_prices_come_from_the_database(api_client, haircut):
    haircut.price = "27.50"
    haircut.duration_minutes = 35
    haircut.save()
    body = api_client.get(f"/api/v1/services/{haircut.pk}/").json()
    assert body["price"] == "27.50"
    assert body["duration_minutes"] == 35


def test_barbers_list_includes_profile_services_and_working_days(api_client, barber, second_barber, haircut):
    response = api_client.get("/api/v1/barbers/")
    assert response.status_code == 200
    body = response.json()
    assert [item["full_name"] for item in body] == ["Marco Ferreira", "Liam De Smet"]
    marco = body[0]
    assert set(marco) == {
        "id", "full_name", "slug", "title", "bio", "photo_url", "years_experience",
        "specialties", "services", "working_days",
    }
    assert marco["specialties"] == ["Fades"]
    assert {service["name"] for service in marco["services"]} == {"Classic Haircut", "Beard Trim", "Premium Grooming"}
    assert marco["working_days"] == [0, 1, 2, 3, 4, 5]


def test_working_days_exclude_days_the_shop_is_closed(api_client, business, haircut):
    make_barber("Sunday Worker", [haircut], days=[5, 6])  # shop is closed on Sunday
    body = api_client.get("/api/v1/barbers/").json()
    assert body[0]["working_days"] == [5]


def test_barbers_can_be_filtered_by_service(api_client, barber, second_barber, beard_trim):
    body = api_client.get(f"/api/v1/barbers/?service={beard_trim.pk}").json()
    assert [item["full_name"] for item in body] == ["Marco Ferreira"]


def test_invalid_service_filter_is_rejected(api_client, barber):
    response = api_client.get("/api/v1/barbers/?service=abc")
    assert response.status_code == 400
    assert "service" in response.json()["error"]["fields"]


def test_inactive_barbers_are_hidden(api_client, barber, second_barber):
    second_barber.is_active = False
    second_barber.save()
    body = api_client.get("/api/v1/barbers/").json()
    assert [item["full_name"] for item in body] == ["Marco Ferreira"]
    assert api_client.get(f"/api/v1/barbers/{second_barber.pk}/").status_code == 404


def test_inactive_services_are_not_listed_for_a_barber(api_client, barber, premium):
    premium.is_active = False
    premium.save()
    body = api_client.get(f"/api/v1/barbers/{barber.pk}/").json()
    assert "Premium Grooming" not in {service["name"] for service in body["services"]}


@pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
def test_catalog_is_read_only(api_client, haircut, method):
    url = "/api/v1/services/" if method == "post" else f"/api/v1/services/{haircut.pk}/"
    response = getattr(api_client, method)(url, {"name": "Hacked", "price": "0.00"}, format="json")
    assert response.status_code == 405
    haircut.refresh_from_db()
    assert haircut.name == "Classic Haircut"


def test_business_settings_endpoint(api_client, business):
    response = api_client.get("/api/v1/business/settings/")
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Trimora"
    assert body["timezone"] == "Europe/Brussels"
    assert body["currency"] == "EUR"
    assert body["full_address"].endswith("Brussels, Belgium")
    assert len(body["opening_hours"]) == 7
    assert body["opening_hours"][0] == {
        "day_of_week": 0, "day_name": "Monday", "is_closed": False, "open_time": "09:00", "close_time": "19:00",
    }
    assert body["opening_hours"][6]["is_closed"] is True
    assert body["booking_window_days"] == 60


@pytest.mark.parametrize("url", ["/", "/api/v1/"])
def test_api_index_lists_public_endpoints(client, settings, url):
    settings.DEBUG = False
    response = client.get(url)
    assert response.status_code == 200
    data = response.json()
    assert data["endpoints"]["services"] == "http://testserver/api/v1/services/"
    assert data["endpoints"]["health"] == "http://testserver/api/health/"
    # The admin's path is secret in production: never advertised.
    assert "development" not in data
    assert "admin" not in response.content.decode()


def test_api_index_points_to_the_website_in_development(client, settings):
    settings.DEBUG = True
    data = client.get("/").json()
    assert data["development"]["website"] == "http://localhost:5173"
    assert data["development"]["admin"] == "http://testserver/admin/"
