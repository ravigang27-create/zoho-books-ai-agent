from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class AgentStorage:
    """SQLite persistence for conversations, messages, uploads, and pending actions."""

    def __init__(self, db_path: Path, uploads_dir: Path) -> None:
        self.db_path = db_path
        self.uploads_dir = uploads_dir
        self.uploads_dir.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    text TEXT NOT NULL,
                    attachments_json TEXT NOT NULL DEFAULT '[]',
                    tool_events_json TEXT NOT NULL DEFAULT '[]',
                    pending_actions_json TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (conversation_id) REFERENCES conversations(id)
                );

                CREATE TABLE IF NOT EXISTS uploads (
                    id TEXT PRIMARY KEY,
                    filename TEXT NOT NULL,
                    mime_type TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    disk_path TEXT NOT NULL,
                    size_bytes INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS pending_actions (
                    id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL,
                    tool_name TEXT NOT NULL,
                    arguments_json TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    risk_level TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    result_json TEXT,
                    created_at TEXT NOT NULL,
                    resolved_at TEXT,
                    FOREIGN KEY (conversation_id) REFERENCES conversations(id)
                );
                """
            )

    def ensure_conversation(self, conversation_id: str | None, title: str = "New Chat") -> str:
        now = _utc_now()
        cid = conversation_id or str(uuid.uuid4())
        with self._connect() as conn:
            row = conn.execute("SELECT id FROM conversations WHERE id = ?", (cid,)).fetchone()
            if not row:
                conn.execute(
                    "INSERT INTO conversations (id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
                    (cid, title[:80] or "New Chat", now, now),
                )
            else:
                conn.execute("UPDATE conversations SET updated_at = ? WHERE id = ?", (now, cid))
        return cid

    def list_conversations(self, limit: int = 30) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT c.id, c.title, c.created_at, c.updated_at,
                       (SELECT text FROM messages m WHERE m.conversation_id = c.id ORDER BY created_at DESC LIMIT 1) AS last_message
                FROM conversations c
                ORDER BY c.updated_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def add_message(
        self,
        conversation_id: str,
        role: str,
        text: str,
        attachments: list[dict[str, Any]] | None = None,
        tool_events: list[dict[str, Any]] | None = None,
        pending_actions: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        msg_id = str(uuid.uuid4())
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO messages
                (id, conversation_id, role, text, attachments_json, tool_events_json, pending_actions_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    msg_id,
                    conversation_id,
                    role,
                    text,
                    json.dumps(attachments or [], ensure_ascii=False),
                    json.dumps(tool_events or [], ensure_ascii=False),
                    json.dumps(pending_actions or [], ensure_ascii=False),
                    now,
                ),
            )
            conn.execute(
                "UPDATE conversations SET updated_at = ? WHERE id = ?", (now, conversation_id)
            )
        return {
            "id": msg_id,
            "conversation_id": conversation_id,
            "role": role,
            "text": text,
            "attachments": attachments or [],
            "tool_events": tool_events or [],
            "pending_actions": pending_actions or [],
            "created_at": now,
        }

    def get_messages(self, conversation_id: str, limit: int = 50) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM (
                    SELECT * FROM messages WHERE conversation_id = ?
                    ORDER BY created_at DESC LIMIT ?
                ) ORDER BY created_at ASC
                """,
                (conversation_id, limit),
            ).fetchall()
        out = []
        for r in rows:
            out.append(
                {
                    "id": r["id"],
                    "conversation_id": r["conversation_id"],
                    "role": r["role"],
                    "text": r["text"],
                    "attachments": json.loads(r["attachments_json"]),
                    "tool_events": json.loads(r["tool_events_json"]),
                    "pending_actions": json.loads(r["pending_actions_json"]),
                    "created_at": r["created_at"],
                }
            )
        return out

    def save_upload(
        self, data: bytes, filename: str, mime_type: str, kind: str
    ) -> dict[str, Any]:
        upload_id = str(uuid.uuid4())
        safe_name = "".join(c for c in Path(filename).name if c.isalnum() or c in "._-") or "file"
        disk_path = self.uploads_dir / f"{upload_id}_{safe_name}"
        disk_path.write_bytes(data)
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO uploads (id, filename, mime_type, kind, disk_path, size_bytes, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (upload_id, safe_name, mime_type, kind, str(disk_path), len(data), now),
            )
        return {
            "id": upload_id,
            "filename": safe_name,
            "mime_type": mime_type,
            "kind": kind,
            "size_bytes": len(data),
            "url": f"/api/uploads/{upload_id}",
            "created_at": now,
        }

    def get_upload(self, upload_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM uploads WHERE id = ?", (upload_id,)).fetchone()
        return dict(row) if row else None

    def create_pending_action(
        self,
        conversation_id: str,
        tool_name: str,
        arguments: dict[str, Any],
        summary: str,
        risk_level: str = "medium",
    ) -> dict[str, Any]:
        action_id = str(uuid.uuid4())
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO pending_actions
                (id, conversation_id, tool_name, arguments_json, summary, risk_level, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 'pending', ?)
                """,
                (
                    action_id,
                    conversation_id,
                    tool_name,
                    json.dumps(arguments, ensure_ascii=False),
                    summary,
                    risk_level,
                    now,
                ),
            )
        return {
            "id": action_id,
            "conversation_id": conversation_id,
            "tool_name": tool_name,
            "arguments": arguments,
            "summary": summary,
            "risk_level": risk_level,
            "status": "pending",
            "created_at": now,
        }

    def get_pending_action(self, action_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM pending_actions WHERE id = ?", (action_id,)
            ).fetchone()
        if not row:
            return None
        return {
            "id": row["id"],
            "conversation_id": row["conversation_id"],
            "tool_name": row["tool_name"],
            "arguments": json.loads(row["arguments_json"]),
            "summary": row["summary"],
            "risk_level": row["risk_level"],
            "status": row["status"],
            "result": json.loads(row["result_json"]) if row["result_json"] else None,
            "created_at": row["created_at"],
            "resolved_at": row["resolved_at"],
        }

    def list_pending_actions(self, status: str = "pending") -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM pending_actions WHERE status = ? ORDER BY created_at DESC",
                (status,),
            ).fetchall()
        return [
            {
                "id": r["id"],
                "conversation_id": r["conversation_id"],
                "tool_name": r["tool_name"],
                "arguments": json.loads(r["arguments_json"]),
                "summary": r["summary"],
                "risk_level": r["risk_level"],
                "status": r["status"],
                "result": json.loads(r["result_json"]) if r["result_json"] else None,
                "created_at": r["created_at"],
                "resolved_at": r["resolved_at"],
            }
            for r in rows
        ]

    def resolve_pending_action(
        self, action_id: str, status: str, result: dict[str, Any] | None = None
    ) -> dict[str, Any] | None:
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE pending_actions
                SET status = ?, result_json = ?, resolved_at = ?
                WHERE id = ?
                """,
                (
                    status,
                    json.dumps(result, ensure_ascii=False) if result is not None else None,
                    now,
                    action_id,
                ),
            )
        return self.get_pending_action(action_id)
