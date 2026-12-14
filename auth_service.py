"""
auth_service.py – Authentication, User, Invite, and Session Management
Provides secure password hashing, signed token issuance/verification,
session revocation (logout), and controlled role assignment.
"""

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
import uuid
from datetime import datetime, timezone

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
USERS_FILE = os.path.join(BASE_DIR, "users.json")
SESSIONS_FILE = os.path.join(BASE_DIR, "sessions.json")
INVITES_FILE = os.path.join(BASE_DIR, "invites.json")
SECRET_KEY_FILE = os.path.join(BASE_DIR, ".secret_key")

VALID_ROLES = ("Client", "Vendor", "Partner")
ELEVATED_ROLES = ("Vendor", "Partner")
PBKDF2_ITERATIONS = 600_000
TOKEN_TTL_SECONDS = int(os.environ.get("CMANAGEV_TOKEN_TTL", "86400"))

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_auth_lock = threading.RLock()


class AuthError(Exception):
    """Raised when authentication fails (maps to HTTP 401)."""


class PermissionDeniedError(Exception):
    """Raised when role assignment or access is forbidden (maps to HTTP 403)."""


class ConflictError(Exception):
    """Raised when a duplicate resource exists (maps to HTTP 409)."""


def _get_secret_key() -> bytes:
    """Return the HMAC signing key from env or a persisted local key file."""
    env_key = os.environ.get("CMANAGEV_SECRET_KEY")
    if env_key:
        return env_key.encode("utf-8")
    with _auth_lock:
        if os.path.exists(SECRET_KEY_FILE):
            with open(SECRET_KEY_FILE, "r", encoding="utf-8") as f:
                key = f.read().strip()
                if key:
                    return key.encode("utf-8")
        key = secrets.token_hex(32)
        with open(SECRET_KEY_FILE, "w", encoding="utf-8") as f:
            f.write(key)
        return key.encode("utf-8")


def _read_json(path: str, default):
    with _auth_lock:
        if not os.path.exists(path):
            return default
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return default


def _write_json(path: str, data) -> None:
    with _auth_lock:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def validate_email(email: str) -> str:
    """Validate and normalize email address."""
    cleaned = email.strip().lower()
    if not cleaned or not EMAIL_REGEX.match(cleaned):
        raise ValueError("Please provide a valid email address.")
    return cleaned


def validate_password(password: str) -> str:
    """Enforce baseline password strength."""
    if not password or len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if not any(ch.isalpha() for ch in password) or not any(ch.isdigit() for ch in password):
        raise ValueError("Password must contain at least one letter and one number.")
    return password


def hash_password(password: str) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 with a random 16-byte salt."""
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
    )
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2 hash."""
    try:
        scheme, iter_str, salt_hex, digest_hex = stored_hash.split("$")
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except (ValueError, TypeError):
        return False

    candidate = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        iterations,
    )
    return hmac.compare_digest(candidate, expected)


def _public_user(user: dict) -> dict:
    return {
        "id": user["id"],
        "name": user["name"],
        "email": user["email"],
        "role": user["role"],
        "is_active": user.get("is_active", True),
        "created_at": user["created_at"],
    }


def load_users() -> list[dict]:
    return _read_json(USERS_FILE, [])


def save_users(users: list[dict]) -> None:
    _write_json(USERS_FILE, users)


def get_user_by_id(user_id: str) -> dict | None:
    for u in load_users():
        if u["id"] == user_id:
            return u
    return None


def get_user_by_email(email: str) -> dict | None:
    target = email.strip().lower()
    for u in load_users():
        if u["email"].lower() == target:
            return u
    return None


def create_invite(role: str, email: str | None = None, ttl_hours: int = 72) -> dict:
    """Create a single-use invitation code for Vendor or Partner registration."""
    if role not in ELEVATED_ROLES:
        raise ValueError(f"Invite role must be one of: {', '.join(ELEVATED_ROLES)}")
    normalized_email = validate_email(email) if email else None
    now = int(time.time())
    invite = {
        "code": secrets.token_urlsafe(16),
        "role": role,
        "email": normalized_email,
        "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "expires_at": now + (ttl_hours * 3600),
        "used": False,
        "used_by": None,
    }
    with _auth_lock:
        invites = _read_json(INVITES_FILE, [])
        invites.append(invite)
        _write_json(INVITES_FILE, invites)
    return invite


def _consume_invite(invite_code: str, email: str, requested_role: str | None) -> str:
    """Validate and consume an invitation code, returning its authorized role."""
    with _auth_lock:
        invites = _read_json(INVITES_FILE, [])
        now = int(time.time())
        target = None
        for inv in invites:
            if hmac.compare_digest(inv["code"], invite_code.strip()):
                target = inv
                break

        if target is None:
            raise PermissionDeniedError("Invalid invitation code.")
        if target.get("used"):
            raise PermissionDeniedError("Invitation code has already been used.")
        if now > target.get("expires_at", 0):
            raise PermissionDeniedError("Invitation code has expired.")
        if target.get("email") and target["email"].lower() != email.lower():
            raise PermissionDeniedError("Invitation code is bound to a different email address.")
        if requested_role and requested_role != target["role"]:
            raise PermissionDeniedError("Requested role does not match the invitation role.")

        target["used"] = True
        target["used_by"] = email
        _write_json(INVITES_FILE, invites)
        return target["role"]


def register_user(
    name: str,
    email: str,
    password: str,
    requested_role: str | None = None,
    invite_code: str | None = None,
) -> dict:
    """
    Register a new user account.
    Public registrations default to 'Client'. Elevated roles ('Vendor', 'Partner')
    require a valid, unused invitation code and cannot be self-assigned.
    """
    cleaned_name = name.strip()
    if not cleaned_name:
        raise ValueError("Name cannot be empty.")
    cleaned_email = validate_email(email)
    validate_password(password)

    with _auth_lock:
        users = load_users()
        if any(u["email"].lower() == cleaned_email for u in users):
            raise ConflictError(f"An account with email '{cleaned_email}' already exists.")

        if invite_code:
            assigned_role = _consume_invite(invite_code, cleaned_email, requested_role)
        else:
            if requested_role is not None and requested_role != "Client":
                raise PermissionDeniedError(
                    "Self-registration cannot assign Vendor or Partner roles. "
                    "An approved invitation code or administrator provisioning is required."
                )
            assigned_role = "Client"

        user = {
            "id": str(uuid.uuid4())[:12].upper(),
            "name": cleaned_name,
            "email": cleaned_email,
            "password_hash": hash_password(password),
            "role": assigned_role,
            "is_active": True,
            "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        }
        users.append(user)
        save_users(users)
        return _public_user(user)


def provision_user(name: str, email: str, password: str, role: str) -> dict:
    """
    Administrator-only provisioning helper to create a user with any valid role.
    Not exposed to public HTTP registration.
    """
    if role not in VALID_ROLES:
        raise ValueError(f"Role must be one of: {', '.join(VALID_ROLES)}")
    cleaned_name = name.strip()
    if not cleaned_name:
        raise ValueError("Name cannot be empty.")
    cleaned_email = validate_email(email)
    validate_password(password)

    with _auth_lock:
        users = load_users()
        if any(u["email"].lower() == cleaned_email for u in users):
            raise ConflictError(f"An account with email '{cleaned_email}' already exists.")

        user = {
            "id": str(uuid.uuid4())[:12].upper(),
            "name": cleaned_name,
            "email": cleaned_email,
            "password_hash": hash_password(password),
            "role": role,
            "is_active": True,
            "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        }
        users.append(user)
        save_users(users)
        return _public_user(user)


def authenticate_user(email: str, password: str) -> dict:
    """Verify user credentials and return the public user record."""
    cleaned_email = email.strip().lower()
    user = get_user_by_email(cleaned_email)
    if user is None or not verify_password(password, user["password_hash"]):
        raise AuthError("Invalid email or password.")
    if not user.get("is_active", True):
        raise AuthError("User account is disabled.")
    return _public_user(user)


def create_access_token(user: dict) -> tuple[str, int]:
    """Issue a signed bearer token and register its active session."""
    now = int(time.time())
    expires_at = now + TOKEN_TTL_SECONDS
    jti = secrets.token_hex(16)

    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": user["id"],
        "email": user["email"],
        "role": user["role"],
        "jti": jti,
        "iat": now,
        "exp": expires_at,
    }

    header_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    signature = hmac.new(_get_secret_key(), signing_input, hashlib.sha256).digest()
    token = f"{header_b64}.{payload_b64}.{_b64url_encode(signature)}"

    with _auth_lock:
        sessions = _read_json(SESSIONS_FILE, {})
        # Prune expired sessions opportunistically
        sessions = {k: v for k, v in sessions.items() if v.get("exp", 0) > now}
        sessions[jti] = {"user_id": user["id"], "exp": expires_at}
        _write_json(SESSIONS_FILE, sessions)

    return token, expires_at


def verify_access_token(token: str) -> dict:
    """Validate token signature, expiration, active session, and user status."""
    if not token or token.count(".") != 2:
        raise AuthError("Invalid authentication token.")

    header_b64, payload_b64, sig_b64 = token.split(".")
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected_sig = hmac.new(_get_secret_key(), signing_input, hashlib.sha256).digest()

    try:
        provided_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(provided_sig, expected_sig):
            raise AuthError("Invalid token signature.")
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    except AuthError:
        raise
    except Exception:
        raise AuthError("Malformed authentication token.")

    now = int(time.time())
    if payload.get("exp", 0) <= now:
        raise AuthError("Authentication token has expired.")

    jti = payload.get("jti")
    if not jti:
        raise AuthError("Token missing session identifier.")

    with _auth_lock:
        sessions = _read_json(SESSIONS_FILE, {})
        session = sessions.get(jti)
        if session is None or session.get("exp", 0) <= now:
            raise AuthError("Session is invalid or has been logged out.")

    user = get_user_by_id(payload.get("sub", ""))
    if user is None or not user.get("is_active", True):
        raise AuthError("User account not found or inactive.")

    return _public_user(user)


def revoke_token(token: str) -> None:
    """Invalidate the token's server-side session (logout)."""
    if not token or token.count(".") != 2:
        return
    try:
        _, payload_b64, _ = token.split(".")
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        jti = payload.get("jti")
    except Exception:
        return

    if not jti:
        return

    with _auth_lock:
        sessions = _read_json(SESSIONS_FILE, {})
        if jti in sessions:
            del sessions[jti]
            _write_json(SESSIONS_FILE, sessions)
