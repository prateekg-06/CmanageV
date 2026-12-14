# 📇 CmanageV: Client - Vendor Management System

A full-stack Contact Management System for small and medium enterprises (SMEs), featuring a **FastAPI REST API** with authentication and Role-Based Access Control (RBAC), a **React + Vite + Tailwind CSS** web frontend, and the preserved **Python console CLI**.

---

## ✨ Features

- **Authentication & Sessions**: User registration, login, logout (server-side session revocation), PBKDF2-HMAC-SHA256 password hashing, and signed bearer tokens.
- **Role-Based Access Control (RBAC)**: Backend-enforced permissions for `Client`, `Vendor`, and `Partner` roles (`401` for unauthenticated, `403` for unauthorized).
- **Controlled Role Assignment**: Public registration defaults to `Client`; `Vendor` and `Partner` accounts require administrator provisioning (`init_db.py`) or single-use invitation codes (`/api/auth/invites`).
- **Contact Management**: Create, view, update, and delete contacts (`Client`, `Vendor`, `Partner` categories) with duplicate-email protection.
- **Search & Filtering**: Filter by category and search across `all`, `name`, `company`, or `category`.
- **Dashboard Summary**: Total contact count and per-category breakdown.
- **CSV Export**: Export contacts to `contacts_export.csv` (restricted to `Vendor` and `Partner` accounts).
- **Console CLI Preserved**: Original menu-driven `main.py` interface remains functional.

---

## 🛠 Technology Stack

- **Backend**: Python 3.10+, FastAPI, Uvicorn, Pydantic v2, JSON flat-file persistence (`contacts.json`, `users.json`, `sessions.json`, `invites.json`).
- **Frontend**: React 18, Vite, JavaScript, Tailwind CSS, React Router v6, Lucide React icons.
- **Testing**: `pytest` (ASGI unit/integration tests + live full-stack verification).

---

## 📁 Project Structure

```text
CmanageV/
├── api.py                   # FastAPI REST API entry point & CORS
├── auth_service.py          # Password hashing, signed tokens, sessions, invites
├── rbac.py                  # AuthMiddleware, get_current_user (401), require_roles (403)
├── init_db.py               # Storage initialization & admin user/invite provisioning
├── business_logic.py        # Contact CRUD, search/filter, summary stats
├── contact.py               # Contact model & VALID_CATEGORIES
├── data_handler.py          # Thread-safe JSON read/write + CSV export
├── main.py                  # Original menu-driven console UI
├── contacts.json            # Shared contact dataset
├── requirements.txt         # Python dependencies
├── .env.example             # Backend environment variable template
├── .gitignore               # Ignores secrets, .env, runtime auth JSONs, node_modules, dist
├── tests/
│   └── test_auth_and_rbac.py
└── frontend/
    ├── package.json
    ├── vite.config.js       # Dev proxy (/api -> http://127.0.0.1:8000)
    ├── tailwind.config.js
    ├── postcss.config.js
    ├── index.html
    ├── .env.example         # Frontend environment variable template
    └── src/
        ├── main.jsx
        ├── App.jsx
        ├── index.css
        ├── api/client.js
        ├── context/AuthContext.jsx
        ├── components/
        │   ├── AppLayout.jsx
        │   ├── CategoryBadge.jsx
        │   ├── ContactDetailModal.jsx
        │   ├── ContactFormModal.jsx
        │   ├── DeleteConfirmModal.jsx
        │   ├── ProtectedRoute.jsx
        │   └── ToastBanner.jsx
        └── pages/
            ├── LandingPage.jsx
            ├── RegisterPage.jsx
            ├── LoginPage.jsx
            ├── DashboardPage.jsx
            └── ContactsPage.jsx
```

---

## 🚀 Installation

### Backend
```bash
cd CmanageV
pip install -r requirements.txt
```

### Frontend
```bash
cd CmanageV/frontend
npm install
```

---

## ⚙️ Environment Configuration

### Backend (`CmanageV/.env.example`)
Set these environment variables in your shell or `.env` (do **not** commit `.env`):
- `CMANAGEV_SECRET_KEY` — Secret key for signing bearer tokens.
- `CMANAGEV_TOKEN_TTL` — Token lifetime in seconds (default: `86400`).
- `CMANAGEV_ADMIN_KEY` — Secret key required by `X-Admin-Key` on `POST /api/auth/invites`.
- `CMANAGEV_CORS_ORIGINS` — Comma-separated allowed origins (default: `http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000`).

### Frontend (`CmanageV/frontend/.env.example`)
- `VITE_API_BASE_URL` — API base URL (default: `/api` when using Vite's dev proxy, or `http://127.0.0.1:8000/api` for direct requests).

---

## 🗄 Database / Storage Setup

Initialize JSON stores and provision `Vendor` or `Partner` accounts from `CmanageV/`:
```bash
python init_db.py init
python init_db.py create-user --name "Victor Vendor" --email "vendor@example.com" --password "Password123" --role Vendor
python init_db.py create-user --name "Paula Partner" --email "partner@example.com" --password "Password123" --role Partner
```
To generate a single-use invitation code for registration:
```bash
python init_db.py create-invite --role Vendor --email "newvendor@example.com"
```

---

## ▶️ Running the Application

### 1. Start the Backend API
```bash
cd CmanageV
uvicorn api:app --reload --port 8000
```
OpenAPI/Swagger docs: `http://127.0.0.1:8000/docs`

### 2. Start the Frontend
```bash
cd CmanageV/frontend
npm run dev
```
Open `http://localhost:5173` in your browser.

### 3. Original Console CLI (Optional)
```bash
cd CmanageV
python main.py
```

---

## 🔐 Authentication & Role Permission Matrix

### Authentication Flow
1. **Register (`POST /api/auth/register`)**: Public registrations default to `Client`. Passing `role: "Vendor"|"Partner"` without a valid `invite_code` returns `403 Forbidden`.
2. **Login (`POST /api/auth/login`)**: Returns `{ access_token, token_type: "bearer", expires_at, user }`.
3. **Authorized Requests**: Include `Authorization: Bearer <access_token>`.
4. **Logout (`POST /api/auth/logout`)**: Immediately revokes the server-side session so the token can no longer be used (`401 Unauthorized`).

### Role Permission Matrix

| Capability / Endpoint | Unauthenticated | Client | Vendor | Partner |
|---|:---:|:---:|:---:|:---:|
| Register (`Client` default) | ✅ | ✅ | ✅ | ✅ |
| Login (`POST /api/auth/login`) | ✅ | ✅ | ✅ | ✅ |
| Profile / Logout (`/me`, `/logout`) | `401` | ✅ | ✅ | ✅ |
| View & Search Contacts (`GET /api/contacts`) | `401` | ✅ | ✅ | ✅ |
| View Contact Detail (`GET /api/contacts/{id}`) | `401` | ✅ | ✅ | ✅ |
| Dashboard Summary (`GET /api/contacts/summary`) | `401` | ✅ | ✅ | ✅ |
| Add Contact (`POST /api/contacts`) | `401` | `403` | ✅ | ✅ |
| Edit Contact (`PUT /api/contacts/{id}`) | `401` | `403` | ✅ | ✅ |
| Delete Contact (`DELETE /api/contacts/{id}`) | `401` | `403` | ✅ | ✅ |
| Export CSV (`GET /api/contacts/export`) | `401` | `403` | ✅ | ✅ |

---

## 📡 API Documentation

### Health
- `GET /api/health` — Returns `{ "status": "ok", "service": "CmanageV API" }`.

### Authentication
- `POST /api/auth/register` — Body: `{ name, email, password, invite_code? }` → `201 UserResponse`
- `POST /api/auth/login` — Body: `{ email, password }` → `200 AuthResponse`
- `POST /api/auth/logout` — Auth required → `200 { message }`
- `GET /api/auth/me` — Auth required → `200 UserResponse`
- `POST /api/auth/invites` — Header `X-Admin-Key` required; Body: `{ role, email?, ttl_hours? }` → `201 Invite`

### Contacts
- `GET /api/contacts` — Query params: `category`, `search`, `field` (`all|name|company|category`) → `200 Contact[]`
- `GET /api/contacts/summary` → `200 { total, by_category: { Client, Vendor, Partner } }`
- `GET /api/contacts/export` — `Vendor`/`Partner` only → `200 text/csv` (`contacts_export.csv`)
- `GET /api/contacts/{contact_id}` → `200 Contact`
- `POST /api/contacts` — `Vendor`/`Partner` only; Body: `{ name, company, email, phone, category }` → `201 Contact`
- `PUT /api/contacts/{contact_id}` — `Vendor`/`Partner` only; Body: `{ name?, company?, email?, phone?, category? }` → `200 Contact`
- `DELETE /api/contacts/{contact_id}` — `Vendor`/`Partner` only → `200 { message }`

---

## 🧪 Testing

### Backend Unit & RBAC Tests
```bash
cd CmanageV
python -m pytest tests/test_auth_and_rbac.py -v
```

### Frontend Production Build Check
```bash
cd CmanageV/frontend
npm run build
```
