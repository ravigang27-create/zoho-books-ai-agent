from __future__ import annotations

import asyncio
import json
import os
import secrets
import time
from typing import Any
from urllib.parse import urlencode

import httpx

from app.config import Settings


class ZohoOAuthManager:
    """Handles Zoho OAuth 2.0 (default India: accounts.zoho.in) with auto-refresh."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._lock = asyncio.Lock()
        self._tokens: dict[str, Any] = self._load_tokens()
        self._oauth_states: set[str] = set()

        # Allow pre-seeded refresh token from .env (Self Client flow)
        if not self._tokens.get("refresh_token") and settings.zoho_refresh_token:
            self._tokens["refresh_token"] = settings.zoho_refresh_token
            self._save_tokens()

    def _load_tokens(self) -> dict[str, Any]:
        path = self.settings.tokens_path
        if path.exists():
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                return {}
        return {}

    def _save_tokens(self) -> None:
        path = self.settings.tokens_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self._tokens, indent=2), encoding="utf-8")
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass

    @property
    def is_connected(self) -> bool:
        return bool(
            self.settings.has_zoho_oauth_config
            and (self._tokens.get("refresh_token") or self._tokens.get("access_token"))
        )

    @property
    def organization_id(self) -> str:
        return self._tokens.get("organization_id") or self.settings.zoho_organization_id

    def set_organization_id(self, org_id: str) -> None:
        self._tokens["organization_id"] = org_id
        self._save_tokens()

    def build_authorization_url(self) -> str:
        state = secrets.token_urlsafe(24)
        self._oauth_states.add(state)
        params = {
            "scope": self.settings.zoho_scopes,
            "client_id": self.settings.zoho_client_id,
            "state": state,
            "response_type": "code",
            "redirect_uri": self.settings.zoho_redirect_uri,
            "access_type": "offline",
            "prompt": "consent",
        }
        return f"{self.settings.accounts_base_url}/oauth/v2/auth?{urlencode(params)}"

    def verify_state(self, state: str | None) -> bool:
        if not state:
            return False
        if state in self._oauth_states:
            self._oauth_states.remove(state)
            return True
        return False

    async def exchange_code(self, code: str) -> dict[str, Any]:
        url = f"{self.settings.accounts_base_url}/oauth/v2/token"
        data = {
            "grant_type": "authorization_code",
            "client_id": self.settings.zoho_client_id,
            "client_secret": self.settings.zoho_client_secret,
            "redirect_uri": self.settings.zoho_redirect_uri,
            "code": code,
        }
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.post(url, data=data)
            payload = resp.json()
        if "error" in payload or "access_token" not in payload:
            raise RuntimeError(f"Zoho OAuth token exchange failed: {payload}")

        expires_in = int(payload.get("expires_in", 3600))
        self._tokens["access_token"] = payload["access_token"]
        if payload.get("refresh_token"):
            self._tokens["refresh_token"] = payload["refresh_token"]
        self._tokens["expires_at"] = time.time() + expires_in - 120
        self._tokens["api_domain"] = payload.get("api_domain", self.settings.api_base_url)
        self._save_tokens()
        return {"connected": True, "api_domain": self._tokens["api_domain"]}

    async def get_access_token(self) -> str:
        async with self._lock:
            now = time.time()
            access_token = self._tokens.get("access_token")
            expires_at = float(self._tokens.get("expires_at", 0))
            if access_token and now < expires_at:
                return access_token

            refresh_token = self._tokens.get("refresh_token")
            if not refresh_token:
                raise RuntimeError(
                    "Zoho Books is not connected yet. Open /auth/zoho/login or set ZOHO_REFRESH_TOKEN."
                )

            url = f"{self.settings.accounts_base_url}/oauth/v2/token"
            data = {
                "grant_type": "refresh_token",
                "client_id": self.settings.zoho_client_id,
                "client_secret": self.settings.zoho_client_secret,
                "refresh_token": refresh_token,
            }
            async with httpx.AsyncClient(timeout=20) as client:
                resp = await client.post(url, data=data)
                payload = resp.json()
            if "error" in payload or "access_token" not in payload:
                raise RuntimeError(f"Zoho OAuth refresh failed: {payload}")

            expires_in = int(payload.get("expires_in", 3600))
            self._tokens["access_token"] = payload["access_token"]
            self._tokens["expires_at"] = time.time() + expires_in - 120
            self._save_tokens()
            return self._tokens["access_token"]

    def disconnect(self) -> None:
        self._tokens = {}
        if self.settings.tokens_path.exists():
            self.settings.tokens_path.unlink(missing_ok=True)
