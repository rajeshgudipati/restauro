from fastapi import APIRouter, Depends

from restauro_api import auth as auth_lib
from restauro_api.config import Settings, get_settings
from restauro_api.schemas.auth import (
    LoginRequest,
    RefreshRequest,
    TokenResponse,
    UserInfo,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, settings: Settings = Depends(get_settings)):
    payload = auth_lib.login(body.login, body.password, settings)
    return TokenResponse(
        access_token=auth_lib.create_access_token(payload, settings),
        refresh_token=auth_lib.create_refresh_token(payload, settings),
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh(body: RefreshRequest, settings: Settings = Depends(get_settings)):
    claims = auth_lib.decode_token(body.refresh_token, settings)
    if claims.get("type") != "refresh":
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not a refresh token",
        )
    payload = {k: v for k, v in claims.items() if k not in ("exp", "type")}
    return TokenResponse(
        access_token=auth_lib.create_access_token(payload, settings),
        refresh_token=auth_lib.create_refresh_token(payload, settings),
    )


@router.get("/me", response_model=UserInfo)
def me(user: dict = Depends(auth_lib.get_current_user)):
    return UserInfo(
        user_id=user["user_id"],
        login=user["sub"],
        name=user.get("name", ""),
        role=user["role"],
    )
