"""
Public QR menu — no auth required.
GET /menu/{slug}  → server-rendered mobile menu page.
"""

import json
from pathlib import Path

import psycopg2
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from restauro_api.config import get_settings

router = APIRouter(tags=["public"])

_TEMPLATES_DIR = Path(__file__).parent.parent / "templates"
templates = Jinja2Templates(directory=str(_TEMPLATES_DIR))


@router.get("/menu/{slug}", response_class=HTMLResponse, include_in_schema=False)
def public_menu(slug: str, request: Request):
    settings = get_settings()
    conn = psycopg2.connect(settings.database_url)
    try:
        with conn.cursor() as cur:
            # Find restaurant by slug
            cur.execute(
                "SELECT id, name FROM restauro_restaurant WHERE restaurant_slug = %s",
                (slug,),
            )
            restaurant = cur.fetchone()
            if not restaurant:
                raise HTTPException(status_code=404, detail="Restaurant not found")

            restaurant_id, restaurant_name = restaurant

            # Find active menu version
            cur.execute(
                """
                SELECT id, name FROM restauro_menu_version
                WHERE restaurant_id = %s AND status = 'active'
                LIMIT 1
                """,
                (restaurant_id,),
            )
            version = cur.fetchone()
            if not version:
                raise HTTPException(
                    status_code=404, detail="No active menu for this restaurant"
                )

            version_id, version_name = version

            # Load categories
            cur.execute(
                """
                SELECT id, name, display_order
                FROM restauro_menu_category
                WHERE menu_version_id = %s
                ORDER BY display_order, name
                """,
                (version_id,),
            )
            categories_raw = cur.fetchall()

            categories = []
            for cat_id, cat_name, _ in categories_raw:
                cur.execute(
                    """
                    SELECT name, description, price, allergens_json, dietary_flags_json
                    FROM restauro_menu_item
                    WHERE category_id = %s
                    ORDER BY name
                    """,
                    (cat_id,),
                )
                items = [
                    {
                        "name": r[0],
                        "description": r[1],
                        "price": r[2],
                        "allergens": json.loads(r[3]) if r[3] else [],
                        "dietary_flags": json.loads(r[4]) if r[4] else [],
                    }
                    for r in cur.fetchall()
                ]
                categories.append({"name": cat_name, "items": items})
    finally:
        conn.close()

    return templates.TemplateResponse(
        request=request,
        name="public_menu.html",
        context={
            "restaurant_name": restaurant_name,
            "version_name": version_name,
            "categories": categories,
            "slug": slug,
        },
    )
