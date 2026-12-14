"""
tests/test_auth_and_rbac.py – End-to-End Tests for Authentication, RBAC,
Contact CRUD, Search, Dashboard Summary, and CSV Export.
"""

import asyncio
import csv
import io
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlencode

import pytest

# Ensure CmanageV root is on sys.path
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import api  # noqa: E402
import auth_service as auth  # noqa: E402
import data_handler as dh  # noqa: E402


class ASGIClient:
    """Minimal zero-dependency ASGI test client for FastAPI."""

    def __init__(self, app):
        self.app = app

    def request(
        self,
        method: str,
        path: str,
        json_body=None,
        headers: dict | None = None,
        params: dict | None = None,
    ):
        return asyncio.run(self._async_request(method, path, json_body, headers, params))

    async def _async_request(self, method, path, json_body, headers, params):
        raw_headers = []
        req_headers = dict(headers or {})
        body_bytes = b""
        if json_body is not None:
            body_bytes = json.dumps(json_body).encode("utf-8")
            req_headers.setdefault("content-type", "application/json")

        for k, v in req_headers.items():
            raw_headers.append((k.lower().encode("latin-1"), str(v).encode("latin-1")))

        query_string = urlencode(params).encode("latin-1") if params else b""

        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": method.upper(),
            "scheme": "http",
            "path": path,
            "raw_path": path.encode("latin-1"),
            "query_string": query_string,
            "headers": raw_headers,
            "client": ("127.0.0.1", 50000),
            "server": ("testserver", 80),
        }

        sent = False
        response_status = 500
        response_headers = {}
        response_body = bytearray()

        async def receive():
            nonlocal sent
            if not sent:
                sent = True
                return {"type": "http.request", "body": body_bytes, "more_body": False}
            return {"type": "http.disconnect"}

        async def send(message):
            nonlocal response_status, response_headers
            if message["type"] == "http.response.start":
                response_status = message["status"]
                response_headers = {
                    k.decode("latin-1").lower(): v.decode("latin-1")
                    for k, v in message.get("headers", [])
                }
            elif message["type"] == "http.response.body":
                response_body.extend(message.get("body", b""))

        await self.app(scope, receive, send)
        return SimpleResponse(response_status, response_headers, bytes(response_body))

    def get(self, path, **kwargs):
        return self.request("GET", path, **kwargs)

    def post(self, path, **kwargs):
        return self.request("POST", path, **kwargs)

    def put(self, path, **kwargs):
        return self.request("PUT", path, **kwargs)

    def delete(self, path, **kwargs):
        return self.request("DELETE", path, **kwargs)


class SimpleResponse:
    def __init__(self, status_code: int, headers: dict, content: bytes):
        self.status_code = status_code
        self.headers = headers
        self.content = content

    @property
    def text(self) -> str:
        return self.content.decode("utf-8")

    def json(self):
        return json.loads(self.text)


@pytest.fixture(autouse=True)
def isolated_storage(tmp_path, monkeypatch):
    """Isolate all JSON files and env vars per test so real contacts.json is untouched."""
    contacts_file = tmp_path / "contacts.json"
    sample_contacts = [
        {
            "id": "A1B2C3D4",
            "name": "Rajesh Kumar",
            "company": "TechSolutions Pvt Ltd",
            "email": "rajesh.kumar@techsolutions.in",
            "phone": "+91-98765-43210",
            "category": "Client",
            "created_at": "2025-01-10 09:30",
        },
        {
            "id": "E5F6G7H8",
            "name": "Priya Sharma",
            "company": "Global Supplies Co.",
            "email": "priya.sharma@globalsupplies.com",
            "phone": "+91-87654-32109",
            "category": "Vendor",
            "created_at": "2025-01-12 11:15",
        },
        {
            "id": "I9J0K1L2",
            "name": "Amit Verma",
            "company": "InnovateTech Partners",
            "email": "amit.verma@innovatetech.io",
            "phone": "+91-76543-21098",
            "category": "Partner",
            "created_at": "2025-01-15 14:00",
        },
    ]
    contacts_file.write_text(json.dumps(sample_contacts, indent=4), encoding="utf-8")

    monkeypatch.setattr(dh, "DATA_FILE", str(contacts_file))
    monkeypatch.setattr(auth, "USERS_FILE", str(tmp_path / "users.json"))
    monkeypatch.setattr(auth, "SESSIONS_FILE", str(tmp_path / "sessions.json"))
    monkeypatch.setattr(auth, "INVITES_FILE", str(tmp_path / "invites.json"))
    monkeypatch.setattr(auth, "SECRET_KEY_FILE", str(tmp_path / ".secret_key"))
    monkeypatch.setenv("CMANAGEV_SECRET_KEY", "test-secret-key-for-pytest-only")
    monkeypatch.setenv("CMANAGEV_ADMIN_KEY", "test-admin-provisioning-key")


@pytest.fixture
def client():
    return ASGIClient(api.app)


def _register_and_login(client: ASGIClient, name: str, email: str, password: str, invite_code: str | None = None):
    body = {"name": name, "email": email, "password": password}
    if invite_code:
        body["invite_code"] = invite_code
    reg = client.post("/api/auth/register", json_body=body)
    assert reg.status_code == 201, reg.text
    login = client.post("/api/auth/login", json_body={"email": email, "password": password})
    assert login.status_code == 200, login.text
    data = login.json()
    return data["access_token"], data["user"]


def _auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


# ──────────────────────────────────────────────
# 1. Authentication & Role Assignment Security
# ──────────────────────────────────────────────
def test_public_registration_defaults_to_client(client):
    res = client.post(
        "/api/auth/register",
        json_body={
            "name": "Alice Client",
            "email": "alice@example.com",
            "password": "Password123",
        },
    )
    assert res.status_code == 201
    user = res.json()
    assert user["role"] == "Client"
    assert "password_hash" not in user


@pytest.mark.parametrize("elevated_role", ["Vendor", "Partner", "Admin"])
def test_cannot_self_assign_elevated_role_on_register(client, elevated_role):
    res = client.post(
        "/api/auth/register",
        json_body={
            "name": "Mallory Attacker",
            "email": "mallory@example.com",
            "password": "Password123",
            "role": elevated_role,
        },
    )
    assert res.status_code == 403


def test_invite_provisioning_and_single_use_security(client):
    # Missing admin key -> 401
    no_key = client.post("/api/auth/invites", json_body={"role": "Vendor"})
    assert no_key.status_code == 401

    # Wrong admin key -> 401
    bad_key = client.post(
        "/api/auth/invites",
        json_body={"role": "Vendor"},
        headers={"X-Admin-Key": "wrong-key"},
    )
    assert bad_key.status_code == 401

    # Valid admin key -> 201
    inv_res = client.post(
        "/api/auth/invites",
        json_body={"role": "Vendor", "email": "vendor@example.com"},
        headers={"X-Admin-Key": "test-admin-provisioning-key"},
    )
    assert inv_res.status_code == 201
    code = inv_res.json()["code"]

    # Wrong email cannot use email-bound invite -> 403
    wrong_email = client.post(
        "/api/auth/register",
        json_body={
            "name": "Other User",
            "email": "other@example.com",
            "password": "Password123",
            "invite_code": code,
        },
    )
    assert wrong_email.status_code == 403

    # Correct email registers as Vendor -> 201
    ok = client.post(
        "/api/auth/register",
        json_body={
            "name": "Victor Vendor",
            "email": "vendor@example.com",
            "password": "Password123",
            "invite_code": code,
        },
    )
    assert ok.status_code == 201
    assert ok.json()["role"] == "Vendor"

    # Reusing the same invite code fails -> 403
    reuse = client.post(
        "/api/auth/register",
        json_body={
            "name": "Second Vendor",
            "email": "vendor2@example.com",
            "password": "Password123",
            "invite_code": code,
        },
    )
    assert reuse.status_code == 403


def test_login_me_and_logout_revokes_token(client):
    token, user = _register_and_login(client, "Bob", "bob@example.com", "Password123")
    assert user["role"] == "Client"

    # Wrong password -> 401
    bad_login = client.post(
        "/api/auth/login",
        json_body={"email": "bob@example.com", "password": "WrongPassword1"},
    )
    assert bad_login.status_code == 401

    # Valid /me -> 200
    me = client.get("/api/auth/me", headers=_auth_header(token))
    assert me.status_code == 200
    assert me.json()["email"] == "bob@example.com"

    # Logout -> 200
    out = client.post("/api/auth/logout", headers=_auth_header(token))
    assert out.status_code == 200

    # Token is now revoked -> 401
    me_after = client.get("/api/auth/me", headers=_auth_header(token))
    assert me_after.status_code == 401
    contacts_after = client.get("/api/contacts", headers=_auth_header(token))
    assert contacts_after.status_code == 401


# ──────────────────────────────────────────────
# 2. Unauthenticated Access (HTTP 401)
# ──────────────────────────────────────────────
def test_unauthenticated_requests_return_401(client):
    endpoints = [
        ("GET", "/api/auth/me", None),
        ("POST", "/api/auth/logout", None),
        ("GET", "/api/contacts", None),
        ("GET", "/api/contacts/summary", None),
        ("GET", "/api/contacts/export", None),
        ("GET", "/api/contacts/A1B2C3D4", None),
        (
            "POST",
            "/api/contacts",
            {
                "name": "Test",
                "company": "Co",
                "email": "t@co.com",
                "phone": "123",
                "category": "Client",
            },
        ),
        ("PUT", "/api/contacts/A1B2C3D4", {"name": "Updated"}),
        ("DELETE", "/api/contacts/A1B2C3D4", None),
    ]
    for method, path, body in endpoints:
        res = client.request(method, path, json_body=body)
        assert res.status_code == 401, f"{method} {path} returned {res.status_code}"

        # Tampered token also returns 401
        res_bad = client.request(
            method, path, json_body=body, headers=_auth_header("invalid.token.value")
        )
        assert res_bad.status_code == 401


# ──────────────────────────────────────────────
# 3. Client Role Permissions (View/Search/Summary OK, Write/Export 403)
# ──────────────────────────────────────────────
def test_client_permissions(client):
    token, _ = _register_and_login(client, "Clara Client", "clara@example.com", "Password123")
    headers = _auth_header(token)

    # Allowed: list, filter, search, get by id, summary
    assert client.get("/api/contacts", headers=headers).status_code == 200
    assert len(client.get("/api/contacts", headers=headers).json()) == 3

    filtered = client.get("/api/contacts", params={"category": "Vendor"}, headers=headers)
    assert filtered.status_code == 200
    assert len(filtered.json()) == 1
    assert filtered.json()[0]["name"] == "Priya Sharma"

    searched = client.get("/api/contacts", params={"search": "Rajesh"}, headers=headers)
    assert searched.status_code == 200
    assert len(searched.json()) == 1

    detail = client.get("/api/contacts/A1B2C3D4", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["email"] == "rajesh.kumar@techsolutions.in"

    summary = client.get("/api/contacts/summary", headers=headers)
    assert summary.status_code == 200
    assert summary.json() == {
        "total": 3,
        "by_category": {"Client": 1, "Vendor": 1, "Partner": 1},
    }

    # Forbidden (HTTP 403): create, update, delete, export CSV
    create_res = client.post(
        "/api/contacts",
        headers=headers,
        json_body={
            "name": "Unauthorized Contact",
            "company": "HackCo",
            "email": "hack@example.com",
            "phone": "000",
            "category": "Client",
        },
    )
    assert create_res.status_code == 403

    update_res = client.put(
        "/api/contacts/A1B2C3D4",
        headers=headers,
        json_body={"name": "Modified Name"},
    )
    assert update_res.status_code == 403

    delete_res = client.delete("/api/contacts/A1B2C3D4", headers=headers)
    assert delete_res.status_code == 403

    export_res = client.get("/api/contacts/export", headers=headers)
    assert export_res.status_code == 403


# ──────────────────────────────────────────────
# 4. Vendor & Partner Permissions (Full CRUD + CSV Export)
# ──────────────────────────────────────────────
@pytest.mark.parametrize("role", ["Vendor", "Partner"])
def test_vendor_and_partner_full_permissions(client, role):
    inv = client.post(
        "/api/auth/invites",
        json_body={"role": role},
        headers={"X-Admin-Key": "test-admin-provisioning-key"},
    )
    assert inv.status_code == 201
    token, user = _register_and_login(
        client,
        f"{role} User",
        f"{role.lower()}@example.com",
        "Password123",
        invite_code=inv.json()["code"],
    )
    assert user["role"] == role
    headers = _auth_header(token)

    # View & summary
    assert client.get("/api/contacts", headers=headers).status_code == 200
    assert client.get("/api/contacts/summary", headers=headers).status_code == 200

    # Create
    created = client.post(
        "/api/contacts",
        headers=headers,
        json_body={
            "name": "Neha Gupta",
            "company": "Acme Corp",
            "email": "neha@acme.com",
            "phone": "+91-99999-11111",
            "category": "Partner",
        },
    )
    assert created.status_code == 201
    cid = created.json()["id"]
    assert len(cid) == 8

    # Duplicate email -> 409
    dup = client.post(
        "/api/contacts",
        headers=headers,
        json_body={
            "name": "Dup",
            "company": "Acme",
            "email": "NEHA@acme.com",
            "phone": "",
            "category": "Client",
        },
    )
    assert dup.status_code == 409

    # Update
    updated = client.put(
        f"/api/contacts/{cid}",
        headers=headers,
        json_body={"company": "Acme Global", "phone": "+91-88888-22222"},
    )
    assert updated.status_code == 200
    assert updated.json()["company"] == "Acme Global"

    # Update with another contact's email -> 409
    dup_upd = client.put(
        f"/api/contacts/{cid}",
        headers=headers,
        json_body={"email": "rajesh.kumar@techsolutions.in"},
    )
    assert dup_upd.status_code == 409

    # Export CSV (format preserved)
    csv_res = client.get("/api/contacts/export", headers=headers)
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    rows = list(csv.DictReader(io.StringIO(csv_res.text)))
    assert len(rows) == 4
    assert list(rows[0].keys()) == [
        "id",
        "name",
        "company",
        "email",
        "phone",
        "category",
        "created_at",
    ]

    # Delete
    deleted = client.delete(f"/api/contacts/{cid}", headers=headers)
    assert deleted.status_code == 200
    assert client.get(f"/api/contacts/{cid}", headers=headers).status_code == 404
