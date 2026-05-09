"""JWT creation, validation, and login logic."""

from datetime import UTC, datetime, timedelta

import psycopg2
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt

from restauro_api.config import Settings, get_settings
from restauro_api.odoo_client import OdooClient

bearer = HTTPBearer()

_ROLE_PRIORITY = {"owner": 4, "manager": 3, "chef": 2, "staff": 1}


def _resolve_role(groups: list[str]) -> str:
    """Pick the highest Restauro role from a list of group full_names."""
    role = "staff"
    for group in groups:
        lower = group.lower()
        for r in _ROLE_PRIORITY:
            if r in lower and _ROLE_PRIORITY[r] > _ROLE_PRIORITY[role]:
                role = r
    return role


def create_access_token(payload: dict, settings: Settings) -> str:
    data = payload.copy()
    data["exp"] = datetime.now(UTC) + timedelta(
        minutes=settings.jwt_access_token_expire_minutes
    )
    data["type"] = "access"
    return jwt.encode(data, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def create_refresh_token(payload: dict, settings: Settings) -> str:
    data = payload.copy()
    data["exp"] = datetime.now(UTC) + timedelta(
        days=settings.jwt_refresh_token_expire_days
    )
    data["type"] = "refresh"
    return jwt.encode(data, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(token: str, settings: Settings) -> dict:
    try:
        return jwt.decode(
            token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
        )
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        ) from exc


def _check_local_user(login_email: str, password: str, settings: Settings) -> dict | None:
    """
    Check restauro_user table (self-signup accounts) before falling back to Odoo.
    Returns token payload dict if matched, None otherwise.
    """
    from restauro_api.routers.signup import verify_password  # avoid circular at module level

    try:
        conn = psycopg2.connect(settings.database_url)
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT to_regclass('public.restauro_user')")
                if cur.fetchone()[0] is None:
                    return None
                cur.execute(
                    """SELECT id, name, role, password_hash, chain_id, restaurant_id
                       FROM restauro_user
                       WHERE email = %s AND is_active = TRUE""",
                    (login_email,),
                )
                row = cur.fetchone()
        finally:
            conn.close()
    except Exception:
        return None

    if not row:
        return None

    uid, name, role, pw_hash, chain_id, restaurant_id = row
    if not verify_password(password, pw_hash):
        return None

    payload: dict = {
        "sub": login_email,
        "user_id": uid,
        "name": name,
        "role": role,
    }
    if chain_id:
        payload["chain_id"] = chain_id
    if restaurant_id:
        payload["restaurant_id"] = restaurant_id
    return payload


def login(login: str, password: str, settings: Settings) -> dict:
    """
    Authenticate and return a token payload dict.
    Checks restauro_user (self-signup) first, then falls back to Odoo.
    Raises HTTPException on failure.
    """
    local = _check_local_user(login, password, settings)
    if local:
        return local

    client = OdooClient(settings)
    uid = client.authenticate(login, password)
    if not uid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    groups = client.get_user_groups(uid, password)
    role = _resolve_role(groups)

    users = client.search_read(
        uid, password, "res.users", [("id", "=", uid)], ["name"], limit=1
    )
    name = users[0]["name"] if users else login

    return {"sub": login, "user_id": uid, "name": name, "role": role}


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer),
    settings: Settings = Depends(get_settings),
) -> dict:
    return decode_token(credentials.credentials, settings)


def require_role(*roles: str):
    """FastAPI dependency factory — raises 403 if user's role isn't in roles."""

    def _check(user: dict = Depends(get_current_user)) -> dict:
        if user.get("role") not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires one of roles: {roles}",
            )
        return user

    return _check
