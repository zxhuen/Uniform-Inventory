import pytest

from app.main import app
from app.models import User
from app.modules.auth.auth_services import get_current_user


@pytest.fixture(autouse=True)
def authenticate_course_requests(client):
    app.dependency_overrides[get_current_user] = lambda: User(
        email="courses@example.com",
        display_name="Courses Test User",
    )


def _create_course(client, code: str, name: str):
    return client.post(
        "/courses/add-course",
        json={"code": code, "name": name},
    )


def test_create_and_read_course(client):
    create_response = _create_course(
        client,
        "COURSE-API-001",
        "Course API Test",
    )

    assert create_response.status_code == 201
    course = create_response.json()
    assert course["code"] == "COURSE-API-001"
    assert course["name"] == "Course API Test"
    assert course["is_active"] is True

    read_response = client.get(f"/courses/get-course/{course['id']}")

    assert read_response.status_code == 200
    assert read_response.json() == course


def test_create_course_rejects_duplicate_code(client):
    first_response = _create_course(client, "COURSE-DUP-001", "First course")
    duplicate_response = _create_course(client, "COURSE-DUP-001", "Second course")

    assert first_response.status_code == 201
    assert duplicate_response.status_code == 409


def test_course_list_contains_active_courses(client):
    create_response = _create_course(
        client,
        "COURSE-LIST-001",
        "Course List Test",
    )
    assert create_response.status_code == 201

    response = client.get("/courses")

    assert response.status_code == 200
    assert any(item["id"] == create_response.json()["id"] for item in response.json())


def test_update_course_changes_provided_fields(client):
    create_response = _create_course(
        client,
        "COURSE-UPDATE-001",
        "Course Before Update",
    )
    course_id = create_response.json()["id"]

    response = client.put(
        f"/courses/edit-course/{course_id}",
        json={"name": "Course After Update"},
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Course After Update"
    assert response.json()["code"] == "COURSE-UPDATE-001"


def test_update_course_rejects_empty_update(client):
    create_response = _create_course(
        client,
        "COURSE-EMPTY-001",
        "Course Empty Update",
    )

    response = client.put(
        f"/courses/edit-course/{create_response.json()['id']}",
        json={},
    )

    assert response.status_code == 422


def test_delete_course_deactivates_and_hides_course(client):
    create_response = _create_course(
        client,
        "COURSE-DELETE-001",
        "Course To Deactivate",
    )
    course_id = create_response.json()["id"]

    response = client.delete(f"/courses/delete-course/{course_id}")

    assert response.status_code == 200
    assert response.json() == {"detail": "Course deactivated successfully."}
    assert all(item["id"] != course_id for item in client.get("/courses").json())
    assert client.get(f"/courses/get-course/{course_id}").status_code == 404


def test_delete_inactive_course_is_idempotent(client):
    create_response = _create_course(
        client,
        "COURSE-IDEMPOTENT-001",
        "Course Deleted Twice",
    )
    course_id = create_response.json()["id"]

    first_response = client.delete(f"/courses/delete-course/{course_id}")
    second_response = client.delete(f"/courses/delete-course/{course_id}")

    assert first_response.status_code == 200
    assert second_response.status_code == 200
    assert second_response.json() == first_response.json()
