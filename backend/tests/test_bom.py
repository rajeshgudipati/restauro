"""
Build 3 — BOM extraction + chef review tests.

Unit tests: unit_normalizer, _local_bom_extract, food cost math.
Integration tests: BOM API endpoints via TestClient.
"""
import os
from unittest.mock import MagicMock, patch

import psycopg2
import pytest
from fastapi.testclient import TestClient

from restauro_api import auth as auth_lib
from restauro_api.agents.bom_extractor import _local_bom_extract
from restauro_api.agents.unit_normalizer import convert_to_canonical, normalize_unit
from restauro_api.config import Settings, get_settings
from restauro_api.main import app

_DB_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://odoo:odoo@localhost:35432/restauro_dev",
)

_TEST_SETTINGS = Settings(
    database_url=_DB_URL,
    jwt_secret="test-jwt-secret-do-not-use-in-production",
    odoo_url="http://localhost:8069",
    redis_url=os.environ.get("REDIS_URL", "redis://localhost:36379/0"),
    anthropic_api_key="",
)


def _headers(role: str) -> dict[str, str]:
    token = auth_lib.create_access_token(
        {"sub": f"{role}@test", "user_id": 1, "name": f"Test {role}", "role": role},
        _TEST_SETTINGS,
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module")
def client(bootstrap_tables):
    app.dependency_overrides[get_settings] = lambda: _TEST_SETTINGS
    with TestClient(app, raise_server_exceptions=True) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture(scope="module")
def menu_version_with_items(bootstrap_tables):
    """Create a restaurant, version, category, and 3 menu items."""
    conn = psycopg2.connect(_DB_URL)
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO restauro_restaurant
                (name, restaurant_slug, timezone,
                 create_uid, create_date, write_uid, write_date)
            VALUES ('BOM Test Restaurant', 'bom-test-slug', 'UTC',
                    1, NOW(), 1, NOW())
            ON CONFLICT (restaurant_slug) DO UPDATE SET name = EXCLUDED.name
            RETURNING id
            """
        )
        rid = cur.fetchone()[0]

        cur.execute(
            """
            INSERT INTO restauro_menu_version
                (name, restaurant_id, status,
                 create_uid, create_date, write_uid, write_date)
            VALUES ('BOM Test Menu', %s, 'draft', 1, NOW(), 1, NOW())
            RETURNING id
            """,
            (rid,),
        )
        vid = cur.fetchone()[0]

        cur.execute(
            """
            INSERT INTO restauro_menu_category
                (menu_version_id, name, display_order,
                 create_uid, create_date, write_uid, write_date)
            VALUES (%s, 'Mains', 10, 1, NOW(), 1, NOW())
            RETURNING id
            """,
            (vid,),
        )
        cat_id = cur.fetchone()[0]

        item_ids = []
        for item_name, price in [
            ("Grilled Salmon", 28.0),
            ("Caesar Salad", 14.0),
            ("Chicken Parmesan", 22.0),
        ]:
            cur.execute(
                """
                INSERT INTO restauro_menu_item
                    (category_id, name, price,
                     create_uid, create_date, write_uid, write_date)
                VALUES (%s, %s, %s, 1, NOW(), 1, NOW())
                RETURNING id
                """,
                (cat_id, item_name, price),
            )
            item_ids.append(cur.fetchone()[0])

    conn.close()
    return {"version_id": vid, "restaurant_id": rid, "item_ids": item_ids}


# ── Unit tests: unit normalizer ───────────────────────────────────────────────

def test_normalize_canonical_units():
    assert normalize_unit("g") == "g"
    assert normalize_unit("ml") == "ml"
    assert normalize_unit("each") == "each"
    assert normalize_unit("portion") == "portion"


def test_normalize_weight_units():
    assert normalize_unit("oz") == "g"
    assert normalize_unit("lb") == "g"
    assert normalize_unit("kg") == "g"
    assert normalize_unit("ounces") == "g"


def test_normalize_volume_units():
    assert normalize_unit("cup") == "ml"
    assert normalize_unit("tbsp") == "ml"
    assert normalize_unit("tsp") == "ml"
    assert normalize_unit("fl_oz") == "ml"
    assert normalize_unit("L") == "ml"


def test_normalize_count_units():
    assert normalize_unit("piece") == "each"
    assert normalize_unit("clove") == "each"
    assert normalize_unit("slice") == "each"


def test_normalize_unknown_unit():
    assert normalize_unit("pinch") == "each"
    assert normalize_unit("handful") == "each"
    assert normalize_unit("some weird unit") == "each"


def test_convert_oz_to_g():
    qty, unit = convert_to_canonical(8.0, "oz")
    assert unit == "g"
    assert abs(qty - 226.796) < 0.01


def test_convert_cup_to_ml():
    qty, unit = convert_to_canonical(1.0, "cup")
    assert unit == "ml"
    assert abs(qty - 236.588) < 0.1


def test_convert_unknown_unit_passthrough():
    qty, unit = convert_to_canonical(2.0, "pinch")
    assert unit == "each"
    assert qty == 2.0


# ── Unit tests: local BOM extractor ──────────────────────────────────────────

def test_local_bom_extract_salmon():
    items = [{"id": 1, "name": "Grilled Salmon",
              "description": "Fresh Atlantic salmon"}]
    result = _local_bom_extract(items)
    assert len(result) == 1
    assert result[0]["menu_item_id"] == 1
    assert len(result[0]["ingredients"]) >= 1
    assert all(
        ln["unit"] in ("g", "ml", "each", "portion")
        for ln in result[0]["ingredients"]
    )


def test_local_bom_extract_salad():
    items = [{"id": 2, "name": "Caesar Salad", "description": None}]
    result = _local_bom_extract(items)
    assert result[0]["menu_item_id"] == 2
    assert any(
        "green" in ln["name"].lower() or "salad" in ln["name"].lower()
        for ln in result[0]["ingredients"]
    )


def test_local_bom_extract_generic_fallback():
    items = [{"id": 3, "name": "Mystery Dish", "description": None}]
    result = _local_bom_extract(items)
    assert len(result[0]["ingredients"]) >= 1
    assert result[0]["ingredients"][0]["confidence"] <= 0.5


def test_local_bom_extract_all_have_valid_confidence():
    items = [
        {"id": i, "name": n, "description": None}
        for i, n in enumerate(["Pasta Carbonara", "Fish Tacos", "Veggie Burger"])
    ]
    result = _local_bom_extract(items)
    for item_bom in result:
        for line in item_bom["ingredients"]:
            assert 0.0 <= line["confidence"] <= 1.0
            assert line["quantity_per_portion"] > 0


# ── Integration tests: BOM API endpoints ─────────────────────────────────────

def test_trigger_extraction_returns_202(client, menu_version_with_items):
    vid = menu_version_with_items["version_id"]
    with patch("restauro_api.agents.bom_extractor.extract_bom") as mock_task:
        mock_task.delay.return_value = MagicMock(id="fake-task-id")
        resp = client.post(f"/api/bom/{vid}/extract", headers=_headers("chef"))
    assert resp.status_code == 202
    body = resp.json()
    assert body["menu_version_id"] == vid
    assert body["status"] == "running"
    assert "run_id" in body


def test_trigger_extraction_requires_auth(client, menu_version_with_items):
    vid = menu_version_with_items["version_id"]
    resp = client.post(f"/api/bom/{vid}/extract")
    assert resp.status_code in (401, 403)


def test_get_bom_returns_structure(client, menu_version_with_items):
    vid = menu_version_with_items["version_id"]
    resp = client.get(f"/api/bom/{vid}", headers=_headers("owner"))
    assert resp.status_code == 200
    body = resp.json()
    assert body["menu_version_id"] == vid
    assert "lines" in body
    assert "total_lines" in body
    assert "confirmed_lines" in body


def test_get_bom_404_unknown_version(client):
    resp = client.get("/api/bom/999999", headers=_headers("owner"))
    assert resp.status_code == 404


def _seed_bom_line(version_id: int, item_id: int, confidence: float = 0.9) -> int:
    conn = psycopg2.connect(_DB_URL)
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO restauro_menu_bom_line
                (menu_version_id, menu_item_id, ingredient_name,
                 quantity_per_portion, unit, wastage_factor,
                 net_quantity_per_portion, ai_confidence, chef_confirmed,
                 create_uid, create_date, write_uid, write_date)
            VALUES (%s, %s, 'Test Ingredient', 100.0, 'g', 1.0, 100.0,
                    %s, false, 1, NOW(), 1, NOW())
            RETURNING id
            """,
            (version_id, item_id, confidence),
        )
        lid = cur.fetchone()[0]
    conn.close()
    return lid


def test_confirm_bom_line(client, menu_version_with_items):
    vid = menu_version_with_items["version_id"]
    iid = menu_version_with_items["item_ids"][0]
    lid = _seed_bom_line(vid, iid)

    resp = client.post(f"/api/bom/lines/{lid}/confirm", headers=_headers("chef"))
    assert resp.status_code == 200
    assert resp.json()["chef_confirmed"] is True


def test_confirm_nonexistent_line(client):
    resp = client.post("/api/bom/lines/999999/confirm", headers=_headers("chef"))
    assert resp.status_code == 404


def test_update_bom_line(client, menu_version_with_items):
    vid = menu_version_with_items["version_id"]
    iid = menu_version_with_items["item_ids"][1]
    lid = _seed_bom_line(vid, iid, confidence=0.7)

    resp = client.put(
        f"/api/bom/lines/{lid}",
        json={"quantity_per_portion": 150.0, "unit": "g"},
        headers=_headers("chef"),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["quantity_per_portion"] == 150.0
    assert body["unit"] == "g"
    assert body["chef_confirmed"] is True


def test_update_bom_line_unit_normalization(client, menu_version_with_items):
    vid = menu_version_with_items["version_id"]
    iid = menu_version_with_items["item_ids"][2]
    lid = _seed_bom_line(vid, iid, confidence=0.6)

    resp = client.put(
        f"/api/bom/lines/{lid}",
        json={"quantity_per_portion": 4.0, "unit": "oz"},
        headers=_headers("chef"),
    )
    assert resp.status_code == 200
    # oz is normalized to g
    assert resp.json()["unit"] == "g"


def test_delete_bom_line(client, menu_version_with_items):
    vid = menu_version_with_items["version_id"]
    iid = menu_version_with_items["item_ids"][0]
    lid = _seed_bom_line(vid, iid, confidence=0.4)

    resp = client.delete(f"/api/bom/lines/{lid}", headers=_headers("chef"))
    assert resp.status_code == 204

    # Verify it's gone
    resp2 = client.delete(f"/api/bom/lines/{lid}", headers=_headers("chef"))
    assert resp2.status_code == 404


def test_confirm_all_high_confidence(client, menu_version_with_items):
    vid = menu_version_with_items["version_id"]
    iid = menu_version_with_items["item_ids"][0]

    # Seed high and low confidence lines
    _seed_bom_line(vid, iid, confidence=0.95)
    _seed_bom_line(vid, iid, confidence=0.90)
    _seed_bom_line(vid, iid, confidence=0.40)

    resp = client.post(
        f"/api/bom/{vid}/confirm-all-high-confidence",
        headers=_headers("owner"),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["confirmed_count"] >= 2


def test_food_cost_endpoint(client, menu_version_with_items):
    iid = menu_version_with_items["item_ids"][0]
    resp = client.get(f"/api/menu-items/{iid}/cost", headers=_headers("owner"))
    assert resp.status_code == 200
    body = resp.json()
    assert body["item_id"] == iid
    assert "total_food_cost" in body
    assert "food_cost_pct" in body
    assert "bom_lines" in body


def test_food_cost_404_unknown_item(client):
    resp = client.get("/api/menu-items/999999/cost", headers=_headers("owner"))
    assert resp.status_code == 404


def test_run_status_not_started(client, bootstrap_tables):
    # A fresh version with no extraction run
    conn = psycopg2.connect(_DB_URL)
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO restauro_menu_version
                (name, restaurant_id, status,
                 create_uid, create_date, write_uid, write_date)
            VALUES ('No Run Version', 1, 'draft', 1, NOW(), 1, NOW())
            RETURNING id
            """
        )
        vid = cur.fetchone()[0]
    conn.close()

    resp = client.get(f"/api/bom/{vid}/run-status", headers=_headers("owner"))
    assert resp.status_code == 200
    assert resp.json()["status"] == "not_started"


# ── Integration test: Celery BOM task ────────────────────────────────────────

def test_extract_bom_task_end_to_end(bootstrap_tables, menu_version_with_items):
    from restauro_api.agents.bom_extractor import extract_bom  # noqa: PLC0415

    vid = menu_version_with_items["version_id"]

    conn = psycopg2.connect(_DB_URL)
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO restauro_bom_extraction_run
                (menu_version_id, started_at, status,
                 create_uid, create_date, write_uid, write_date)
            VALUES (%s, NOW(), 'running', 1, NOW(), 1, NOW())
            RETURNING id
            """,
            (vid,),
        )
        run_id = cur.fetchone()[0]
    conn.close()

    result = extract_bom.apply(args=[vid, run_id]).get()
    assert result["status"] == "completed"
    assert result["lines_created"] > 0

    conn = psycopg2.connect(_DB_URL)
    with conn.cursor() as cur:
        cur.execute(
            "SELECT COUNT(*) FROM restauro_menu_bom_line WHERE menu_version_id = %s",
            (vid,),
        )
        count = cur.fetchone()[0]
    conn.close()
    assert count > 0
