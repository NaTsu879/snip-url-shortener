import pytest
from django.contrib.auth import get_user_model

pytestmark = pytest.mark.django_db


def test_signup_creates_user_and_logs_in(client):
    res = client.post(
        "/signup/", {"email": "New@Example.com", "password1": "Very-Secret-42", "password2": "Very-Secret-42"}
    )
    assert res.status_code == 302
    assert res["Location"] == "/dashboard/"
    user = get_user_model().objects.get()
    assert user.username == user.email == "new@example.com"
    assert client.get("/dashboard/").status_code == 200


def test_signup_rejects_duplicate_email(client):
    get_user_model().objects.create_user(username="taken@example.com", email="taken@example.com", password="x")
    res = client.post(
        "/signup/", {"email": "TAKEN@example.com", "password1": "Very-Secret-42", "password2": "Very-Secret-42"}
    )
    assert res.status_code == 200
    assert b"already exists" in res.content


def test_login_with_email_and_logout(client):
    get_user_model().objects.create_user(username="me@example.com", email="me@example.com", password="Pass-1234!")
    res = client.post("/login/", {"username": "Me@Example.com", "password": "Pass-1234!"})
    assert res.status_code == 302
    assert res["Location"] == "/dashboard/"
    res = client.post("/logout/")
    assert res.status_code == 302
    assert client.get("/dashboard/").status_code == 302
