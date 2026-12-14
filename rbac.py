"""
rbac.py – Authentication Middleware and Role-Based Access Control (RBAC)
Enforces HTTP 401 for unauthenticated requests and HTTP 403 for
authenticated users lacking required role permissions.
"""

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.middleware.base import BaseHTTPMiddleware

from auth_service import AuthError, verify_access_token

bearer_scheme = HTTPBearer(auto_error=False)


class AuthMiddleware(BaseHTTPMiddleware):
    """
    Middleware that inspects Bearer tokens on incoming requests,
    attaches `request.state.user` when authenticated, and adds
    baseline security headers to responses.
    """

    async def dispatch(self, request: Request, call_next):
        request.state.user = None
        auth_header = request.headers.get("Authorization", "")
        if auth_header.lower().startswith("bearer "):
            token = auth_header[7:].strip()
            if token:
                try:
                    request.state.user = verify_access_token(token)
                except AuthError:
                    request.state.user = None

        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        return response


def get_current_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> str:
    """Extract raw bearer token or raise HTTP 401."""
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return credentials.credentials


def get_current_user(token: str = Depends(get_current_token)) -> dict:
    """Validate bearer token and return the authenticated user or raise HTTP 401."""
    try:
        return verify_access_token(token)
    except AuthError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        )


def require_roles(*allowed_roles: str):
    """
    Dependency factory enforcing role-based access control.
    Raises HTTP 403 if the authenticated user's role is not permitted.
    """
    def _role_checker(current_user: dict = Depends(get_current_user)) -> dict:
        if current_user.get("role") not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Access denied. Role '{current_user.get('role')}' is not authorized "
                    f"for this operation."
                ),
            )
        return current_user

    return _role_checker
