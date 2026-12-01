"""Comprehensive automated tests for Phase 9: User Authentication, Account Management, and Data Isolation."""
import pytest
from datetime import datetime, timezone
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.main import app
from backend.api.deps import get_db
from database.session import Base
from database import crud
from backend.core.security import (
    hash_password, verify_password, create_access_token, decode_access_token
)

# Test in-memory SQLite database for authentication and isolation tests
test_engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(autouse=True)
def setup_auth_db():
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


# -----------------------------------------------------------------------------
# 1. Password Hashing & Token Unit Tests
# -----------------------------------------------------------------------------

def test_bcrypt_password_hashing():
    pw = "SuperSecure123!"
    hashed = hash_password(pw)
    assert hashed != pw
    assert hashed.startswith("$2b$")
    assert verify_password(pw, hashed) is True
    assert verify_password("WrongPassword!", hashed) is False


def test_jwt_token_creation_and_tampering():
    data = {"sub": "user-uuid-1", "email": "test@example.com", "username": "tester"}
    token = create_access_token(data)
    assert isinstance(token, str)
    assert len(token.split(".")) == 3

    claims = decode_access_token(token)
    assert claims is not None
    assert claims["sub"] == "user-uuid-1"
    assert claims["email"] == "test@example.com"

    # Tampered signature should be rejected
    tampered = token + "xyz"
    assert decode_access_token(tampered) is None


# -----------------------------------------------------------------------------
# 2. Registration API Tests
# -----------------------------------------------------------------------------

def test_user_registration_success():
    payload = {
        "full_name": "Alice Green",
        "email": "alice@example.com",
        "username": "alice_g",
        "password": "Password123!",
        "confirm_password": "Password123!",
        "terms_accepted": True,
    }
    response = client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == "alice@example.com"
    assert data["user"]["username"] == "alice_g"
    assert data["user"]["full_name"] == "Alice Green"
    # Never return password hash in response
    assert "password" not in data["user"]
    assert "hashed_password" not in data["user"]


def test_user_registration_duplicate_email():
    payload = {
        "full_name": "Bob Blue",
        "email": "bob@example.com",
        "username": "bob_b",
        "password": "Password123!",
        "confirm_password": "Password123!",
        "terms_accepted": True,
    }
    res1 = client.post("/api/v1/auth/register", json=payload)
    assert res1.status_code == 201

    payload_dup = dict(payload)
    payload_dup["username"] = "bob_other"
    res2 = client.post("/api/v1/auth/register", json=payload_dup)
    assert res2.status_code == 400
    assert "already exists" in res2.json()["detail"]


def test_user_registration_duplicate_username():
    payload = {
        "full_name": "Charlie Brown",
        "email": "charlie@example.com",
        "username": "charlie_b",
        "password": "Password123!",
        "confirm_password": "Password123!",
        "terms_accepted": True,
    }
    res1 = client.post("/api/v1/auth/register", json=payload)
    assert res1.status_code == 201

    payload_dup = dict(payload)
    payload_dup["email"] = "charlie_other@example.com"
    res2 = client.post("/api/v1/auth/register", json=payload_dup)
    assert res2.status_code == 400
    assert "username is already taken" in res2.json()["detail"].lower()


def test_user_registration_password_mismatch():
    payload = {
        "full_name": "Diana Prince",
        "email": "diana@example.com",
        "username": "diana_p",
        "password": "Password123!",
        "confirm_password": "DifferentPassword123!",
        "terms_accepted": True,
    }
    res = client.post("/api/v1/auth/register", json=payload)
    assert res.status_code == 422


def test_user_registration_unaccepted_terms():
    payload = {
        "full_name": "Evan Wright",
        "email": "evan@example.com",
        "username": "evan_w",
        "password": "Password123!",
        "confirm_password": "Password123!",
        "terms_accepted": False,
    }
    res = client.post("/api/v1/auth/register", json=payload)
    assert res.status_code == 422


# -----------------------------------------------------------------------------
# 3. Login & Profile API Tests
# -----------------------------------------------------------------------------

def test_login_success_with_email_and_username():
    reg_payload = {
        "full_name": "Fiona Gallagher",
        "email": "fiona@example.com",
        "username": "fiona_g",
        "password": "SecurePassword123!",
        "confirm_password": "SecurePassword123!",
        "terms_accepted": True,
    }
    client.post("/api/v1/auth/register", json=reg_payload)

    # Login with email
    res_email = client.post("/api/v1/auth/login", json={"identifier": "fiona@example.com", "password": "SecurePassword123!"})
    assert res_email.status_code == 200
    assert "access_token" in res_email.json()

    # Login with username
    res_user = client.post("/api/v1/auth/login", json={"identifier": "fiona_g", "password": "SecurePassword123!"})
    assert res_user.status_code == 200
    assert "access_token" in res_user.json()


def test_login_invalid_password_returns_401():
    reg_payload = {
        "full_name": "George Clark",
        "email": "george@example.com",
        "username": "george_c",
        "password": "SecurePassword123!",
        "confirm_password": "SecurePassword123!",
        "terms_accepted": True,
    }
    client.post("/api/v1/auth/register", json=reg_payload)

    res = client.post("/api/v1/auth/login", json={"identifier": "george@example.com", "password": "WrongPassword999!"})
    assert res.status_code == 401
    assert "Invalid email/username or password" in res.json()["detail"]


def test_get_current_user_profile():
    reg_payload = {
        "full_name": "Hannah Abbott",
        "email": "hannah@example.com",
        "username": "hannah_a",
        "password": "SecurePassword123!",
        "confirm_password": "SecurePassword123!",
        "terms_accepted": True,
    }
    reg = client.post("/api/v1/auth/register", json=reg_payload)
    token = reg.json()["access_token"]

    # Call /api/v1/auth/me with bearer token
    res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    profile = res.json()
    assert profile["email"] == "hannah@example.com"
    assert profile["username"] == "hannah_a"

    # Call without token returns 401
    res_unauth = client.get("/api/v1/auth/me")
    assert res_unauth.status_code == 401


def test_logout_endpoint():
    reg_payload = {
        "full_name": "Ian Malcolm",
        "email": "ian@example.com",
        "username": "ian_m",
        "password": "SecurePassword123!",
        "confirm_password": "SecurePassword123!",
        "terms_accepted": True,
    }
    reg = client.post("/api/v1/auth/register", json=reg_payload)
    token = reg.json()["access_token"]

    res = client.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert "Logged out" in res.json()["message"]


# -----------------------------------------------------------------------------
# 4. Password Reset & Change API Tests
# -----------------------------------------------------------------------------

def test_forgot_and_reset_password_flow():
    reg_payload = {
        "full_name": "Julia Roberts",
        "email": "julia@example.com",
        "username": "julia_r",
        "password": "OldPassword123!",
        "confirm_password": "OldPassword123!",
        "terms_accepted": True,
    }
    client.post("/api/v1/auth/register", json=reg_payload)

    # Request reset token
    forgot_res = client.post("/api/v1/auth/forgot-password", json={"email": "julia@example.com"})
    assert forgot_res.status_code == 200
    reset_token = forgot_res.json()["reset_token"]
    assert reset_token is not None

    # Reset password using token
    reset_res = client.post("/api/v1/auth/reset-password", json={
        "token": reset_token,
        "new_password": "BrandNewPassword123!",
        "confirm_password": "BrandNewPassword123!",
    })
    assert reset_res.status_code == 200
    assert "successfully reset" in reset_res.json()["message"]

    # Verify old password fails
    old_login = client.post("/api/v1/auth/login", json={"identifier": "julia@example.com", "password": "OldPassword123!"})
    assert old_login.status_code == 401

    # Verify new password succeeds
    new_login = client.post("/api/v1/auth/login", json={"identifier": "julia@example.com", "password": "BrandNewPassword123!"})
    assert new_login.status_code == 200


def test_change_password_endpoint():
    reg_payload = {
        "full_name": "Kevin Bacon",
        "email": "kevin@example.com",
        "username": "kevin_b",
        "password": "Password123!",
        "confirm_password": "Password123!",
        "terms_accepted": True,
    }
    reg = client.post("/api/v1/auth/register", json=reg_payload)
    token = reg.json()["access_token"]

    # Incorrect current password fails
    bad_res = client.post("/api/v1/auth/change-password", json={
        "current_password": "WrongPassword123!",
        "new_password": "NewPassword123!",
        "confirm_password": "NewPassword123!",
    }, headers={"Authorization": f"Bearer {token}"})
    assert bad_res.status_code == 400

    # Correct change succeeds
    good_res = client.post("/api/v1/auth/change-password", json={
        "current_password": "Password123!",
        "new_password": "NewPassword123!",
        "confirm_password": "NewPassword123!",
    }, headers={"Authorization": f"Bearer {token}"})
    assert good_res.status_code == 200


# -----------------------------------------------------------------------------
# 5. User Data Isolation Tests
# -----------------------------------------------------------------------------

def test_user_data_isolation_events_and_plans():
    """Verify that User A and User B cannot view, modify, or delete each other's events."""
    # Register User A
    user_a_res = client.post("/api/v1/auth/register", json={
        "full_name": "User Alpha", "email": "alpha@example.com", "username": "user_alpha",
        "password": "Password123!", "confirm_password": "Password123!", "terms_accepted": True,
    })
    token_a = user_a_res.json()["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    # Register User B
    user_b_res = client.post("/api/v1/auth/register", json={
        "full_name": "User Beta", "email": "beta@example.com", "username": "user_beta",
        "password": "Password123!", "confirm_password": "Password123!", "terms_accepted": True,
    })
    token_b = user_b_res.json()["access_token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # User A creates an event
    event_payload = {
        "name": "Alpha Secret Gala",
        "type": "Corporate event",
        "location": "Mumbai",
        "date": "2030-10-10",
        "guests": 100,
        "budget": 300000.0,
        "currency": "₹",
    }
    create_res = client.post("/api/events", json=event_payload, headers=headers_a)
    assert create_res.status_code == 201
    event_id = create_res.json()["id"]

    # 1. User A lists events -> sees their event
    list_a = client.get("/api/events", headers=headers_a).json()
    assert list_a["total"] == 1
    assert list_a["events"][0]["name"] == "Alpha Secret Gala"

    # 2. User B lists events -> sees ZERO events (Data Isolation!)
    list_b = client.get("/api/events", headers=headers_b).json()
    assert list_b["total"] == 0
    assert len(list_b["events"]) == 0

    # 3. User B tries to get User A's event by ID -> 403 Forbidden
    get_res = client.get(f"/api/events/{event_id}", headers=headers_b)
    assert get_res.status_code == 403
    assert "Access denied" in get_res.json()["detail"]

    # 4. User B tries to update User A's event -> 403 Forbidden
    update_res = client.put(f"/api/events/{event_id}", json={"name": "Hacked Event"}, headers=headers_b)
    assert update_res.status_code == 403

    # 5. User B tries to delete User A's event -> 403 Forbidden
    del_res = client.delete(f"/api/events/{event_id}", headers=headers_b)
    assert del_res.status_code == 403

    # 6. User A successfully updates and deletes their own event
    update_ok = client.put(f"/api/events/{event_id}", json={"name": "Alpha Gala Renamed"}, headers=headers_a)
    assert update_ok.status_code == 200
    assert update_ok.json()["name"] == "Alpha Gala Renamed"

    del_ok = client.delete(f"/api/events/{event_id}", headers=headers_a)
    assert del_ok.status_code == 200
    assert client.get(f"/api/events/{event_id}", headers=headers_a).status_code == 404
