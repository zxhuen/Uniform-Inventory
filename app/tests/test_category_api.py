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
