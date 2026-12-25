from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ZOHO_DOMAIN_MAP: dict[str, tuple[str, str]] = {
    "in": ("https://accounts.zoho.in", "https://www.zohoapis.in"),
    "com": ("https://accounts.zoho.com", "https://www.zohoapis.com"),
    "eu": ("https://accounts.zoho.eu", "https://www.zohoapis.eu"),
    "com.au": ("https://accounts.zoho.com.au", "https://www.zohoapis.com.au"),
    "jp": ("https://accounts.zoho.jp", "https://www.zohoapis.jp"),
    "ca": ("https://accounts.zohocloud.ca", "https://www.zohoapis.ca"),
}


def _as_bool(val: str | None, default: bool = False) -> bool:
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class Settings:
    gemini_api_key: str
    gemini_model: str
    zoho_dc: str
    zoho_client_id: str
    zoho_client_secret: str
    zoho_redirect_uri: str
    zoho_organization_id: str
    zoho_refresh_token: str
    zoho_scopes: str
    demo_mode: bool
    app_auth_token: str
    data_dir: Path
    host: str
    port: int

    @property
    def accounts_base_url(self) -> str:
        return ZOHO_DOMAIN_MAP.get(self.zoho_dc, ZOHO_DOMAIN_MAP["in"])[0]

    @property
    def api_base_url(self) -> str:
        return ZOHO_DOMAIN_MAP.get(self.zoho_dc, ZOHO_DOMAIN_MAP["in"])[1]

    @property
    def books_base_url(self) -> str:
        return f"{self.api_base_url}/books/v3"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "agent.db"

    @property
    def tokens_path(self) -> Path:
        return self.data_dir / "zoho_tokens.json"

    @property
    def uploads_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def has_zoho_oauth_config(self) -> bool:
        return bool(self.zoho_client_id and self.zoho_client_secret)

    @property
    def has_gemini_key(self) -> bool:
        return bool(self.gemini_api_key and not self.gemini_api_key.startswith("your_"))


def load_settings() -> Settings:
    dc = os.getenv("ZOHO_DC", "in").strip().lower()
    if dc not in ZOHO_DOMAIN_MAP:
        dc = "in"

    data_dir = Path(os.getenv("DATA_DIR", "./data")).resolve()
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "uploads").mkdir(parents=True, exist_ok=True)

    client_id = os.getenv("ZOHO_CLIENT_ID", "").strip()
    if client_id.startswith("your_"):
        client_id = ""
    client_secret = os.getenv("ZOHO_CLIENT_SECRET", "").strip()
    if client_secret.startswith("your_"):
        client_secret = ""
    org_id = os.getenv("ZOHO_ORGANIZATION_ID", "").strip()
    if org_id.startswith("your_"):
        org_id = ""
    refresh_token = os.getenv("ZOHO_REFRESH_TOKEN", "").strip()
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    if gemini_key.startswith("your_"):
        gemini_key = ""

    raw_demo = os.getenv("DEMO_MODE")
    demo_mode = _as_bool(raw_demo, default=not (client_id and client_secret))

    return Settings(
        gemini_api_key=gemini_key,
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip(),
        zoho_dc=dc,
        zoho_client_id=client_id,
        zoho_client_secret=client_secret,
        zoho_redirect_uri=os.getenv(
            "ZOHO_REDIRECT_URI", "http://localhost:8000/auth/zoho/callback"
        ).strip(),
        zoho_organization_id=org_id,
        zoho_refresh_token=refresh_token,
        zoho_scopes=os.getenv("ZOHO_SCOPES", "ZohoBooks.fullaccess.all").strip(),
        demo_mode=demo_mode,
        app_auth_token=os.getenv("APP_AUTH_TOKEN", "").strip(),
        data_dir=data_dir,
        host=os.getenv("HOST", "0.0.0.0").strip(),
        port=int(os.getenv("PORT", "8000")),
    )
