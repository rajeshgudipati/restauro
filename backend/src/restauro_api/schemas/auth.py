from pydantic import BaseModel


class LoginRequest(BaseModel):
    login: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    chain_id: int | None = None
    restaurant_id: int | None = None
    chain_slug: str | None = None
    plan: str | None = None


class RefreshRequest(BaseModel):
    refresh_token: str


class UserInfo(BaseModel):
    user_id: int
    login: str
    name: str
    role: str  # owner | manager | chef | staff | chain_admin
    chain_id: int | None = None
    restaurant_id: int | None = None
