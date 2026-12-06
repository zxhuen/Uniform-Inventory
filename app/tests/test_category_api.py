import pytest

from app.main import app
from app.models import User
from app.modules.auth.auth_services import get_current_user


@pytest.fixture(autouse=True)
def authenticate_category_requests(client):
    app.dependency_overrides[get_current_user] = lambda: User(
        email="categories@example.com",
        display_name="Categories Test User",
    )


def test_create_category_returns_created_category(client):
    response = client.post(
        "/categories/add-category",
        json={
            "name": "API test category",
            "description": "A category created by the API test.",
        },
    )

    assert response.status_code == 201
    data = response.json()
    assert isinstance(data["id"], int)
    assert data["name"] == "API test category"
    assert data["description"] == "A category created by the API test."


def test_create_category_returns_conflict_for_duplicate_name(client):
    payload = {
        "name": "Duplicate API test category",
        "description": "A category submitted by the API test.",
    }

    first_response = client.post("/categories/add-category", json=payload)
    duplicate_response = client.post("/categories/add-category", json=payload)

    assert first_response.status_code == 201
    assert duplicate_response.status_code == 409
    assert "already exists" in duplicate_response.json()["detail"]


def test_create_category_returns_validation_error_for_long_description(client):
    response = client.post(
        "/categories/add-category",
        json={
            "name": "Invalid API test category",
            "description": " ".join(["word"] * 101),
        },
    )

    assert response.status_code == 422


def test_list_categories_returns_category_responses(client):
    create_response = client.post(
        "/categories/add-category",
        json={
            "name": "Listed API test category",
            "description": "A category retrieved by the API test.",
        },
    )

    assert create_response.status_code == 201

    response = client.get("/categories")

    assert response.status_code == 200
    category = next(
        item for item in response.json() if item["name"] == "Listed API test category"
    )
    assert category == {
        "id": create_response.json()["id"],
        "name": "Listed API test category",
        "description": "A category retrieved by the API test.",
    }


def test_edit_category_updates_only_provided_fields(client):
    create_response = client.post(
        "/categories/add-category",
        json={
            "name": "Category before API edit",
            "description": "Original description.",
        },
    )
    category_id = create_response.json()["id"]

    response = client.put(
        f"/categories/edit-category/{category_id}",
        json={"name": "Category after API edit"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "id": category_id,
        "name": "Category after API edit",
        "description": "Original description.",
    }


def test_edit_category_can_clear_description(client):
    create_response = client.post(
        "/categories/add-category",
        json={
            "name": "Category with API description",
            "description": "Description to clear.",
        },
    )
    category_id = create_response.json()["id"]

    response = client.put(
        f"/categories/edit-category/{category_id}",
        json={"description": None},
    )

    assert response.status_code == 200
    assert response.json()["description"] is None


def test_edit_category_returns_not_found_for_unknown_id(client):
    response = client.put(
        "/categories/edit-category/999999",
        json={"name": "Missing category update"},
    )

    assert response.status_code == 404


def test_edit_category_rejects_empty_update(client):
    create_response = client.post(
        "/categories/add-category",
        json={
            "name": "Category for empty update",
            "description": "This update should be rejected.",
        },
    )

    response = client.put(
        f"/categories/edit-category/{create_response.json()['id']}",
        json={},
    )

    assert response.status_code == 422


def test_edit_category_rejects_whitespace_only_values(client):
    create_response = client.post(
        "/categories/add-category",
        json={
            "name": "Category for whitespace validation",
            "description": "Original description.",
        },
    )
    category_id = create_response.json()["id"]

    for update in ({"name": "   "}, {"description": "\t \n"}):
        response = client.put(
            f"/categories/edit-category/{category_id}",
            json=update,
        )
        assert response.status_code == 422


def test_edit_category_returns_conflict_for_duplicate_name(client):
    source_response = client.post(
        "/categories/add-category",
        json={
            "name": "Category to rename",
            "description": "Original description.",
        },
    )
    existing_response = client.post(
        "/categories/add-category",
        json={
            "name": "Existing category name",
            "description": "Existing description.",
        },
    )

    response = client.put(
        f"/categories/edit-category/{source_response.json()['id']}",
        json={"name": "Existing category name"},
    )

    assert existing_response.status_code == 201
    assert response.status_code == 409


def test_delete_category_deactivates_and_hides_category(client):
    create_response = client.post(
        "/categories/add-category",
        json={
            "name": "Category to deactivate",
            "description": "This category will be deactivated.",
        },
    )
    category_id = create_response.json()["id"]

    response = client.delete(f"/categories/delete-category/{category_id}")

    assert response.status_code == 200
    assert response.json() == {"detail": "Category deactivated successfully."}
    assert all(
        item["id"] != category_id
        for item in client.get("/categories").json()
    )


def test_delete_inactive_category_succeeds_idempotently(client):
    create_response = client.post(
        "/categories/add-category",
        json={
            "name": "Already inactive category",
            "description": "This category is deactivated twice.",
        },
    )
    category_id = create_response.json()["id"]

    first_response = client.delete(
        f"/categories/delete-category/{category_id}"
    )
    second_response = client.delete(
        f"/categories/delete-category/{category_id}"
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 200
    assert second_response.json() == first_response.json()


def test_delete_category_returns_not_found_for_unknown_id(client):
    response = client.delete("/categories/delete-category/999999")

    assert response.status_code == 404
