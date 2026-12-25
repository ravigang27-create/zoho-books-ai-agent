from __future__ import annotations

import logging
from typing import Any

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse

from app.agent import ZohoBooksAgent
from app.config import load_settings
from app.storage import AgentStorage
from app.tools import execute_tool
from app.zoho_client import ZohoBooksClient
from app.zoho_oauth import ZohoOAuthManager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

settings = load_settings()
storage = AgentStorage(db_path=settings.db_path, uploads_dir=settings.uploads_dir)
oauth = ZohoOAuthManager(settings)
zoho = ZohoBooksClient(settings, oauth)
agent = ZohoBooksAgent(settings, zoho, storage)

app = FastAPI(
    title="Zoho Books AI Agent API",
    description="Multimodal Marathi + English voice/photo AI agent for full Zoho Books control.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def verify_app_token(x_app_token: str | None = Header(default=None)) -> None:
    if settings.app_auth_token and x_app_token != settings.app_auth_token:
        raise HTTPException(status_code=401, detail="Invalid or missing X-App-Token.")


@app.get("/health")
async def health() -> dict[str, Any]:
    return {"status": "ok", "service": "zoho-books-ai-agent"}


@app.get("/api/status", dependencies=[Depends(verify_app_token)])
async def status() -> dict[str, Any]:
    return {
        "mode": "demo" if zoho.is_demo else "live",
        "zoho_dc": settings.zoho_dc,
        "zoho_connected": oauth.is_connected,
        "zoho_oauth_configured": settings.has_zoho_oauth_config,
        "organization_id": oauth.organization_id or ("demo_org_in_001" if zoho.is_demo else ""),
        "gemini_configured": settings.has_gemini_key,
        "gemini_model": settings.gemini_model,
        "pending_actions_count": len(storage.list_pending_actions("pending")),
        "demo_mode_flag": settings.demo_mode,
    }


@app.get("/api/dashboard", dependencies=[Depends(verify_app_token)])
async def dashboard() -> dict[str, Any]:
    try:
        return await zoho.get_dashboard_summary()
    except Exception as exc:
        logger.exception("Dashboard error")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/chat", dependencies=[Depends(verify_app_token)])
async def chat(
    message: str = Form(default=""),
    conversation_id: str | None = Form(default=None),
    language: str = Form(default="auto"),
    image: UploadFile | None = File(default=None),
    audio: UploadFile | None = File(default=None),
) -> dict[str, Any]:
    if not message.strip() and not image and not audio:
        raise HTTPException(status_code=400, detail="Provide text message, voice audio, or photo.")

    image_bytes = None
    image_mime = None
    image_upload = None
    if image is not None:
        image_bytes = await image.read()
        if len(image_bytes) > 15 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Image too large (max 15MB).")
        image_mime = image.content_type or "image/jpeg"
        image_upload = storage.save_upload(
            data=image_bytes,
            filename=image.filename or "photo.jpg",
            mime_type=image_mime,
            kind="image",
        )

    audio_bytes = None
    audio_mime = None
    audio_upload = None
    if audio is not None:
        audio_bytes = await audio.read()
        if len(audio_bytes) > 20 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Audio too large (max 20MB).")
        audio_mime = audio.content_type or "audio/mp4"
        audio_upload = storage.save_upload(
            data=audio_bytes,
            filename=audio.filename or "voice.m4a",
            mime_type=audio_mime,
            kind="audio",
        )

    try:
        return await agent.handle_message(
            conversation_id=conversation_id,
            text=message,
            language=language,
            image_bytes=image_bytes,
            image_mime=image_mime,
            image_upload=image_upload,
            audio_bytes=audio_bytes,
            audio_mime=audio_mime,
            audio_upload=audio_upload,
        )
    except Exception as exc:
        logger.exception("Chat processing error")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/api/conversations", dependencies=[Depends(verify_app_token)])
async def list_conversations() -> dict[str, Any]:
    return {"conversations": storage.list_conversations()}


@app.get("/api/conversations/{conversation_id}/messages", dependencies=[Depends(verify_app_token)])
async def get_conversation_messages(conversation_id: str) -> dict[str, Any]:
    return {"messages": storage.get_messages(conversation_id)}


@app.get("/api/actions/pending", dependencies=[Depends(verify_app_token)])
async def list_pending_actions() -> dict[str, Any]:
    return {"actions": storage.list_pending_actions("pending")}


@app.post("/api/actions/{action_id}/confirm", dependencies=[Depends(verify_app_token)])
async def confirm_action(action_id: str) -> dict[str, Any]:
    action = storage.get_pending_action(action_id)
    if not action:
        raise HTTPException(status_code=404, detail="Action not found.")
    if action["status"] != "pending":
        raise HTTPException(status_code=409, detail=f"Action already {action['status']}.")

    try:
        result = await execute_tool(action["tool_name"], action["arguments"], zoho, storage)
        updated = storage.resolve_pending_action(action_id, "executed", result)
        storage.add_message(
            conversation_id=action["conversation_id"],
            role="assistant",
            text=f"Confirmed & executed: {action['summary']}",
            tool_events=[{"tool": action["tool_name"], "status": "ok", "summary": action["summary"]}],
        )
        return {"action": updated, "result": result}
    except Exception as exc:
        logger.exception("Action execution error")
        updated = storage.resolve_pending_action(action_id, "failed", {"error": str(exc)})
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/actions/{action_id}/reject", dependencies=[Depends(verify_app_token)])
async def reject_action(action_id: str) -> dict[str, Any]:
    action = storage.get_pending_action(action_id)
    if not action:
        raise HTTPException(status_code=404, detail="Action not found.")
    if action["status"] != "pending":
        raise HTTPException(status_code=409, detail=f"Action already {action['status']}.")

    updated = storage.resolve_pending_action(action_id, "rejected", {"message": "Cancelled by user."})
    storage.add_message(
        conversation_id=action["conversation_id"],
        role="assistant",
        text=f"Cancelled: {action['summary']}",
    )
    return {"action": updated}


@app.get("/api/uploads/{upload_id}")
async def serve_upload(upload_id: str) -> FileResponse:
    upload = storage.get_upload(upload_id)
    if not upload:
        raise HTTPException(status_code=404, detail="Upload not found.")
    return FileResponse(upload["disk_path"], media_type=upload["mime_type"])


# --- Zoho Books OAuth 2.0 Endpoints ---
@app.get("/auth/zoho/login")
async def zoho_login():
    if not settings.has_zoho_oauth_config:
        raise HTTPException(
            status_code=400,
            detail="ZOHO_CLIENT_ID and ZOHO_CLIENT_SECRET are not set in .env yet.",
        )
    return RedirectResponse(url=oauth.build_authorization_url())


@app.get("/auth/zoho/callback", response_class=HTMLResponse)
async def zoho_callback(
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
) -> HTMLResponse:
    if error:
        return HTMLResponse(f"<h2>Zoho authorization failed: {error}</h2>", status_code=400)
    if not code or not oauth.verify_state(state):
        return HTMLResponse("<h2>Invalid OAuth state or missing code.</h2>", status_code=400)
    try:
        info = await oauth.exchange_code(code)
        orgs = await zoho.list_organizations()
        org_list = orgs.get("organizations", [])
        if org_list and not oauth.organization_id:
            oauth.set_organization_id(str(org_list[0]["organization_id"]))
        return HTMLResponse(
            "<h2>✅ Zoho Books Connected!</h2>"
            f"<p>API Domain: {info['api_domain']}</p>"
            "<p>You can return to your Android app now.</p>"
        )
    except Exception as exc:
        logger.exception("OAuth callback error")
        return HTMLResponse(f"<h2>Connection error: {exc}</h2>", status_code=500)


@app.get("/auth/zoho/organizations", dependencies=[Depends(verify_app_token)])
async def zoho_organizations() -> dict[str, Any]:
    return await zoho.list_organizations()


@app.post("/auth/zoho/disconnect", dependencies=[Depends(verify_app_token)])
async def zoho_disconnect() -> dict[str, Any]:
    oauth.disconnect()
    return {"connected": False}
