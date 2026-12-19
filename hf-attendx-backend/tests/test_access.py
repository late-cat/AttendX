"""Who may reach what.

Runs without Firebase, TensorFlow or a camera: the face models and Firebase's
sign-in service are replaced by small stand-ins.

    pip install fastapi httpx pytest slowapi pydantic-settings python-multipart firebase-admin
    pytest tests
"""

import os
import sys
import types
from types import SimpleNamespace

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

# The face models are heavy and not what is tested here.
for name, members in {
    "vision.recognizer": ["recognize_face", "reload_embeddings"],
    "vision.embedding_utils": ["generate_embeddings_for_person"],
    "vision.liveness": ["assess_blink"],
}.items():
    module = types.ModuleType(name)
    for member in members:
        setattr(module, member, lambda *a, **k: None)
    sys.modules[name] = module

from fastapi.routing import APIRoute  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from firebase_admin import auth  # noqa: E402

import app as backend  # noqa: E402
import core.security as security  # noqa: E402
import services.accounts as accounts  # noqa: E402
from core.config import settings  # noqa: E402

PUBLIC = {("GET", "/"), ("GET", "/system/status")}
ADMIN_ONLY = {
    ("DELETE", "/attendance/clear/today"),
    ("DELETE", "/delete-student/{student_name}"),
    ("DELETE", "/delete-teacher/{teacher_name}"),
    ("GET", "/accounts"),
    ("PUT", "/accounts/{uid}"),
}


class Users:
    """A stand-in for Firebase's list of accounts."""

    def __init__(self):
        self.records = {}
        self.revoked = []

    def add(self, uid, email, created, verified=True, claims=None, disabled=False):
        self.records[uid] = SimpleNamespace(
            uid=uid,
            email=email,
            email_verified=verified,
            display_name=uid.title(),
            photo_url="",
            disabled=disabled,
            custom_claims=claims,
            provider_data=[SimpleNamespace(provider_id="google.com")],
            user_metadata=SimpleNamespace(creation_timestamp=created, last_sign_in_timestamp=created),
        )

    def verify(self, token, *args, **kwargs):
        if token not in self.records:
            raise ValueError("bad token")
        return {"uid": token}

    def get(self, uid):
        if uid not in self.records:
            raise auth.UserNotFoundError("no such user")
        return self.records[uid]

    def claim(self, uid, claims):
        self.records[uid].custom_claims = claims

    def all(self):
        return SimpleNamespace(iterate_all=lambda: list(self.records.values()))


@pytest.fixture
def users(monkeypatch):
    users = Users()
    monkeypatch.setattr(auth, "verify_id_token", users.verify)
    monkeypatch.setattr(auth, "get_user", users.get)
    monkeypatch.setattr(auth, "set_custom_user_claims", users.claim)
    monkeypatch.setattr(auth, "list_users", users.all)
    monkeypatch.setattr(auth, "revoke_refresh_tokens", users.revoked.append)
    monkeypatch.setattr(security, "initialize_firebase", lambda: None)
    monkeypatch.setattr(accounts, "initialize_firebase", lambda: None)
    monkeypatch.setattr(accounts, "_an_admin_exists", False)
    monkeypatch.setattr(type(settings), "ADMIN_EMAILS", [])
    monkeypatch.setattr(type(settings), "REQUIRE_APPROVAL", True)
    accounts.forget()
    return users


@pytest.fixture
def client():
    return TestClient(backend.app)


def routes():
    found = []
    for route in backend.app.routes:
        if isinstance(route, APIRoute):
            for method in route.methods - {"HEAD", "OPTIONS"}:
                found.append((method, route.path))
    return sorted(found)


def call(client, method, path, token=None):
    url = path.replace("{student_name}", "x").replace("{teacher_name}", "x").replace("{uid}", "x")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return client.request(method, url, headers=headers)


def as_(token):
    return {"Authorization": f"Bearer {token}"}


def test_the_sweep_knows_every_route():
    assert len(routes()) >= 25
    assert ADMIN_ONLY <= set(routes())


@pytest.mark.parametrize("method,path", [r for r in routes() if r not in PUBLIC])
def test_nothing_answers_without_a_sign_in(client, users, method, path):
    assert call(client, method, path).status_code == 401
    assert call(client, method, path, token="made-up").status_code == 401


@pytest.mark.parametrize("method,path", [r for r in routes() if r not in PUBLIC | {("GET", "/auth/me")}])
def test_a_waiting_account_reaches_nothing(client, users, method, path):
    users.add("owner", "owner@example.com", created=1, claims={"role": "admin", "status": "approved"})
    users.add("newcomer", "new@example.com", created=2)
    answer = call(client, method, path, token="newcomer")
    assert answer.status_code == 403
    assert "approval" in answer.json()["detail"]


@pytest.mark.parametrize("method,path", sorted(ADMIN_ONLY))
def test_a_teacher_cannot_do_what_only_admins_do(client, users, method, path):
    users.add("teacher", "t@example.com", created=5, claims={"role": "teacher", "status": "approved"})
    users.add("owner", "owner@example.com", created=1, claims={"role": "admin", "status": "approved"})
    answer = call(client, method, path, token="teacher")
    assert answer.status_code == 403
    assert "admin" in answer.json()["detail"]


def test_public_pages_stay_public(client, users):
    assert client.get("/").status_code == 200
    assert client.get("/system/status").json()["status"] == "online"


def test_an_approved_teacher_gets_in(client, users):
    users.add("teacher", "t@example.com", created=5, claims={"role": "teacher", "status": "approved"})
    assert client.get("/stats", headers=as_("teacher")).status_code == 200


def test_the_oldest_account_becomes_the_first_admin(client, users):
    users.add("later", "later@example.com", created=200)
    users.add("first", "first@example.com", created=100)
    assert client.get("/auth/me", headers=as_("later")).json()["status"] == "pending"
    me = client.get("/auth/me", headers=as_("first")).json()
    assert (me["role"], me["status"]) == ("admin", "approved")
    assert client.get("/accounts", headers=as_("first")).json()["waiting"] == 1


def test_with_an_admin_in_place_nobody_else_is_promoted(client, users):
    users.add("owner", "owner@example.com", created=50, claims={"role": "admin", "status": "approved"})
    users.add("older", "older@example.com", created=10)
    assert client.get("/auth/me", headers=as_("older")).json()["status"] == "pending"


def test_listed_admins_need_a_proven_address(client, users, monkeypatch):
    monkeypatch.setattr(type(settings), "ADMIN_EMAILS", ["boss@example.com"])
    users.add("first", "first@example.com", created=1)
    users.add("fake", "boss@example.com", created=2, verified=False)
    assert client.get("/auth/me", headers=as_("first")).json()["status"] == "pending"
    assert client.get("/auth/me", headers=as_("fake")).json()["status"] == "pending"
    users.records["fake"].email_verified = True
    accounts.forget()
    me = client.get("/auth/me", headers=as_("fake")).json()
    assert (me["role"], me["status"]) == ("admin", "approved")


def test_approving_and_blocking(client, users):
    users.add("owner", "owner@example.com", created=1, claims={"role": "admin", "status": "approved"})
    users.add("newcomer", "new@example.com", created=2)
    assert client.get("/stats", headers=as_("newcomer")).status_code == 403

    approve = client.put("/accounts/newcomer", json={"status": "approved", "role": "teacher"}, headers=as_("owner"))
    assert approve.status_code == 200
    assert approve.json()["account"]["status"] == "approved"
    assert client.get("/stats", headers=as_("newcomer")).status_code == 200
    assert client.get("/accounts", headers=as_("newcomer")).status_code == 403

    block = client.put("/accounts/newcomer", json={"status": "blocked", "role": "teacher"}, headers=as_("owner"))
    assert block.status_code == 200
    assert users.revoked == ["newcomer"]
    answer = client.get("/stats", headers=as_("newcomer"))
    assert answer.status_code == 403
    assert "switched off" in answer.json()["detail"]


def test_an_admin_cannot_change_their_own_account(client, users):
    users.add("owner", "owner@example.com", created=1, claims={"role": "admin", "status": "approved"})
    answer = client.put("/accounts/owner", json={"status": "blocked", "role": "teacher"}, headers=as_("owner"))
    assert answer.status_code == 403
    assert users.records["owner"].custom_claims["status"] == "approved"


def test_a_demo_lets_new_accounts_in_but_keeps_deleting_for_admins(client, users, monkeypatch):
    monkeypatch.setattr(type(settings), "REQUIRE_APPROVAL", False)
    users.add("owner", "owner@example.com", created=1, claims={"role": "admin", "status": "approved"})
    users.add("visitor", "visitor@example.com", created=2)

    me = client.get("/auth/me", headers=as_("visitor")).json()
    assert (me["role"], me["status"], me["approvalRequired"]) == ("teacher", "approved", False)
    assert client.get("/stats", headers=as_("visitor")).status_code == 200
    for method, path in sorted(ADMIN_ONLY):
        assert call(client, method, path, token="visitor").status_code == 403
    assert call(client, "GET", "/stats").status_code == 401

    block = client.put("/accounts/visitor", json={"status": "blocked", "role": "teacher"}, headers=as_("owner"))
    assert block.status_code == 200
    accounts.forget()
    assert client.get("/stats", headers=as_("visitor")).status_code == 403


def test_in_a_demo_the_oldest_account_still_becomes_the_admin(client, users, monkeypatch):
    monkeypatch.setattr(type(settings), "REQUIRE_APPROVAL", False)
    users.add("later", "later@example.com", created=200)
    users.add("first", "first@example.com", created=100)
    assert client.get("/auth/me", headers=as_("later")).json()["role"] == "teacher"
    assert client.get("/auth/me", headers=as_("first")).json()["role"] == "admin"
    assert client.get("/accounts", headers=as_("later")).status_code == 403


def test_lists_in_the_environment_do_not_stop_the_server(monkeypatch):
    import importlib
    import core.config as config

    monkeypatch.setenv("ALLOWED_ORIGINS", "https://a.example, https://b.example")
    monkeypatch.setenv("ADMIN_EMAILS", "Boss@Example.com,second@example.com")
    try:
        fresh = importlib.reload(config)
        assert fresh.settings.ALLOWED_ORIGINS == ["https://a.example", "https://b.example"]
        assert fresh.settings.ADMIN_EMAILS == ["boss@example.com", "second@example.com"]
    finally:
        monkeypatch.undo()
        importlib.reload(config)


def test_odd_requests_are_refused(client, users):
    users.add("owner", "owner@example.com", created=1, claims={"role": "admin", "status": "approved"})
    assert client.put("/accounts/nobody", json={"status": "approved", "role": "teacher"}, headers=as_("owner")).status_code == 404
    users.add("newcomer", "new@example.com", created=2)
    assert client.put("/accounts/newcomer", json={"status": "approved", "role": "owner"}, headers=as_("owner")).status_code == 400
    assert client.get("/stats", headers={"Authorization": "owner"}).status_code == 401


def test_an_account_disabled_in_firebase_is_blocked(client, users):
    users.add("owner", "owner@example.com", created=1, claims={"role": "admin", "status": "approved"})
    users.add("gone", "gone@example.com", created=2, claims={"role": "teacher", "status": "approved"}, disabled=True)
    assert client.get("/stats", headers=as_("gone")).status_code == 403
