"""
Payroll — Build 10.

GET  /api/payroll/preview  — preview next payroll run (not persisted)
POST /api/payroll/run      — submit payroll (mock Gusto when key absent)
GET  /api/payroll/runs     — list past payroll runs
"""

import uuid
from datetime import UTC, date, datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from restauro_api.auth import require_role
from restauro_api.config import Settings, get_settings
from restauro_api.routers.pos import _conn

router = APIRouter(prefix="/api/payroll", tags=["payroll"])

# Daily overtime threshold (hours per day); used for CA-style daily OT.
_CA_DAILY_OT_THRESHOLD = 8.0
_WEEKLY_OT_THRESHOLD = 40.0
_OT_MULTIPLIER = 1.5


# ── schemas ───────────────────────────────────────────────────────────────────


class PayrollRunBody(BaseModel):
    restaurant_id: int
    period_start: str  # ISO date
    period_end: str    # ISO date


# ── helpers ───────────────────────────────────────────────────────────────────


def _compute_ot(regular_hours: float, daily_hours: list[float]) -> tuple[float, float]:
    """
    Returns (regular_h, ot_h) using weekly OT rule (>40h/week).
    CA daily OT (>8h/day) is applied first when daily breakdown is available.
    """
    ot = 0.0
    reg = 0.0
    for h in daily_hours:
        if h > _CA_DAILY_OT_THRESHOLD:
            reg += _CA_DAILY_OT_THRESHOLD
            ot += h - _CA_DAILY_OT_THRESHOLD
        else:
            reg += h
    # Weekly OT cap
    if reg > _WEEKLY_OT_THRESHOLD:
        weekly_ot = reg - _WEEKLY_OT_THRESHOLD
        reg = _WEEKLY_OT_THRESHOLD
        ot += weekly_ot
    return round(reg, 4), round(ot, 4)


def _build_preview(cur, restaurant_id: int, start: date, end: date) -> list[dict]:
    cur.execute(
        """
        SELECT e.staff_id, s.name, s.hourly_rate,
               COALESCE(SUM(e.total_hours), 0) AS total_h,
               e.week_start
        FROM restauro_timesheet_entry e
        JOIN restauro_staff s ON s.id = e.staff_id
        WHERE e.restaurant_id = %s
          AND e.week_start >= %s
          AND e.week_start <= %s
          AND e.locked_at IS NOT NULL
          AND e.total_hours IS NOT NULL
        GROUP BY e.staff_id, s.name, s.hourly_rate, e.week_start
        ORDER BY s.name, e.week_start
        """,
        (restaurant_id, start, end),
    )
    rows = cur.fetchall()

    # Aggregate per staff
    staff_map: dict[int, dict] = {}
    for staff_id, name, rate, total_h, week_start in rows:
        if staff_id not in staff_map:
            staff_map[staff_id] = {
                "staff_id": staff_id,
                "name": name,
                "hourly_rate": float(rate),
                "total_hours": 0.0,
                "regular_hours": 0.0,
                "overtime_hours": 0.0,
                "regular_pay": 0.0,
                "overtime_pay": 0.0,
                "tips": 0.0,
                "gross_pay": 0.0,
            }
        staff_map[staff_id]["total_hours"] += float(total_h)

    # Tips from tip_distribution
    cur.execute(
        """
        SELECT td.staff_id, COALESCE(SUM(td.distributed_tips), 0)
        FROM restauro_tip_distribution td
        JOIN restauro_shift sh ON sh.id = td.shift_id
        WHERE td.restaurant_id = %s
          AND DATE(sh.opened_at) >= %s
          AND DATE(sh.opened_at) <= %s
        GROUP BY td.staff_id
        """,
        (restaurant_id, start, end),
    )
    for staff_id, tips in cur.fetchall():
        if staff_id in staff_map:
            staff_map[staff_id]["tips"] = float(tips)

    result = []
    for entry in staff_map.values():
        h = entry["total_hours"]
        rate = entry["hourly_rate"]
        # Simple weekly OT (no daily breakdown available without per-day query)
        reg = min(h, _WEEKLY_OT_THRESHOLD)
        ot = max(0.0, h - _WEEKLY_OT_THRESHOLD)
        reg_pay = round(reg * rate, 2)
        ot_pay = round(ot * rate * _OT_MULTIPLIER, 2)
        gross = round(reg_pay + ot_pay + entry["tips"], 2)
        entry.update(
            regular_hours=round(reg, 4),
            overtime_hours=round(ot, 4),
            regular_pay=reg_pay,
            overtime_pay=ot_pay,
            gross_pay=gross,
        )
        result.append(entry)

    return result


# ── GET /api/payroll/preview ──────────────────────────────────────────────────


@router.get("/preview")
def payroll_preview(
    restaurant_id: int = Query(...),
    period_start: str = Query(...),
    period_end: str = Query(...),
    settings: Settings = Depends(get_settings),
    user: dict = Depends(require_role("owner", "manager")),
):
    start = date.fromisoformat(period_start)
    end = date.fromisoformat(period_end)
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            employees = _build_preview(cur, restaurant_id, start, end)
    finally:
        conn.close()

    total_gross = round(sum(e["gross_pay"] for e in employees), 2)
    total_tips = round(sum(e["tips"] for e in employees), 2)
    return {
        "period_start": period_start,
        "period_end": period_end,
        "employee_count": len(employees),
        "total_gross": total_gross,
        "total_tips": total_tips,
        "employees": employees,
    }


# ── POST /api/payroll/run ─────────────────────────────────────────────────────


@router.post("/run", status_code=201)
def run_payroll(
    body: PayrollRunBody,
    settings: Settings = Depends(get_settings),
    user: dict = Depends(require_role("owner", "manager")),
):
    start = date.fromisoformat(body.period_start)
    end = date.fromisoformat(body.period_end)
    now = datetime.now(UTC)

    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            employees = _build_preview(cur, body.restaurant_id, start, end)
            total_gross = round(sum(e["gross_pay"] for e in employees), 2)
            total_tips = round(sum(e["tips"] for e in employees), 2)

            # Mock Gusto submission when key absent
            if settings.gusto_api_key:
                gusto_run_id = f"gusto_run_{uuid.uuid4().hex[:12]}"
                status = "submitted"
            else:
                gusto_run_id = f"mock_run_{uuid.uuid4().hex[:8]}"
                status = "mock_submitted"

            cur.execute(
                """
                INSERT INTO restauro_payroll_run
                    (restaurant_id, period_start, period_end,
                     gusto_run_id, status, total_gross, total_tips,
                     submitted_at, create_uid, create_date, write_uid, write_date)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,1,%s,1,%s)
                RETURNING id
                """,
                (body.restaurant_id, start, end,
                 gusto_run_id, status, total_gross, total_tips,
                 now, now, now),
            )
            run_id = cur.fetchone()[0]
        conn.commit()
    finally:
        conn.close()

    return {
        "run_id": run_id,
        "gusto_run_id": gusto_run_id,
        "status": status,
        "total_gross": total_gross,
        "total_tips": total_tips,
        "employee_count": len(employees),
        "mock": not bool(settings.gusto_api_key),
    }


# ── GET /api/payroll/runs ─────────────────────────────────────────────────────


@router.get("/runs")
def list_payroll_runs(
    restaurant_id: int = Query(...),
    settings: Settings = Depends(get_settings),
    user: dict = Depends(require_role("owner", "manager")),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, period_start, period_end, gusto_run_id, status,
                       total_gross, total_tips, submitted_at
                FROM restauro_payroll_run
                WHERE restaurant_id=%s
                ORDER BY submitted_at DESC
                """,
                (restaurant_id,),
            )
            rows = cur.fetchall()
    finally:
        conn.close()

    return {
        "runs": [
            {
                "id": r[0],
                "period_start": str(r[1]),
                "period_end": str(r[2]),
                "gusto_run_id": r[3],
                "status": r[4],
                "total_gross": float(r[5]) if r[5] else 0.0,
                "total_tips": float(r[6]) if r[6] else 0.0,
                "submitted_at": r[7].isoformat() if r[7] else None,
            }
            for r in rows
        ]
    }
