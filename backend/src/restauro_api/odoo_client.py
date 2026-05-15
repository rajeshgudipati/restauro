"""Thin XML-RPC wrapper for Odoo 17."""

import xmlrpc.client
from functools import cached_property

from restauro_api.config import Settings


class OdooClient:
    def __init__(self, settings: Settings, db: str | None = None) -> None:
        self._url = settings.odoo_url
        self._db = db or settings.odoo_db

    @cached_property
    def _common(self) -> xmlrpc.client.ServerProxy:
        return xmlrpc.client.ServerProxy(f"{self._url}/xmlrpc/2/common")

    @cached_property
    def _object(self) -> xmlrpc.client.ServerProxy:
        return xmlrpc.client.ServerProxy(f"{self._url}/xmlrpc/2/object")

    def authenticate(self, login: str, password: str) -> int | None:
        """Return Odoo uid on success, None on failure."""
        try:
            uid = self._common.authenticate(self._db, login, password, {})
            return uid if uid else None
        except Exception:
            return None

    def ping(self) -> bool:
        """Return True if Odoo XML-RPC is reachable."""
        try:
            self._common.version()
            return True
        except Exception:
            return False

    def search_read(
        self,
        uid: int,
        password: str,
        model: str,
        domain: list,
        fields: list[str],
        limit: int = 100,
    ) -> list[dict]:
        return self._object.execute_kw(
            self._db,
            uid,
            password,
            model,
            "search_read",
            [domain],
            {"fields": fields, "limit": limit},
        )

    def create(self, uid: int, password: str, model: str, values: dict) -> int:
        return self._object.execute_kw(
            self._db, uid, password, model, "create", [values]
        )

    def write(
        self, uid: int, password: str, model: str, ids: list[int], values: dict
    ) -> bool:
        return self._object.execute_kw(
            self._db, uid, password, model, "write", [ids, values]
        )

    def get_user_groups(self, uid: int, password: str) -> list[str]:
        """Return list of Restauro group xml_ids the user belongs to."""
        groups = self.search_read(
            uid,
            password,
            "res.groups",
            [("users", "in", [uid]), ("category_id.name", "=", "Restauro")],
            ["full_name"],
            limit=10,
        )
        return [g["full_name"] for g in groups]
