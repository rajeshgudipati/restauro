"""
Bank account link and balance — Build 11.

POST /api/bank/link           Initiate Plaid Link flow (returns link_token)
POST /api/bank/link/exchange  Exchange Plaid public_token for access_token
GET  /api/bank/balance        Current balance for linked account

When PLAID_CLIENT_ID is unset all endpoints return mock responses.
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from restauro_api.auth import require_role
from restauro_api.config import Settings, get_settings
from restauro_api.routers.pos import _conn

router = APIRouter(prefix="/api/bank", tags=["bank"])

_MOCK_LINK_TOKEN = "link-sandbox-mock-token-restauro"
_MOCK_BALANCE = 10_000.00


class LinkExchangeBody(BaseModel):
    restaurant_id: int
    public_token: str
    account_name: str = "Checking"
    account_mask: str = "0000"


@router.post("/link")
def initiate_link(
    restaurant_id: int,
    current_user=Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    if not settings.plaid_client_id:
        return {
            "mock": True,
            "link_token": _MOCK_LINK_TOKEN,
            "expiration": "2099-01-01T00:00:00Z",
        }
    raise HTTPException(503, "Plaid not configured")


@router.post("/link/exchange", status_code=201)
def exchange_token(
    body: LinkExchangeBody,
    current_user=Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    is_mock = not settings.plaid_client_id
    plaid_item_id = "mock-item-id" if is_mock else body.public_token
    access_token_enc = "mock-access-token" if is_mock else f"enc:{body.public_token}"

    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM restauro_bank_account WHERE restaurant_id = %s",
                (body.restaurant_id,),
            )
            cur.execute(
                """
                INSERT INTO restauro_bank_account
                  (restaurant_id, plaid_item_id, plaid_access_token_encrypted,
                   account_name, account_mask, last_balance, balance_updated_at,
                   create_uid, create_date, write_uid, write_date)
                VALUES (%s,%s,%s,%s,%s,0,NOW(),1,NOW(),1,NOW())
                RETURNING id
                """,
                (
                    body.restaurant_id, plaid_item_id, access_token_enc,
                    body.account_name, body.account_mask,
                ),
            )
            bank_id = cur.fetchone()[0]
        conn.commit()
    finally:
        conn.close()

    return {
        "mock": is_mock,
        "bank_account_id": bank_id,
        "account_name": body.account_name,
        "account_mask": body.account_mask,
        "status": "linked",
    }


@router.get("/balance")
def get_balance(
    restaurant_id: int,
    current_user=Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT account_name, account_mask, last_balance, balance_updated_at"
                " FROM restauro_bank_account WHERE restaurant_id = %s",
                (restaurant_id,),
            )
            row = cur.fetchone()
    finally:
        conn.close()

    if not row:
        if not settings.plaid_client_id:
            return {
                "mock": True,
                "balance": _MOCK_BALANCE,
                "account_name": "Mock Checking",
                "account_mask": "0000",
            }
        raise HTTPException(404, "No bank account linked")

    name, mask, balance, updated_at = row
    if not settings.plaid_client_id:
        balance = _MOCK_BALANCE

    return {
        "mock": not bool(settings.plaid_client_id),
        "account_name": name,
        "account_mask": mask,
        "balance": float(balance),
        "balance_updated_at": updated_at.isoformat() if updated_at else None,
    }
