"""
Finance — Build 9.

GET  /api/finance/dashboard     — today's financial snapshot
GET  /api/finance/pnl           — P&L for a date range
GET  /api/finance/cash-flow     — 30/60/90-day cash flow projection
GET  /api/finance/cogs-variance — actual vs. theoretical COGS
POST /api/finance/obligations   — create a recurring financial obligation
GET  /api/finance/obligations   — list upcoming obligations
"""

from datetime import UTC, date, datetime, timedelta

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from restauro_api.auth import require_role
from restauro_api.config import Settings, get_settings
from restauro_api.routers.pos import _conn

router = APIRouter(prefix="/api/finance", tags=["finance"])


# ── schemas ───────────────────────────────────────────────────────────────────


class ObligationBody(BaseModel):
    restaurant_id: int
    obligation_type: str = "rent"
    counterparty: str
    amount: float
    frequency: str = "monthly"  # monthly | weekly | annual
    due_day: int = 1
    start_date: str | None = None
    end_date: str | None = None
    escalation_pct: float = 0.0


# ── helpers ───────────────────────────────────────────────────────────────────


def _pnl_query(cur, restaurant_id: int, start: date, end: date) -> dict:
    """Aggregate closed-order revenue for a date range from journal batches."""
    cur.execute(
        """
        SELECT
            COALESCE(SUM(gross_total), 0),
            COALESCE(SUM(cash_total),  0),
            COALESCE(SUM(card_total),  0),
            COALESCE(SUM(tax_total),   0)
        FROM restauro_journal_entry_batch
        WHERE restaurant_id = %s
          AND batch_date >= %s
          AND batch_date <= %s
        """,
        (restaurant_id, start, end),
    )
    row = cur.fetchone()
    gross, cash, card, tax = (float(v) for v in row)
    net = gross - tax
    return {
        "gross_revenue": gross,
        "net_revenue": net,
        "cash_revenue": cash,
        "card_revenue": card,
        "tax_collected": tax,
    }


def _cogs_for_range(cur, restaurant_id: int, start: date, end: date) -> float:
    """Sum theoretical COGS snapshots whose week falls within the range."""
    cur.execute(
        """
        SELECT COALESCE(SUM(actual_cost), 0)
        FROM restauro_cogs_variance_snapshot
        WHERE restaurant_id = %s
          AND week_start >= %s
          AND week_start <= %s
        """,
        (restaurant_id, start, end),
    )
    return float(cur.fetchone()[0])


def _upcoming_obligations(  # noqa: E501
    cur, restaurant_id: int, from_date: date, days: int
) -> list[dict]:
    """Return obligation occurrences within [from_date, from_date+days]."""
    to_date = from_date + timedelta(days=days)
    cur.execute(
        """
        SELECT obligation_type, counterparty, amount, frequency, due_day,
               start_date, end_date
        FROM restauro_financial_obligation
        WHERE restaurant_id = %s
          AND (start_date IS NULL OR start_date <= %s)
          AND (end_date   IS NULL OR end_date   >= %s)
        """,
        (restaurant_id, to_date, from_date),
    )
    rows = cur.fetchall()
    occurrences: list[dict] = []
    for obl_type, counterparty, amount, freq, due_day, start, end in rows:
        # generate occurrence dates in the window
        if freq == "monthly":
            d = from_date.replace(day=1)
            while d <= to_date:
                try:
                    occ = d.replace(day=due_day)
                except ValueError:
                    next_month = (d.replace(day=1) + timedelta(days=32)).replace(day=1)
                    occ = next_month - timedelta(days=1)
                if from_date <= occ <= to_date:
                    if (start is None or occ >= start) and (end is None or occ <= end):
                        occurrences.append(
                            {
                                "due_date": occ.isoformat(),
                                "type": obl_type,
                                "counterparty": counterparty,
                                "amount": float(amount),
                                "frequency": freq,
                            }
                        )
                d = (d.replace(day=1) + timedelta(days=32)).replace(day=1)
        elif freq == "weekly":
            occ = from_date
            while occ <= to_date:
                if (start is None or occ >= start) and (end is None or occ <= end):
                    occurrences.append(
                        {
                            "due_date": occ.isoformat(),
                            "type": obl_type,
                            "counterparty": counterparty,
                            "amount": float(amount),
                            "frequency": freq,
                        }
                    )
                occ += timedelta(weeks=1)
        elif freq == "annual":
            if start:
                occ = start.replace(year=from_date.year)
                if from_date <= occ <= to_date:
                    occurrences.append(
                        {
                            "due_date": occ.isoformat(),
                            "type": obl_type,
                            "counterparty": counterparty,
                            "amount": float(amount),
                            "frequency": freq,
                        }
                    )
    occurrences.sort(key=lambda x: x["due_date"])
    return occurrences


# ── GET /api/finance/dashboard ────────────────────────────────────────────────


@router.get("/dashboard")
def finance_dashboard(
    restaurant_id: int = Query(...),
    settings: Settings = Depends(get_settings),
    user: dict = Depends(require_role("owner", "manager")),
):
    rid = restaurant_id
    today = datetime.now(UTC).date()
    yesterday = today - timedelta(days=1)

    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            # today's live totals from orders (closed today)
            cur.execute(
                """
                SELECT
                    COALESCE(SUM(total), 0)         AS gross,
                    COALESCE(SUM(tax), 0)            AS tax,
                    COALESCE(SUM(tip), 0)            AS tips,
                    COALESCE(SUM(discount_amount),0) AS discounts,
                    COUNT(*) FILTER (WHERE payment_method = 'cash')  AS cash_orders,
                    COUNT(*) FILTER (WHERE payment_method != 'cash') AS card_orders
                FROM restauro_order
                WHERE restaurant_id = %s
                  AND status = 'closed'
                  AND DATE(write_date AT TIME ZONE 'UTC') = %s
                """,
                (rid, today),
            )
            row = cur.fetchone()
            gross, tax, tips, discounts, cash_orders, card_orders = row
            gross = float(gross)
            tax = float(tax)
            tips = float(tips)
            discounts = float(discounts)

            # prior day for comparison
            cur.execute(
                """
                SELECT COALESCE(SUM(total), 0)
                FROM restauro_order
                WHERE restaurant_id = %s
                  AND status = 'closed'
                  AND DATE(write_date AT TIME ZONE 'UTC') = %s
                """,
                (rid, yesterday),
            )
            prior_gross = float(cur.fetchone()[0])

            # order count
            cur.execute(
                """
                SELECT COUNT(*) FROM restauro_order
                WHERE restaurant_id = %s
                  AND status = 'closed'
                  AND DATE(write_date AT TIME ZONE 'UTC') = %s
                """,
                (rid, today),
            )
            order_count = cur.fetchone()[0]

    finally:
        conn.close()

    net = gross - tax - discounts
    vs_prior = round(gross - prior_gross, 2)
    vs_prior_pct = round((vs_prior / prior_gross * 100) if prior_gross else 0, 1)

    return {
        "date": today.isoformat(),
        "gross_sales": gross,
        "net_sales": net,
        "tax_collected": tax,
        "tips": tips,
        "discounts": discounts,
        "order_count": order_count,
        "vs_prior_day": vs_prior,
        "vs_prior_day_pct": vs_prior_pct,
        "cash_orders": cash_orders,
        "card_orders": card_orders,
    }


# ── GET /api/finance/pnl ──────────────────────────────────────────────────────


@router.get("/pnl")
def finance_pnl(
    restaurant_id: int = Query(...),
    period: str = Query("month", pattern="^(week|month|quarter|ytd)$"),
    settings: Settings = Depends(get_settings),
    user: dict = Depends(require_role("owner", "manager")),
):
    rid = restaurant_id
    today = datetime.now(UTC).date()

    if period == "week":
        start = today - timedelta(days=today.weekday())
        prior_start = start - timedelta(weeks=1)
        prior_end = start - timedelta(days=1)
    elif period == "month":
        start = today.replace(day=1)
        prev_month = (start - timedelta(days=1)).replace(day=1)
        prior_start = prev_month
        prior_end = start - timedelta(days=1)
    elif period == "quarter":
        q = (today.month - 1) // 3
        start = date(today.year, q * 3 + 1, 1)
        prev_q_end_month = (start - timedelta(days=1)).replace(day=1)
        prev_q_num = (prev_q_end_month.month - 1) // 3
        prev_q_start = date(prev_q_end_month.year, prev_q_num * 3 + 1, 1)
        prior_start = prev_q_start
        prior_end = start - timedelta(days=1)
    else:  # ytd
        start = today.replace(month=1, day=1)
        prior_start = date(today.year - 1, 1, 1)
        prior_end = date(today.year - 1, 12, 31)

    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            current = _pnl_query(cur, rid, start, today)
            prior = _pnl_query(cur, rid, prior_start, prior_end)
            cogs = _cogs_for_range(cur, rid, start, today)

            # obligations in period (expenses)
            cur.execute(
                """
                SELECT COALESCE(SUM(amount), 0)
                FROM restauro_financial_obligation
                WHERE restaurant_id = %s
                  AND (start_date IS NULL OR start_date <= %s)
                  AND (end_date   IS NULL OR end_date   >= %s)
                  AND frequency = 'monthly'
                """,
                (rid, today, start),
            )
            monthly_opex = float(cur.fetchone()[0])

            # revenue by day for chart
            cur.execute(
                """
                SELECT batch_date, gross_total
                FROM restauro_journal_entry_batch
                WHERE restaurant_id = %s
                  AND batch_date >= %s
                  AND batch_date <= %s
                ORDER BY batch_date
                """,
                (rid, start, today),
            )
            daily_rows = cur.fetchall()
    finally:
        conn.close()

    gross_profit = current["net_revenue"] - cogs
    net_income = gross_profit - monthly_opex

    return {
        "period": period,
        "start": start.isoformat(),
        "end": today.isoformat(),
        "current": {
            **current,
            "cogs": cogs,
            "gross_profit": gross_profit,
            "opex": monthly_opex,
            "net_income": net_income,
        },
        "prior": prior,
        "daily_revenue": [
            {"date": str(r[0]), "gross": float(r[1])} for r in daily_rows
        ],
    }


# ── GET /api/finance/cash-flow ────────────────────────────────────────────────


@router.get("/cash-flow")
def finance_cash_flow(
    restaurant_id: int = Query(...),
    days: int = Query(90, ge=30, le=90),
    settings: Settings = Depends(get_settings),
    user: dict = Depends(require_role("owner", "manager")),
):
    rid = restaurant_id
    today = datetime.now(UTC).date()

    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            # trailing 4-week average daily revenue
            four_weeks_ago = today - timedelta(weeks=4)
            cur.execute(
                """
                SELECT COALESCE(AVG(gross_total), 0)
                FROM restauro_journal_entry_batch
                WHERE restaurant_id = %s
                  AND batch_date >= %s
                  AND batch_date < %s
                """,
                (rid, four_weeks_ago, today),
            )
            avg_daily = float(cur.fetchone()[0])

            # current balance estimate from today totals
            cur.execute(
                """
                SELECT COALESCE(SUM(total), 0)
                FROM restauro_order
                WHERE restaurant_id = %s
                  AND status = 'closed'
                  AND DATE(write_date AT TIME ZONE 'UTC') = %s
                """,
                (rid, today),
            )
            cash_on_hand = float(cur.fetchone()[0])

            obligations = _upcoming_obligations(cur, rid, today, days)
    finally:
        conn.close()

    # build daily projection
    obl_by_date: dict[str, float] = {}
    for o in obligations:
        obl_by_date[o["due_date"]] = obl_by_date.get(o["due_date"], 0) + o["amount"]

    projection: list[dict] = []
    running = cash_on_hand
    for i in range(1, days + 1):
        d = today + timedelta(days=i)
        inflow = avg_daily
        outflow = obl_by_date.get(d.isoformat(), 0.0)
        running = running + inflow - outflow
        projection.append(
            {
                "date": d.isoformat(),
                "inflow": round(inflow, 2),
                "outflow": round(outflow, 2),
                "balance": round(running, 2),
            }
        )

    return {
        "start_date": today.isoformat(),
        "days": days,
        "avg_daily_revenue": round(avg_daily, 2),
        "cash_on_hand": round(cash_on_hand, 2),
        "upcoming_obligations": obligations,
        "projection": projection,
    }


# ── GET /api/finance/cogs-variance ────────────────────────────────────────────


@router.get("/cogs-variance")
def finance_cogs_variance(
    restaurant_id: int = Query(...),
    weeks: int = Query(4, ge=1, le=52),
    settings: Settings = Depends(get_settings),
    user: dict = Depends(require_role("owner", "manager")),
):
    rid = restaurant_id
    today = datetime.now(UTC).date()
    since = today - timedelta(weeks=weeks)

    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT week_start, ingredient_name, theoretical_cost,
                       actual_cost, variance_pct, flagged
                FROM restauro_cogs_variance_snapshot
                WHERE restaurant_id = %s
                  AND week_start >= %s
                ORDER BY week_start DESC, ABS(variance_pct) DESC
                """,
                (rid, since),
            )
            rows = cur.fetchall()
    finally:
        conn.close()

    return {
        "weeks": weeks,
        "since": since.isoformat(),
        "snapshots": [
            {
                "week_start": str(r[0]),
                "ingredient_name": r[1],
                "theoretical_cost": float(r[2]),
                "actual_cost": float(r[3]),
                "variance_pct": float(r[4]),
                "flagged": r[5],
                "severity": (
                    "red" if abs(float(r[4])) > 10
                    else "orange" if abs(float(r[4])) > 5
                    else "ok"
                ),
            }
            for r in rows
        ],
    }


# ── POST /api/finance/obligations ─────────────────────────────────────────────


@router.post("/obligations", status_code=201)
def create_obligation(
    body: ObligationBody,
    settings: Settings = Depends(get_settings),
    user: dict = Depends(require_role("owner", "manager")),
):
    rid = body.restaurant_id
    now = datetime.now(UTC)

    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO restauro_financial_obligation
                    (restaurant_id, obligation_type, counterparty, amount,
                     frequency, due_day, start_date, end_date, escalation_pct,
                     create_uid, create_date, write_uid, write_date)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,1,%s,1,%s)
                RETURNING id
                """,
                (
                    rid,
                    body.obligation_type,
                    body.counterparty,
                    body.amount,
                    body.frequency,
                    body.due_day,
                    body.start_date,
                    body.end_date,
                    body.escalation_pct,
                    now,
                    now,
                ),
            )
            new_id = cur.fetchone()[0]
        conn.commit()
    finally:
        conn.close()

    return {
        "id": new_id,
        "obligation_type": body.obligation_type,
        "counterparty": body.counterparty,
        "amount": body.amount,
        "frequency": body.frequency,
    }


# ── GET /api/finance/obligations ──────────────────────────────────────────────


@router.get("/obligations")
def list_obligations(
    restaurant_id: int = Query(...),
    days: int = Query(90, ge=1, le=365),
    settings: Settings = Depends(get_settings),
    user: dict = Depends(require_role("owner", "manager")),
):
    rid = restaurant_id
    today = datetime.now(UTC).date()

    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            occurrences = _upcoming_obligations(cur, rid, today, days)
            cur.execute(
                """
                SELECT id, obligation_type, counterparty, amount, frequency,
                       due_day, start_date, end_date, escalation_pct
                FROM restauro_financial_obligation
                WHERE restaurant_id = %s
                ORDER BY id
                """,
                (rid,),
            )
            all_rows = cur.fetchall()
    finally:
        conn.close()

    return {
        "obligations": [
            {
                "id": r[0],
                "type": r[1],
                "counterparty": r[2],
                "amount": float(r[3]),
                "frequency": r[4],
                "due_day": r[5],
                "start_date": str(r[6]) if r[6] else None,
                "end_date": str(r[7]) if r[7] else None,
                "escalation_pct": float(r[8]),
            }
            for r in all_rows
        ],
        "upcoming": occurrences,
    }
