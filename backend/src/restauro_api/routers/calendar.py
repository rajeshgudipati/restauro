"""
Menu Calendar API — Build 4.

GET    /api/menu/calendar              — list calendar entries for restaurant
POST   /api/menu/calendar              — create calendar entry
PUT    /api/menu/calendar/{id}         — update entry
DELETE /api/menu/calendar/{id}         — remove entry
GET    /api/menu/active?date=YYYY-MM-DD — which menu version is active on a date
"""

import json
from datetime import UTC, datetime

import psycopg2
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel

from restauro_api.auth import get_current_user, require_role
from restauro_api.config import Settings, get_settings

router = APIRouter(prefix="/api", tags=["calendar"])


def _conn(settings: Settings):
    return psycopg2.connect(settings.database_url)


# ── schemas ───────────────────────────────────────────────────────────────────


class CalendarEntryCreate(BaseModel):
    menu_version_id: int
    starts_on: str  # YYYY-MM-DD
    ends_on: str
    calendar_type: str = "regular"
    applies_to_days: list[int] | None = None  # [0..6], None = all days
    priority: int = 10


class CalendarEntryUpdate(BaseModel):
    menu_version_id: int | None = None
    starts_on: str | None = None
    ends_on: str | None = None
    calendar_type: str | None = None
    applies_to_days: list[int] | None = None
    priority: int | None = None


# ── GET /api/menu/calendar ────────────────────────────────────────────────────


@router.get("/menu/calendar")
def list_calendar(
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT c.id, c.menu_version_id, mv.name AS version_name,
                       c.starts_on, c.ends_on, c.calendar_type,
                       c.applies_to_days, c.priority
                FROM restauro_menu_calendar c
                JOIN restauro_menu_version mv ON mv.id = c.menu_version_id
                WHERE c.restaurant_id = %s
                ORDER BY c.starts_on DESC, c.priority DESC
                """,
                (user["restaurant_id"],),
            )
            rows = cur.fetchall()
    finally:
        conn.close()

    return [
        {
            "id": r[0],
            "menu_version_id": r[1],
            "version_name": r[2],
            "starts_on": r[3].isoformat() if r[3] else None,
            "ends_on": r[4].isoformat() if r[4] else None,
            "calendar_type": r[5],
            "applies_to_days": json.loads(r[6]) if r[6] else None,
            "priority": r[7],
        }
        for r in rows
    ]


# ── POST /api/menu/calendar ───────────────────────────────────────────────────


@router.post("/menu/calendar", status_code=status.HTTP_201_CREATED)
def create_calendar_entry(
    body: CalendarEntryCreate,
    user: dict = Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id FROM restauro_menu_version
                WHERE id = %s AND restaurant_id = %s
                """,
                (body.menu_version_id, user["restaurant_id"]),
            )
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Menu version not found")

            uid = _resolve_uid(cur, user["user_id"])
            now = datetime.now(UTC)
            applies = (
                json.dumps(body.applies_to_days)
                if body.applies_to_days is not None
                else None
            )

            cur.execute(
                """
                INSERT INTO restauro_menu_calendar
                    (restaurant_id, menu_version_id, starts_on, ends_on,
                     calendar_type, applies_to_days, priority,
                     create_uid, create_date, write_uid, write_date)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                RETURNING id
                """,
                (
                    user["restaurant_id"],
                    body.menu_version_id,
                    body.starts_on,
                    body.ends_on,
                    body.calendar_type,
                    applies,
                    body.priority,
                    uid,
                    now,
                    uid,
                    now,
                ),
            )
            entry_id = cur.fetchone()[0]
            conn.commit()
    finally:
        conn.close()

    return {"id": entry_id, "status": "created"}


# ── PUT /api/menu/calendar/{id} ───────────────────────────────────────────────


@router.put("/menu/calendar/{entry_id}")
def update_calendar_entry(
    entry_id: int,
    body: CalendarEntryUpdate,
    user: dict = Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id FROM restauro_menu_calendar"
                " WHERE id = %s AND restaurant_id = %s",
                (entry_id, user["restaurant_id"]),
            )
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Calendar entry not found")

            fields_sql = []
            params: list = []
            if body.menu_version_id is not None:
                fields_sql.append("menu_version_id = %s")
                params.append(body.menu_version_id)
            if body.starts_on is not None:
                fields_sql.append("starts_on = %s")
                params.append(body.starts_on)
            if body.ends_on is not None:
                fields_sql.append("ends_on = %s")
                params.append(body.ends_on)
            if body.calendar_type is not None:
                fields_sql.append("calendar_type = %s")
                params.append(body.calendar_type)
            if body.applies_to_days is not None:
                fields_sql.append("applies_to_days = %s")
                params.append(json.dumps(body.applies_to_days))
            if body.priority is not None:
                fields_sql.append("priority = %s")
                params.append(body.priority)

            if not fields_sql:
                return {"id": entry_id, "status": "no_change"}

            fields_sql.append("write_date = %s")
            params.append(datetime.now(UTC))
            params.append(entry_id)

            cur.execute(
                f"UPDATE restauro_menu_calendar SET {', '.join(fields_sql)}"  # noqa: S608
                " WHERE id = %s",
                params,
            )
            conn.commit()
    finally:
        conn.close()

    return {"id": entry_id, "status": "updated"}


# ── DELETE /api/menu/calendar/{id} ────────────────────────────────────────────


@router.delete("/menu/calendar/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_calendar_entry(
    entry_id: int,
    user: dict = Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id FROM restauro_menu_calendar"
                " WHERE id = %s AND restaurant_id = %s",
                (entry_id, user["restaurant_id"]),
            )
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Calendar entry not found")
            cur.execute("DELETE FROM restauro_menu_calendar WHERE id = %s", (entry_id,))
            conn.commit()
    finally:
        conn.close()


# ── GET /api/menu/active ──────────────────────────────────────────────────────


@router.get("/menu/active")
def get_active_menu(
    date: str = Query(..., description="YYYY-MM-DD"),
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    """
    Returns the highest-priority calendar entry covering the given date.
    Priority order: holiday > special_event > weekend > regular.
    """
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT c.id, c.menu_version_id, mv.name AS version_name,
                       c.calendar_type, c.priority
                FROM restauro_menu_calendar c
                JOIN restauro_menu_version mv ON mv.id = c.menu_version_id
                WHERE c.restaurant_id = %s
                  AND c.starts_on <= %s
                  AND c.ends_on   >= %s
                ORDER BY c.priority DESC, c.id DESC
                LIMIT 1
                """,
                (user["restaurant_id"], date, date),
            )
            row = cur.fetchone()
    finally:
        conn.close()

    if not row:
        return {"date": date, "menu_version_id": None, "message": "No menu scheduled"}

    return {
        "date": date,
        "calendar_entry_id": row[0],
        "menu_version_id": row[1],
        "version_name": row[2],
        "calendar_type": row[3],
        "priority": row[4],
    }


# ── helpers ───────────────────────────────────────────────────────────────────


def _resolve_uid(cur, user_id: int) -> int:
    cur.execute("SELECT id FROM res_users WHERE id = %s", (user_id,))
    row = cur.fetchone()
    if not row:
        cur.execute("SELECT id FROM res_users ORDER BY id LIMIT 1")
        row = cur.fetchone()
    return row[0]
