from uuid import uuid4

import pytest

from app.main import app
from app.models import User
from app.modules.auth.auth_services import get_current_user


@pytest.fixture(autouse=True)
def authenticate_size_requests(client):
    app.dependency_overrides[get_current_user] = lambda: User(
        email="sizes@example.com",
        display_name="Sizes Test User",
    )


def _unique_size_name() -> str:
    return f"S{uuid4().hex[:8]}"


def test_create_and_read_size(client):
    name = _unique_size_name()
    create_response = client.post("/sizes/add-size", json={"name": name})

    assert create_response.status_code == 201
    size = create_response.json()
    assert size["name"] == name
    assert size["is_active"] is True

    read_response = client.get(f"/sizes/get-size/{size['id']}")

    assert read_response.status_code == 200
    assert read_response.json() == size


def test_create_size_rejects_duplicate_name(client):
    name = _unique_size_name()
    first_response = client.post("/sizes/add-size", json={"name": name})
    duplicate_response = client.post("/sizes/add-size", json={"name": name})

    assert first_response.status_code == 201
    assert duplicate_response.status_code == 409


@pytest.mark.parametrize("name", ["", "   ", "12345678901"])
def test_create_size_rejects_blank_or_oversized_name(client, name):
    response = client.post("/sizes/add-size", json={"name": name})

    assert response.status_code == 422


def test_list_sizes_returns_only_active_sizes(client):
    name = _unique_size_name()
    create_response = client.post("/sizes/add-size", json={"name": name})
    assert create_response.status_code == 201
    size_id = create_response.json()["id"]

    response = client.get("/sizes")

    assert response.status_code == 200
    listed_size = next(item for item in response.json() if item["id"] == size_id)
    assert listed_size["is_active"] is True

    deactivate_response = client.delete(f"/sizes/delete-size/{size_id}")
    assert deactivate_response.status_code == 200

    response_after_deactivation = client.get("/sizes")
    assert all(
        item["id"] != size_id
        for item in response_after_deactivation.json()
    )


def test_update_size_changes_name(client):
    create_response = client.post(
        "/sizes/add-size",
        json={"name": _unique_size_name()},
    )
    size_id = create_response.json()["id"]
    new_name = _unique_size_name()

    response = client.put(
        f"/sizes/edit-size/{size_id}",
        json={"name": new_name},
    )

    assert response.status_code == 200
    assert response.json()["name"] == new_name
    assert response.json()["id"] == size_id


def test_update_size_rejects_empty_update(client):
    create_response = client.post(
        "/sizes/add-size",
        json={"name": _unique_size_name()},
    )

    response = client.put(
        f"/sizes/edit-size/{create_response.json()['id']}",
        json={},
    )

    assert response.status_code == 422


def test_update_size_rejects_duplicate_name(client):
    first_name = _unique_size_name()
    second_name = _unique_size_name()
    first_response = client.post("/sizes/add-size", json={"name": first_name})
    second_response = client.post("/sizes/add-size", json={"name": second_name})

    response = client.put(
        f"/sizes/edit-size/{first_response.json()['id']}",
        json={"name": second_name},
    )

    assert second_response.status_code == 201
    assert response.status_code == 409


def test_delete_size_deactivates_and_is_idempotent(client):
    create_response = client.post(
        "/sizes/add-size",
        json={"name": _unique_size_name()},
    )
    size_id = create_response.json()["id"]

    first_response = client.delete(f"/sizes/delete-size/{size_id}")
    second_response = client.delete(f"/sizes/delete-size/{size_id}")

    assert first_response.status_code == 200
    assert first_response.json() == {"detail": "Size deactivated successfully."}
    assert second_response.status_code == 200
    assert client.get(f"/sizes/get-size/{size_id}").status_code == 404


def test_read_unknown_size_returns_not_found(client):
    response = client.get("/sizes/get-size/999999")

    assert response.status_code == 404
