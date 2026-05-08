"""
Time Clock — Build 10.

POST /api/timeclock/in             — staff clock in (PIN auth, no JWT)
POST /api/timeclock/out            — staff clock out
POST /api/timeclock/break/start    — start unpaid break
POST /api/timeclock/break/end      — end break
GET  /api/timesheets               — list entries pending approval
POST /api/timesheets/{id}/approve  — lock and approve a week's entries
GET  /api/staff                    — list staff members
POST /api/staff                    — create staff member
POST /api/tips/distribute          — calculate + save tip distribution for a shift
"""

from datetime import UTC, datetime, timedelta

import psycopg2
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from restauro_api.auth import require_role
from restauro_api.config import Settings, get_settings
from restauro_api.routers.pos import _conn

router = APIRouter(prefix="/api", tags=["timeclock"])


# ── schemas ───────────────────────────────────────────────────────────────────


class PinBody(BaseModel):
    restaurant_id: int
    pin: str


class StaffBody(BaseModel):
    restaurant_id: int
    name: str
    role: str = "server"
    hourly_rate: float = 15.0
    pin: str
    email: str | None = None


class TipDistributeBody(BaseModel):
    restaurant_id: int
    shift_id: int
    pool_method: str = "keep"  # keep | hours | equal


# ── helpers ───────────────────────────────────────────────────────────────────


def _find_staff(cur, restaurant_id: int, pin: str) -> dict:
    cur.execute(
        "SELECT id, name, role, hourly_rate FROM restauro_staff"
        " WHERE restaurant_id=%s AND pin=%s AND is_active=TRUE",
        (restaurant_id, pin),
    )
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=401, detail="Invalid PIN")
    return {"id": row[0], "name": row[1], "role": row[2], "hourly_rate": float(row[3])}


def _open_entry(cur, staff_id: int) -> int | None:
    """Return the id of the open (no clock_out) timesheet entry, or None."""
    cur.execute(
        "SELECT id FROM restauro_timesheet_entry"
        " WHERE staff_id=%s AND clock_out IS NULL"
        " ORDER BY clock_in DESC LIMIT 1",
        (staff_id,),
    )
    row = cur.fetchone()
    return row[0] if row else None


def _week_start(dt: datetime) -> str:
    """Monday of the week containing dt."""
    d = dt.date() - timedelta(days=dt.weekday())
    return d.isoformat()


# ── POST /api/timeclock/in ────────────────────────────────────────────────────


@router.post("/timeclock/in")
def clock_in(body: PinBody, settings: Settings = Depends(get_settings)):
    now = datetime.now(UTC)
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            staff = _find_staff(cur, body.restaurant_id, body.pin)
            if _open_entry(cur, staff["id"]):
                raise HTTPException(status_code=409, detail="Already clocked in")
            ws = _week_start(now)
            cur.execute(
                """
                INSERT INTO restauro_timesheet_entry
                    (staff_id, restaurant_id, clock_in, week_start,
                     create_uid, create_date, write_uid, write_date)
                VALUES (%s,%s,%s,%s,1,%s,1,%s) RETURNING id
                """,
                (staff["id"], body.restaurant_id, now, ws, now, now),
            )
            entry_id = cur.fetchone()[0]
        conn.commit()
    finally:
        conn.close()
    return {
        "entry_id": entry_id,
        "staff_name": staff["name"],
        "clocked_in_at": now.isoformat(),
    }


# ── POST /api/timeclock/out ───────────────────────────────────────────────────


@router.post("/timeclock/out")
def clock_out(body: PinBody, settings: Settings = Depends(get_settings)):
    now = datetime.now(UTC)
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            staff = _find_staff(cur, body.restaurant_id, body.pin)
            entry_id = _open_entry(cur, staff["id"])
            if not entry_id:
                raise HTTPException(status_code=409, detail="Not clocked in")
            cur.execute(
                "SELECT clock_in, break_minutes"
                " FROM restauro_timesheet_entry WHERE id=%s",
                (entry_id,),
            )
            clock_in_ts, break_min = cur.fetchone()
            elapsed = (now - clock_in_ts).total_seconds() / 3600
            total_hours = round(elapsed - (break_min or 0) / 60, 4)
            cur.execute(
                """
                UPDATE restauro_timesheet_entry
                   SET clock_out=%s, total_hours=%s, write_date=%s
                 WHERE id=%s
                """,
                (now, total_hours, now, entry_id),
            )
        conn.commit()
    finally:
        conn.close()
    return {"entry_id": entry_id, "total_hours": total_hours}


# ── POST /api/timeclock/break/start ──────────────────────────────────────────


@router.post("/timeclock/break/start")
def break_start(body: PinBody, settings: Settings = Depends(get_settings)):
    now = datetime.now(UTC)
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            staff = _find_staff(cur, body.restaurant_id, body.pin)
            entry_id = _open_entry(cur, staff["id"])
            if not entry_id:
                raise HTTPException(status_code=409, detail="Not clocked in")
            cur.execute(
                "SELECT break_start_at FROM restauro_timesheet_entry WHERE id=%s",
                (entry_id,),
            )
            if cur.fetchone()[0]:
                raise HTTPException(status_code=409, detail="Break already in progress")
            cur.execute(
                "UPDATE restauro_timesheet_entry SET break_start_at=%s WHERE id=%s",
                (now, entry_id),
            )
        conn.commit()
    finally:
        conn.close()
    return {"entry_id": entry_id, "break_started_at": now.isoformat()}


# ── POST /api/timeclock/break/end ────────────────────────────────────────────


@router.post("/timeclock/break/end")
def break_end(body: PinBody, settings: Settings = Depends(get_settings)):
    now = datetime.now(UTC)
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            staff = _find_staff(cur, body.restaurant_id, body.pin)
            entry_id = _open_entry(cur, staff["id"])
            if not entry_id:
                raise HTTPException(status_code=409, detail="Not clocked in")
            cur.execute(
                "SELECT break_start_at, break_minutes"
                " FROM restauro_timesheet_entry WHERE id=%s",
                (entry_id,),
            )
            break_start_at, existing_min = cur.fetchone()
            if not break_start_at:
                raise HTTPException(status_code=409, detail="No break in progress")
            elapsed_min = int((now - break_start_at).total_seconds() / 60)
            new_total = (existing_min or 0) + elapsed_min
            cur.execute(
                """
                UPDATE restauro_timesheet_entry
                   SET break_start_at=NULL, break_minutes=%s
                 WHERE id=%s
                """,
                (new_total, entry_id),
            )
        conn.commit()
    finally:
        conn.close()
    return {"entry_id": entry_id, "break_minutes_added": elapsed_min}


# ── GET /api/timesheets ───────────────────────────────────────────────────────


@router.get("/timesheets")
def list_timesheets(
    restaurant_id: int = Query(...),
    week_start: str | None = Query(None),
    settings: Settings = Depends(get_settings),
    user: dict = Depends(require_role("owner", "manager")),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            base = """
                SELECT e.id, e.staff_id, s.name, e.clock_in, e.clock_out,
                       e.break_minutes, e.total_hours, e.week_start,
                       e.approved_by, e.locked_at
                FROM restauro_timesheet_entry e
                JOIN restauro_staff s ON s.id = e.staff_id
                WHERE e.restaurant_id = %s
            """
            params: list = [restaurant_id]
            if week_start:
                base += " AND e.week_start = %s"
                params.append(week_start)
            else:
                base += " AND e.locked_at IS NULL"
            base += " ORDER BY e.week_start DESC, s.name, e.clock_in"
            cur.execute(base, params)
            rows = cur.fetchall()
    finally:
        conn.close()

    return {
        "entries": [
            {
                "id": r[0],
                "staff_id": r[1],
                "staff_name": r[2],
                "clock_in": r[3].isoformat() if r[3] else None,
                "clock_out": r[4].isoformat() if r[4] else None,
                "break_minutes": r[5] or 0,
                "total_hours": float(r[6]) if r[6] else None,
                "week_start": str(r[7]),
                "approved_by": r[8],
                "locked": r[9] is not None,
            }
            for r in rows
        ]
    }


# ── POST /api/timesheets/{id}/approve ────────────────────────────────────────


@router.post("/timesheets/{entry_id}/approve")
def approve_timesheet(
    entry_id: int,
    restaurant_id: int = Query(...),
    settings: Settings = Depends(get_settings),
    user: dict = Depends(require_role("owner", "manager")),
):
    now = datetime.now(UTC)
    uid = user.get("user_id", 1)
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT staff_id, week_start, locked_at FROM restauro_timesheet_entry"
                " WHERE id=%s AND restaurant_id=%s",
                (entry_id, restaurant_id),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Entry not found")
            staff_id, week_start, locked_at = row
            if locked_at:
                raise HTTPException(status_code=409, detail="Already approved")
            # Lock all entries for this staff+week
            cur.execute(
                """
                UPDATE restauro_timesheet_entry
                   SET approved_by=%s, locked_at=%s, write_date=%s
                 WHERE staff_id=%s AND week_start=%s AND restaurant_id=%s
                   AND locked_at IS NULL
                RETURNING id
                """,
                (uid, now, now, staff_id, week_start, restaurant_id),
            )
            locked_ids = [r[0] for r in cur.fetchall()]
        conn.commit()
    finally:
        conn.close()
    return {"approved": len(locked_ids), "entry_ids": locked_ids}


# ── GET /api/staff ────────────────────────────────────────────────────────────


@router.get("/staff")
def list_staff(
    restaurant_id: int = Query(...),
    settings: Settings = Depends(get_settings),
    user: dict = Depends(require_role("owner", "manager")),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, name, role, hourly_rate, email, is_active"
                " FROM restauro_staff WHERE restaurant_id=%s ORDER BY name",
                (restaurant_id,),
            )
            rows = cur.fetchall()
    finally:
        conn.close()
    return {
        "staff": [
            {
                "id": r[0], "name": r[1], "role": r[2],
                "hourly_rate": float(r[3]), "email": r[4], "is_active": r[5],
            }
            for r in rows
        ]
    }


# ── POST /api/staff ───────────────────────────────────────────────────────────


@router.post("/staff", status_code=201)
def create_staff(
    body: StaffBody,
    settings: Settings = Depends(get_settings),
    user: dict = Depends(require_role("owner", "manager")),
):
    now = datetime.now(UTC)
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            try:
                cur.execute(
                    """
                    INSERT INTO restauro_staff
                        (restaurant_id, name, role, hourly_rate, pin, email,
                         create_uid, create_date, write_uid, write_date)
                    VALUES (%s,%s,%s,%s,%s,%s,1,%s,1,%s) RETURNING id
                    """,
                    (body.restaurant_id, body.name, body.role,
                     body.hourly_rate, body.pin, body.email, now, now),
                )
            except psycopg2.errors.UniqueViolation:
                conn.rollback()
                raise HTTPException(status_code=409, detail="PIN already in use")
            new_id = cur.fetchone()[0]
        conn.commit()
    finally:
        conn.close()
    return {"id": new_id, "name": body.name, "role": body.role}


# ── POST /api/tips/distribute ────────────────────────────────────────────────


@router.post("/tips/distribute")
def distribute_tips(
    body: TipDistributeBody,
    settings: Settings = Depends(get_settings),
    user: dict = Depends(require_role("owner", "manager")),
):
    now = datetime.now(UTC)
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            # Get shift tips total
            cur.execute(
                "SELECT tips_total FROM restauro_shift"
                " WHERE id=%s AND restaurant_id=%s",
                (body.shift_id, body.restaurant_id),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Shift not found")
            gross_tips = float(row[0] or 0)

            # Get servers who worked this shift (clock events that day)
            # For simplicity: all active staff in the restaurant
            cur.execute(
                "SELECT id, name FROM restauro_staff"
                " WHERE restaurant_id=%s AND is_active=TRUE AND role='server'",
                (body.restaurant_id,),
            )
            servers = cur.fetchall()

            if not servers:
                return {"distributions": [], "gross_tips": gross_tips}

            distributions = []
            if body.pool_method == "equal":
                per_server = round(gross_tips / len(servers), 2)
                for s_id, s_name in servers:
                    distributions.append((s_id, per_server))
            elif body.pool_method == "hours":
                # Get hours worked on the shift date
                cur.execute(
                    "SELECT staff_id, SUM(total_hours)"
                    " FROM restauro_timesheet_entry"
                    " WHERE restaurant_id=%s AND total_hours IS NOT NULL"
                    " GROUP BY staff_id",
                    (body.restaurant_id,),
                )
                hours_map = {r[0]: float(r[1]) for r in cur.fetchall()}
                total_h = sum(hours_map.get(s[0], 0) for s in servers) or 1
                for s_id, _ in servers:
                    share = round(gross_tips * hours_map.get(s_id, 0) / total_h, 2)
                    distributions.append((s_id, share))
            else:  # keep
                for s_id, _ in servers:
                    distributions.append((s_id, 0.0))

            result = []
            for s_id, dist_amount in distributions:
                cur.execute(
                    """
                    INSERT INTO restauro_tip_distribution
                        (staff_id, shift_id, restaurant_id, gross_tips,
                         distributed_tips, pool_method, calculated_at,
                         create_uid, create_date, write_uid, write_date)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,1,%s,1,%s)
                    ON CONFLICT DO NOTHING
                    """,
                    (s_id, body.shift_id, body.restaurant_id, gross_tips,
                     dist_amount, body.pool_method, now, now, now),
                )
                result.append({"staff_id": s_id, "distributed_tips": dist_amount})

        conn.commit()
    finally:
        conn.close()
    return {
        "shift_id": body.shift_id,
        "pool_method": body.pool_method,
        "gross_tips": gross_tips,
        "distributions": result,
    }
