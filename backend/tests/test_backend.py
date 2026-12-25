from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

os.environ["DEMO_MODE"] = "true"
os.environ["GEMINI_API_KEY"] = ""
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="zoho_agent_test_")

from app.main import app  # noqa: E402
from app.tools import requires_confirmation  # noqa: E402
from app.zoho_client import sanitize_zoho_path  # noqa: E402


client = TestClient(app)


def test_health_and_status():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    s = client.get("/api/status")
    assert s.status_code == 200
    body = s.json()
    assert body["mode"] == "demo"
    assert body["zoho_dc"] == "in"


def test_dashboard_demo_data():
    r = client.get("/api/dashboard")
    assert r.status_code == 200
    data = r.json()
    assert data["mode"] == "demo"
    assert data["currency_symbol"] == "₹"
    assert data["total_receivables"] > 0
    assert data["total_items"] >= 4


def test_marathi_and_english_chat_inventory():
    # English: list low stock
    r1 = client.post("/api/chat", data={"message": "Show low stock", "language": "en"})
    assert r1.status_code == 200
    d1 = r1.json()
    assert "Inventory" in d1["message"]["text"]
    cid = d1["conversation_id"]

    # Marathi: P&L report
    r2 = client.post(
        "/api/chat",
        data={"message": "नफा-तोटा रिपोर्ट सांगा", "conversation_id": cid, "language": "mr"},
    )
    assert r2.status_code == 200
    assert "नफा-तोटा" in r2.json()["message"]["text"]

    # Add item via chat
    r3 = client.post(
        "/api/chat",
        data={"message": "Add USB Cable rate 150", "conversation_id": cid, "language": "en"},
    )
    assert r3.status_code == 200
    assert "USB Cable" in r3.json()["message"]["text"]

    # Verify history persisted
    h = client.get(f"/api/conversations/{cid}/messages")
    assert h.status_code == 200
    assert len(h.json()["messages"]) == 6


def test_multipart_photo_and_audio_upload():
    fake_jpg = b"\xff\xd8\xff\xe0" + b"0" * 64
    r = client.post(
        "/api/chat",
        data={"message": "", "language": "mr"},
        files={"image": ("bill.jpg", fake_jpg, "image/jpeg")},
    )
    assert r.status_code == 200
    assert "फोटो" in r.json()["message"]["text"]

    fake_audio = b"ftypM4A " + b"1" * 64
    r_audio = client.post(
        "/api/chat",
        data={"message": "", "language": "en"},
        files={"audio": ("cmd.m4a", fake_audio, "audio/mp4")},
    )
    assert r_audio.status_code == 200
    assert "Voice" in r_audio.json()["message"]["text"]


def test_confirmation_flow_reject_and_confirm():
    r = client.post("/api/chat", data={"message": "Delete demo invoice", "language": "en"})
    assert r.status_code == 200
    pending = r.json()["message"]["pending_actions"]
    assert len(pending) == 1
    action_id = pending[0]["id"]

    # Reject first
    rej = client.post(f"/api/actions/{action_id}/reject")
    assert rej.status_code == 200
    assert rej.json()["action"]["status"] == "rejected"

    # Trigger again and confirm
    r2 = client.post("/api/chat", data={"message": "डिलीट invoice", "language": "mr"})
    action_id_2 = r2.json()["message"]["pending_actions"][0]["id"]
    conf = client.post(f"/api/actions/{action_id_2}/confirm")
    assert conf.status_code == 200
    assert conf.json()["action"]["status"] == "executed"


def test_path_sanitization_and_raw_api_guardrails():
    assert sanitize_zoho_path("/books/v3/creditnotes") == "creditnotes"
    assert sanitize_zoho_path("reports/profitandloss?foo=bar") == "reports/profitandloss"

    with pytest.raises(ValueError):
        sanitize_zoho_path("../../etc/passwd")
    with pytest.raises(ValueError):
        sanitize_zoho_path("https://evil.example.com/steal")

    needs, risk, _ = requires_confirmation("zoho_books_raw_api", {"method": "DELETE", "path": "creditnotes/123"})
    assert needs is True and risk == "high"

    needs_get, _, _ = requires_confirmation("zoho_books_raw_api", {"method": "GET", "path": "creditnotes"})
    assert needs_get is False

    needs_pay, _, _ = requires_confirmation("zoho_books_raw_api", {"method": "POST", "path": "customerpayments"})
    assert needs_pay is True
