"""
api.py – FastAPI REST API for CmanageV (Contact Management System)
Exposes authentication, RBAC-protected contact CRUD, search, dashboard summary,
and CSV export endpoints while preserving existing business logic and storage.
"""

import hmac
import os
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Response, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import auth_service as auth
import business_logic as bl
from contact import VALID_CATEGORIES
from data_handler import export_to_csv_string
from rbac import AuthMiddleware, get_current_token, get_current_user, require_roles

ALL_ROLES = ("Client", "Vendor", "Partner")
WRITE_ROLES = ("Vendor", "Partner")

app = FastAPI(
    title="CmanageV API",
    description="Client & Vendor Contact Management System with Authentication and RBAC",
    version="2.0.0",
)

cors_origins_env = os.environ.get(
    "CMANAGEV_CORS_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000",
)
cors_origins = [origin.strip() for origin in cors_origins_env.split(",") if origin.strip()]

app.add_middleware(AuthMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ──────────────────────────────────────────────
# Pydantic Schemas
# ──────────────────────────────────────────────
class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    email: str = Field(..., min_length=3, max_length=254)
    password: str = Field(..., min_length=8, max_length=128)
    role: str | None = Field(default=None, description="Ignored/rejected unless paired with a valid invite_code")
    invite_code: str | None = Field(default=None, description="Approved invitation code for Vendor/Partner registration")


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=254)
    password: str = Field(..., min_length=1, max_length=128)


class InviteCreateRequest(BaseModel):
    role: Literal["Vendor", "Partner"]
    email: str | None = Field(default=None, max_length=254)
    ttl_hours: int = Field(default=72, ge=1, le=720)


class UserResponse(BaseModel):
    id: str
    name: str
    email: str
    role: str
    is_active: bool
    created_at: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: int
    user: UserResponse


class ContactCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    company: str = Field(default="", max_length=120)
    email: str = Field(..., min_length=3, max_length=254)
    phone: str = Field(default="", max_length=40)
    category: Literal["Client", "Vendor", "Partner"]


class ContactUpdateRequest(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    company: str | None = Field(default=None, max_length=120)
    email: str | None = Field(default=None, max_length=254)
    phone: str | None = Field(default=None, max_length=40)
    category: Literal["Client", "Vendor", "Partner"] | None = None


class ContactResponse(BaseModel):
    id: str
    name: str
    company: str
    email: str
    phone: str
    category: str
    created_at: str


class SummaryResponse(BaseModel):
    total: int
    by_category: dict[str, int]


class MessageResponse(BaseModel):
    message: str


# ──────────────────────────────────────────────
# Health Check
# ──────────────────────────────────────────────
@app.get("/api/health", tags=["Health"])
def health_check():
    return {"status": "ok", "service": "CmanageV API"}


# ──────────────────────────────────────────────
# Authentication & Role Provisioning Endpoints
# ──────────────────────────────────────────────
@app.post(
    "/api/auth/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Authentication"],
)
def register(payload: RegisterRequest):
    """
    Register a new user account.
    Public registrations default to 'Client'. Assigning 'Vendor' or 'Partner'
    requires a valid, unused invitation code.
    """
    try:
        return auth.register_user(
            name=payload.name,
            email=payload.email,
            password=payload.password,
            requested_role=payload.role,
            invite_code=payload.invite_code,
        )
    except auth.PermissionDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    except auth.ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@app.post("/api/auth/login", response_model=AuthResponse, tags=["Authentication"])
def login(payload: LoginRequest):
    """Authenticate with email and password to receive a bearer token."""
    try:
        user = auth.authenticate_user(payload.email, payload.password)
    except auth.AuthError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        )
    token, expires_at = auth.create_access_token(user)
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_at": expires_at,
        "user": user,
    }


@app.post("/api/auth/logout", response_model=MessageResponse, tags=["Authentication"])
def logout(
    token: str = Depends(get_current_token),
    current_user: dict = Depends(get_current_user),
):
    """Revoke the current bearer token / session."""
    auth.revoke_token(token)
    return {"message": f"Logged out {current_user['email']}."}


@app.get("/api/auth/me", response_model=UserResponse, tags=["Authentication"])
def get_me(current_user: dict = Depends(get_current_user)):
    """Return the currently authenticated user's profile and role."""
    return current_user


@app.post(
    "/api/auth/invites",
    status_code=status.HTTP_201_CREATED,
    tags=["Authentication"],
)
def create_role_invite(
    payload: InviteCreateRequest,
    x_admin_key: str | None = Header(default=None, alias="X-Admin-Key"),
):
    """
    Administrator-only endpoint to generate a single-use invitation code
    for 'Vendor' or 'Partner' registration. Requires CMANAGEV_ADMIN_KEY.
    """
    configured_key = os.environ.get("CMANAGEV_ADMIN_KEY")
    if not configured_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Administrator invite provisioning is not configured on the server.",
        )
    if not x_admin_key or not hmac.compare_digest(x_admin_key, configured_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing administrator key.",
        )
    try:
        invite = auth.create_invite(
            role=payload.role,
            email=payload.email,
            ttl_hours=payload.ttl_hours,
        )
        return invite
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


# ──────────────────────────────────────────────
# Contact Endpoints (RBAC Protected)
# ──────────────────────────────────────────────
@app.get("/api/contacts/summary", response_model=SummaryResponse, tags=["Contacts"])
def contacts_summary(_user: dict = Depends(require_roles(*ALL_ROLES))):
    """Return dashboard summary counts (Client, Vendor, Partner)."""
    return bl.get_summary()


@app.get("/api/contacts/export", tags=["Contacts"])
def export_contacts_csv(_user: dict = Depends(require_roles(*WRITE_ROLES))):
    """
    Export all contacts to CSV.
    Restricted to Vendor and Partner roles. Preserves existing CSV format.
    """
    contacts = bl.get_all_contacts()
    csv_content = export_to_csv_string(contacts)
    return Response(
        content=csv_content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="contacts_export.csv"'},
    )


@app.get("/api/contacts", response_model=list[ContactResponse], tags=["Contacts"])
def list_contacts(
    category: str | None = Query(default=None, description="Filter by Client, Vendor, or Partner"),
    search: str | None = Query(default=None, description="Partial case-insensitive search keyword"),
    field: Literal["all", "name", "company", "category"] = Query(default="all"),
    _user: dict = Depends(require_roles(*ALL_ROLES)),
):
    """List, filter by category, or search contacts (Client, Vendor, Partner)."""
    if search is not None and search.strip():
        results = bl.search_contacts(search, field=field)
        if category is not None:
            if category not in VALID_CATEGORIES:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid category. Choose from: {', '.join(VALID_CATEGORIES)}",
                )
            results = [c for c in results if c.category == category]
        return [c.to_dict() for c in results]

    if category is not None:
        try:
            contacts = bl.get_contacts_by_category(category)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
        return [c.to_dict() for c in contacts]

    return [c.to_dict() for c in bl.get_all_contacts()]


@app.get("/api/contacts/{contact_id}", response_model=ContactResponse, tags=["Contacts"])
def get_contact(contact_id: str, _user: dict = Depends(require_roles(*ALL_ROLES))):
    """Fetch a single contact by ID (Client, Vendor, Partner)."""
    contact = bl.get_contact_by_id(contact_id)
    if contact is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No contact found with ID '{contact_id}'.",
        )
    return contact.to_dict()


@app.post(
    "/api/contacts",
    response_model=ContactResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Contacts"],
)
def create_contact(
    payload: ContactCreateRequest,
    _user: dict = Depends(require_roles(*WRITE_ROLES)),
):
    """Create a new contact (Vendor and Partner only)."""
    try:
        contact = bl.add_contact(
            name=payload.name,
            company=payload.company,
            email=payload.email,
            phone=payload.phone,
            category=payload.category,
        )
        return contact.to_dict()
    except ValueError as exc:
        msg = str(exc)
        code = status.HTTP_409_CONFLICT if "already exists" in msg else status.HTTP_400_BAD_REQUEST
        raise HTTPException(status_code=code, detail=msg)


@app.put("/api/contacts/{contact_id}", response_model=ContactResponse, tags=["Contacts"])
def update_contact(
    contact_id: str,
    payload: ContactUpdateRequest,
    _user: dict = Depends(require_roles(*WRITE_ROLES)),
):
    """Update an existing contact (Vendor and Partner only)."""
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No updatable fields provided.",
        )
    try:
        updated = bl.update_contact(contact_id, **updates)
        return updated.to_dict()
    except ValueError as exc:
        msg = str(exc)
        if "No contact found" in msg:
            code = status.HTTP_404_NOT_FOUND
        elif "already exists" in msg:
            code = status.HTTP_409_CONFLICT
        else:
            code = status.HTTP_400_BAD_REQUEST
        raise HTTPException(status_code=code, detail=msg)


@app.delete("/api/contacts/{contact_id}", response_model=MessageResponse, tags=["Contacts"])
def delete_contact(
    contact_id: str,
    _user: dict = Depends(require_roles(*WRITE_ROLES)),
):
    """Delete a contact by ID (Vendor and Partner only)."""
    try:
        removed = bl.delete_contact(contact_id)
        return {"message": f"Contact '{removed.name}' (ID: {removed.id}) deleted."}
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
