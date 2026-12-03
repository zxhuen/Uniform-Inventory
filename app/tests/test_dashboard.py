from app.main import app
from app.models import User
from app.modules.auth.auth_services import get_current_user


def test_load_dashboard_returns_current_user_profile(client):
    user = User(
        email="student@example.com",
        display_name="Student User",
        avatar_url="https://example.com/avatar.png",
    )

    app.dependency_overrides[get_current_user] = lambda: user

    response = client.get("/dashboard/load-dashboard")

    assert response.status_code == 200
    assert response.json() == {
        "email": "student@example.com",
        "display_name": "Student User",
        "avatar_url": "https://example.com/avatar.png",
    }
