"""
Menu intake API endpoints.

POST /api/menu/intake          — submit text or PDF
GET  /api/menu/intake/{id}/status      — poll parse+validate status
GET  /api/menu/intake/{id}/validation  — full validation report
POST /api/menu/intake/{id}/approve     — approve intake → draft version
GET  /api/menus                        — list menu versions for restaurant
POST /api/menus/{id}/activate          — activate a draft version
GET  /api/menus/{id}/qr-code          — QR code PNG
"""

import json
import os
from pathlib import Path

import psycopg2
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import Response

from restauro_api.auth import get_current_user, require_role
from restauro_api.config import Settings, get_settings

router = APIRouter(prefix="/api", tags=["menu"])

# Known JS-rendered / anti-bot platforms that reliably block scraping
_UNSUPPORTED_HOSTS = {
    "toasttab.com",
    "squareup.com",
    "clover.com",
    "opentable.com",
    "yelp.com",
    "doordash.com",
}


def _scrape_url(url: str) -> str | None:
    """Fetch a URL and extract visible menu-like text. Returns None on failure."""
    import re  # noqa: PLC0415
    from urllib.parse import urlparse  # noqa: PLC0415

    import httpx  # noqa: PLC0415
    from bs4 import BeautifulSoup  # noqa: PLC0415

    host = urlparse(url).hostname or ""
    if any(host.endswith(bad) for bad in _UNSUPPORTED_HOSTS):
        return None

    try:
        resp = httpx.get(
            url,
            timeout=10,
            follow_redirects=True,
            headers={"User-Agent": "Restauro-MenuScraper/1.0"},
        )
        resp.raise_for_status()
    except Exception:  # noqa: BLE001
        return None

    soup = BeautifulSoup(resp.text, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header"]):
        tag.decompose()

    text = soup.get_text(separator="\n")
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text if len(text) > 50 else None


# ── DB helper ─────────────────────────────────────────────────────────────────


def _conn(settings: Settings):
    return psycopg2.connect(settings.database_url)


# ── POST /api/menu/intake ──────────────────────────────────────────────────────


@router.post("/menu/intake", status_code=status.HTTP_202_ACCEPTED)
def submit_menu_intake(
    restaurant_id: int = Form(...),
    input_type: str = Form(..., pattern="^(text|pdf|image|url)$"),
    raw_content: str | None = Form(default=None),
    file: UploadFile | None = File(default=None),
    user: dict = Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    """
    Submit a menu as plain text or PDF upload.
    Returns {intake_id, status: 'pending'} immediately;
    parsing happens async via Celery.
    """
    if input_type == "text":
        if not raw_content or not raw_content.strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="raw_content is required for text intake",
            )
        raw_content_url = None

    elif input_type == "pdf":
        if not file:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="file upload required for pdf intake",
            )
        if file.size and file.size > 20 * 1024 * 1024:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="PDF must be ≤ 20 MB",
            )
        upload_dir = Path(settings.upload_dir)
        upload_dir.mkdir(parents=True, exist_ok=True)
        dest = upload_dir / file.filename
        dest.write_bytes(file.file.read())
        raw_content_url = f"file://{dest}"
        raw_content = None

    elif input_type == "image":
        if not file:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="file upload required for image intake",
            )
        if file.size and file.size > 20 * 1024 * 1024:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="Image must be ≤ 20 MB",
            )
        if not file.content_type or not file.content_type.startswith("image/"):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="File must be an image (JPEG, PNG, WebP, etc.)",
            )
        upload_dir = Path(settings.upload_dir)
        upload_dir.mkdir(parents=True, exist_ok=True)
        dest = upload_dir / file.filename
        dest.write_bytes(file.file.read())
        raw_content_url = f"file://{dest}"
        raw_content = None

    else:  # url
        if not raw_content or not raw_content.strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="raw_content (URL) is required for url intake",
            )
        url = raw_content.strip()
        if not url.startswith(("http://", "https://")):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Must be a valid http/https URL",
            )
        scraped = _scrape_url(url)
        if not scraped:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=(
                    "Could not extract menu text from that URL. "
                    "The page may be JS-rendered or protected. "
                    "Try copying the menu text and using 'paste text' instead."
                ),
            )
        raw_content_url = url
        raw_content = scraped

    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM res_users WHERE id = %s", (user["user_id"],))
            if not cur.fetchone():
                cur.execute("SELECT id FROM res_users ORDER BY id LIMIT 1")
                uid = cur.fetchone()[0]
            else:
                uid = user["user_id"]

            from datetime import UTC, datetime  # noqa: PLC0415

            now = datetime.now(UTC)

            cur.execute(
                """
                INSERT INTO restauro_menu_intake
                    (restaurant_id, input_type, raw_content, raw_content_url,
                     status, create_uid, create_date, write_uid, write_date)
                VALUES (%s, %s, %s, %s, 'pending', %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    restaurant_id,
                    input_type,
                    raw_content,
                    raw_content_url,
                    uid,
                    now,
                    uid,
                    now,
                ),
            )
            intake_id = cur.fetchone()[0]
            conn.commit()
    finally:
        conn.close()

    # Dispatch Celery task
    from restauro_api.tasks.menu_intake import parse_menu_intake  # noqa: PLC0415

    task = parse_menu_intake.delay(intake_id)

    # Store celery_task_id
    conn2 = _conn(settings)
    try:
        with conn2.cursor() as cur:
            cur.execute(
                "UPDATE restauro_menu_intake SET celery_task_id = %s WHERE id = %s",
                (task.id, intake_id),
            )
            conn2.commit()
    finally:
        conn2.close()

    return {"intake_id": intake_id, "celery_task_id": task.id, "status": "pending"}


# ── GET /api/menu/intake/{id}/status ──────────────────────────────────────────


@router.get("/menu/intake/{intake_id}/status")
def get_intake_status(
    intake_id: int,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT status, failure_reason, celery_task_id,
                       validation_score, menu_version_id
                FROM restauro_menu_intake WHERE id = %s
                """,
                (intake_id,),
            )
            row = cur.fetchone()
    finally:
        conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="Intake not found")

    (
        intake_status,
        failure_reason,
        celery_task_id,
        validation_score,
        menu_version_id,
    ) = row
    return {
        "intake_id": intake_id,
        "status": intake_status,
        "failure_reason": failure_reason,
        "celery_task_id": celery_task_id,
        "validation_score": validation_score,
        "menu_version_id": menu_version_id,
    }


# ── GET /api/menu/intake/{id}/validation ──────────────────────────────────────


@router.get("/menu/intake/{intake_id}/validation")
def get_intake_validation(
    intake_id: int,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT status, validation_score, validation_flags_json, parsed_json
                FROM restauro_menu_intake WHERE id = %s
                """,
                (intake_id,),
            )
            row = cur.fetchone()
    finally:
        conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="Intake not found")

    intake_status, validation_score, validation_flags_json, parsed_json = row

    flags = json.loads(validation_flags_json) if validation_flags_json else []
    parsed = json.loads(parsed_json) if parsed_json else None

    return {
        "intake_id": intake_id,
        "status": intake_status,
        "score": validation_score,
        "flags": flags,
        "parsed_menu": parsed,
    }


# ── POST /api/menu/intake/{id}/approve ────────────────────────────────────────


@router.post("/menu/intake/{intake_id}/approve", status_code=status.HTTP_201_CREATED)
def approve_intake(
    intake_id: int,
    user: dict = Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    """
    Approve a validated intake → creates a draft menu version populated with
    the parsed categories and items.
    """
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT status, parsed_json, restaurant_id"
                " FROM restauro_menu_intake WHERE id = %s",
                (intake_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Intake not found")

            intake_status, parsed_json, restaurant_id = row
            if intake_status not in ("validated", "approved"):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        "Intake must be in 'validated' status to approve"
                        f" (current: {intake_status})"
                    ),
                )

            parsed = json.loads(parsed_json) if parsed_json else {"categories": []}

            from datetime import UTC, datetime  # noqa: PLC0415

            now = datetime.now(UTC)

            uid = user["user_id"]

            # Create draft menu version
            cur.execute(
                """
                INSERT INTO restauro_menu_version
                    (restaurant_id, name, status,
                     create_uid, create_date, write_uid, write_date)
                VALUES (%s, %s, 'draft', %s, %s, %s, %s)
                RETURNING id
                """,
                (restaurant_id, f"Menu from intake #{intake_id}", uid, now, uid, now),
            )
            version_id = cur.fetchone()[0]

            # Create categories and items
            for cat in parsed.get("categories", []):
                cur.execute(
                    """
                    INSERT INTO restauro_menu_category
                        (menu_version_id, name, display_order,
                         create_uid, create_date, write_uid, write_date)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (
                        version_id,
                        cat["name"],
                        cat.get("display_order", 0),
                        uid,
                        now,
                        uid,
                        now,
                    ),
                )
                cat_id = cur.fetchone()[0]

                for item in cat.get("items", []):
                    cur.execute(
                        """
                        INSERT INTO restauro_menu_item
                            (category_id, name, description, price,
                             allergens_json, dietary_flags_json,
                             create_uid, create_date, write_uid, write_date)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            cat_id,
                            item["name"],
                            item.get("description"),
                            item.get("price"),
                            json.dumps(item.get("allergens", [])),
                            json.dumps(item.get("dietary_flags", [])),
                            uid,
                            now,
                            uid,
                            now,
                        ),
                    )

            # Update intake → approved + link version
            cur.execute(
                """
                UPDATE restauro_menu_intake
                SET status = 'approved', menu_version_id = %s, write_date = %s
                WHERE id = %s
                """,
                (version_id, now, intake_id),
            )

            conn.commit()

    finally:
        conn.close()

    return {"intake_id": intake_id, "menu_version_id": version_id, "status": "approved"}


# ── GET /api/menus ─────────────────────────────────────────────────────────────


@router.get("/menus")
def list_menu_versions(
    restaurant_id: int,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, name, status, effective_from, effective_to,
                       activated_at, create_date
                FROM restauro_menu_version
                WHERE restaurant_id = %s
                ORDER BY create_date DESC
                """,
                (restaurant_id,),
            )
            rows = cur.fetchall()
    finally:
        conn.close()

    return [
        {
            "id": r[0],
            "name": r[1],
            "status": r[2],
            "effective_from": r[3].isoformat() if r[3] else None,
            "effective_to": r[4].isoformat() if r[4] else None,
            "activated_at": r[5].isoformat() if r[5] else None,
            "created_at": r[6].isoformat() if r[6] else None,
        }
        for r in rows
    ]


# ── POST /api/menus/{id}/activate ─────────────────────────────────────────────


@router.post("/menus/{version_id}/activate")
def activate_menu_version(
    version_id: int,
    user: dict = Depends(require_role("owner")),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT restaurant_id, status FROM restauro_menu_version WHERE id = %s",
                (version_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Menu version not found")

            restaurant_id, current_status = row
            if current_status != "draft":
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        "Only draft versions can be activated"
                        f" (current: {current_status})"
                    ),
                )

            from datetime import UTC, datetime  # noqa: PLC0415

            now = datetime.now(UTC)
            uid = user["user_id"]

            # Archive existing active version
            cur.execute(
                """
                UPDATE restauro_menu_version
                SET status = 'archived', effective_to = %s, write_date = %s
                WHERE restaurant_id = %s AND status = 'active'
                RETURNING id
                """,
                (now, now, restaurant_id),
            )
            archived_id = cur.fetchone()

            # Activate target version
            cur.execute(
                """
                UPDATE restauro_menu_version
                SET status = 'active', effective_from = %s,
                    activated_by = %s, activated_at = %s, write_date = %s
                WHERE id = %s
                """,
                (now, uid, now, now, version_id),
            )

            # Audit log
            cur.execute("SELECT id FROM res_users WHERE id = %s", (uid,))
            if not cur.fetchone():
                cur.execute("SELECT id FROM res_users ORDER BY id LIMIT 1")
                uid = cur.fetchone()[0]

            cur.execute(
                """
                INSERT INTO restauro_audit_log
                    (user_id, action, target_model, target_id, reason,
                     restaurant_id, timestamp,
                     create_uid, create_date, write_uid, write_date)
                VALUES (%s, 'activate_menu_version', 'restauro.menu_version', %s,
                        'Menu version activated via API', %s, %s, %s, %s, %s, %s)
                """,
                (uid, version_id, restaurant_id, now, uid, now, uid, now),
            )
            conn.commit()
    finally:
        conn.close()

    return {
        "version_id": version_id,
        "status": "active",
        "archived_version_id": archived_id[0] if archived_id else None,
    }


# ── GET /api/menus/{id}/qr-code ───────────────────────────────────────────────


@router.get("/menus/{version_id}/qr-code")
def get_qr_code(
    version_id: int,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT r.restaurant_slug
                FROM restauro_menu_version v
                JOIN restauro_restaurant r ON r.id = v.restaurant_id
                WHERE v.id = %s
                """,
                (version_id,),
            )
            row = cur.fetchone()
    finally:
        conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="Menu version not found")

    slug = row[0]
    base_url = os.getenv("PUBLIC_BASE_URL", "http://localhost:18001")
    menu_url = f"{base_url}/menu/{slug}"

    import io  # noqa: PLC0415

    import qrcode  # noqa: PLC0415
    from PIL import Image  # noqa: PLC0415

    qr = qrcode.QRCode(box_size=10, border=4)
    qr.add_data(menu_url)
    qr.make(fit=True)
    img: Image.Image = qr.make_image(fill_color="black", back_color="white")

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)

    return Response(
        content=buf.read(),
        media_type="image/png",
        headers={"Content-Disposition": f'attachment; filename="menu-{slug}.png"'},
    )
