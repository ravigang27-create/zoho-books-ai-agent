from __future__ import annotations

import re
from typing import Any

import httpx

from app.config import Settings
from app.demo_store import DemoZohoBooksStore
from app.zoho_oauth import ZohoOAuthManager

_ALLOWED_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE"}
_SAFE_PATH_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_\-/]*$")


def sanitize_zoho_path(path: str) -> str:
    """Ensure API path is strictly relative to /books/v3/ with no traversal or SSRF."""
    p = path.strip()
    if p.startswith("/books/v3/"):
        p = p[len("/books/v3/"):]
    p = p.lstrip("/").split("?")[0]
    if ".." in p or "://" in p or not _SAFE_PATH_RE.match(p):
        raise ValueError(f"Invalid Zoho Books API path: {path!r}")
    return p


class ZohoBooksClient:
    """Async client for Zoho Books v3 API (live India/global or demo store)."""

    def __init__(self, settings: Settings, oauth: ZohoOAuthManager) -> None:
        self.settings = settings
        self.oauth = oauth
        self.demo = DemoZohoBooksStore()

    @property
    def is_demo(self) -> bool:
        return self.settings.demo_mode or not self.oauth.is_connected

    async def request(
        self,
        method: str,
        path: str,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        include_org_id: bool = True,
    ) -> dict[str, Any]:
        verb = method.upper()
        if verb not in _ALLOWED_METHODS:
            raise ValueError(f"Unsupported HTTP method: {method}")
        clean_path = sanitize_zoho_path(path)

        if self.is_demo:
            return self.demo.request(verb, clean_path, params=params, json_body=json_body)

        token = await self.oauth.get_access_token()
        query = dict(params or {})
        if include_org_id and clean_path != "organizations":
            org_id = self.oauth.organization_id
            if not org_id:
                orgs = await self.list_organizations()
                if orgs.get("organizations"):
                    org_id = str(orgs["organizations"][0]["organization_id"])
                    self.oauth.set_organization_id(org_id)
                else:
                    raise RuntimeError("No Zoho Books organization found for this account.")
            query.setdefault("organization_id", org_id)

        url = f"{self.settings.books_base_url}/{clean_path}"
        headers = {
            "Authorization": f"Zoho-oauthtoken {token}",
            "Accept": "application/json",
        }
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.request(verb, url, headers=headers, params=query, json=json_body)
            try:
                data = resp.json()
            except Exception:
                data = {"status_code": resp.status_code, "raw": resp.text[:1000]}
        if resp.status_code >= 400:
            raise RuntimeError(f"Zoho Books API error ({resp.status_code}): {data}")
        return data

    async def upload_attachment(
        self,
        path: str,
        filename: str,
        data: bytes,
        mime_type: str,
        field_name: str = "receipt",
    ) -> dict[str, Any]:
        clean_path = sanitize_zoho_path(path)
        if self.is_demo:
            return self.demo.request("POST", clean_path, json_body={"filename": filename})

        token = await self.oauth.get_access_token()
        org_id = self.oauth.organization_id
        url = f"{self.settings.books_base_url}/{clean_path}"
        headers = {"Authorization": f"Zoho-oauthtoken {token}"}
        params = {"organization_id": org_id} if org_id else {}
        files = {field_name: (filename, data, mime_type)}
        async with httpx.AsyncClient(timeout=40) as client:
            resp = await client.post(url, headers=headers, params=params, files=files)
            payload = resp.json()
        if resp.status_code >= 400:
            raise RuntimeError(f"Zoho attachment upload error ({resp.status_code}): {payload}")
        return payload

    async def list_organizations(self) -> dict[str, Any]:
        return await self.request("GET", "organizations", include_org_id=False)

    async def get_dashboard_summary(self) -> dict[str, Any]:
        if self.is_demo:
            return self.demo._dashboard()

        org_resp = await self.list_organizations()
        org_name = "Zoho Books"
        symbol = "₹"
        for org in org_resp.get("organizations", []):
            if str(org.get("organization_id")) == str(self.oauth.organization_id):
                org_name = org.get("name", org_name)
                symbol = org.get("currency_symbol", symbol)
                break

        invs = (await self.request("GET", "invoices")).get("invoices", [])
        bills = (await self.request("GET", "bills")).get("bills", [])
        items = (await self.request("GET", "items")).get("items", [])
        expenses = (await self.request("GET", "expenses")).get("expenses", [])
        contacts = (await self.request("GET", "contacts")).get("contacts", [])

        receivables = sum(float(i.get("balance", 0)) for i in invs if i.get("status") not in {"paid", "void"})
        payables = sum(float(b.get("balance", 0)) for b in bills if b.get("status") not in {"paid", "void"})
        overdue = [i for i in invs if i.get("status") == "overdue"]
        low_stock = [
            it for it in items
            if it.get("stock_on_hand") is not None
            and float(it.get("stock_on_hand", 0)) <= float(it.get("reorder_level") or 10)
        ]
        expenses_total = sum(float(e.get("total", 0)) for e in expenses)

        return {
            "mode": "live",
            "organization_name": org_name,
            "currency_symbol": symbol,
            "total_receivables": round(receivables, 2),
            "total_payables": round(payables, 2),
            "overdue_invoices_count": len(overdue),
            "low_stock_count": len(low_stock),
            "total_items": len(items),
            "total_contacts": len(contacts),
            "expenses_total": round(expenses_total, 2),
            "low_stock_items": low_stock[:5],
            "recent_invoices": invs[:5],
            "recent_expenses": expenses[:5],
        }
