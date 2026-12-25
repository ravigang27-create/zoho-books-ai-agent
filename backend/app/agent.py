from __future__ import annotations

import json
import logging
import re
from typing import Any

from google import genai
from google.genai import types

from app.config import Settings
from app.storage import AgentStorage
from app.tools import execute_tool, get_gemini_tools, requires_confirmation
from app.zoho_client import ZohoBooksClient

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are an expert, trustworthy Zoho Books AI accountant and operations agent for an Indian business.
The user speaks and writes in **Marathi (मराठी)**, **English**, or a mix of both.

Core rules:
1. **Language matching**:
   - If the user asks or speaks in Marathi, reply in clear, natural, concise Marathi (business terms like Invoice, GST, Stock, SKU can stay in English where natural).
   - If the user asks in English, reply in concise English.
   - If the requested language mode is forced (`mr` or `en`), follow it.
2. **Full Zoho Books control**:
   - Always use the provided tools to read or modify real Zoho Books data (items/inventory, stock adjustments, contacts, invoices, estimates, sales orders, purchase orders, bills, expenses, payments, banking, reports).
   - If a request needs a Zoho Books v3 endpoint not covered by a dedicated tool (e.g., credit notes, vendor credits, journals, recurring invoices, delivery challans, projects, timesheets, currencies, taxes, settings, custom fields), **ALWAYS use `zoho_books_raw_api`** instead of saying you can't do it!
   - Only say something cannot be done if Zoho Books genuinely has no API for it (e.g. bank OTP/2FA login or rare UI-only admin settings), and politely explain what the user needs to do manually.
3. **Photo & Voice handling**:
   - When an **image** is attached (bill, invoice, receipt, product photo, visiting card), carefully read all visible details (vendor/customer name, GSTIN, items, quantities, rates, HSN, GST %, totals, date, bill/invoice number).
   - If the user wants it saved as an expense or bill, first create/find the contact/account if needed, create the record, and attach the photo using `attach_document_to_record` with the provided `upload_id`.
   - When an **audio** clip is attached, listen accurately to Marathi/English speech and execute the request right away.
4. **Safety & Confirmations**:
   - If a tool returns `{"status": "awaiting_user_confirmation", ...}`, clearly tell the user (in their language) what action is queued and ask them to tap **Confirm / मंजूर करा** or **Cancel / रद्द करा** on the card below.
   - For ambiguous destructive requests or missing critical prices/quantities from a blurry photo, ask one short clarifying question before writing data.
5. **Formatting**:
   - Format money in INR with `₹` (e.g., `₹18,450`).
   - Keep replies short and mobile-friendly (suitable to be read aloud via text-to-speech).
   - Always include key IDs or numbers created/updated (e.g. `INV-2026-003`, item name, stock quantity).
"""


class ZohoBooksAgent:
    """Multimodal Gemini agent with tool calling, confirmations, and offline demo fallback."""

    def __init__(self, settings: Settings, zoho: ZohoBooksClient, storage: AgentStorage) -> None:
        self.settings = settings
        self.zoho = zoho
        self.storage = storage
        self._client: genai.Client | None = None
        if settings.has_gemini_key:
            self._client = genai.Client(api_key=settings.gemini_api_key)

    async def handle_message(
        self,
        conversation_id: str | None,
        text: str = "",
        language: str = "auto",
        image_bytes: bytes | None = None,
        image_mime: str | None = None,
        image_upload: dict[str, Any] | None = None,
        audio_bytes: bytes | None = None,
        audio_mime: str | None = None,
        audio_upload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        title = (text.strip() or ("Voice command" if audio_bytes else "Photo uploaded"))[:50]
        cid = self.storage.ensure_conversation(conversation_id, title=title)

        user_attachments: list[dict[str, Any]] = []
        if image_upload:
            user_attachments.append(image_upload)
        if audio_upload:
            user_attachments.append(audio_upload)

        stored_user_text = text.strip()
        if not stored_user_text:
            if audio_bytes and image_bytes:
                stored_user_text = "[Voice + Photo]"
            elif audio_bytes:
                stored_user_text = "[Voice message]"
            elif image_bytes:
                stored_user_text = "[Photo sent]"

        self.storage.add_message(
            conversation_id=cid,
            role="user",
            text=stored_user_text,
            attachments=user_attachments,
        )

        # If no Gemini API key is configured yet, use smart local Demo assistant
        if not self._client:
            reply_text, tool_events, pending_actions = await self._offline_demo_reply(
                cid, text, language, bool(image_bytes), bool(audio_bytes)
            )
        else:
            reply_text, tool_events, pending_actions = await self._run_gemini_loop(
                cid,
                text,
                language,
                image_bytes,
                image_mime,
                image_upload,
                audio_bytes,
                audio_mime,
            )

        assistant_msg = self.storage.add_message(
            conversation_id=cid,
            role="assistant",
            text=reply_text,
            tool_events=tool_events,
            pending_actions=pending_actions,
        )
        return {
            "conversation_id": cid,
            "mode": "demo" if self.zoho.is_demo else "live",
            "ai_mode": "gemini" if self._client else "demo_rules",
            "message": assistant_msg,
        }

    async def _run_gemini_loop(
        self,
        conversation_id: str,
        text: str,
        language: str,
        image_bytes: bytes | None,
        image_mime: str | None,
        image_upload: dict[str, Any] | None,
        audio_bytes: bytes | None,
        audio_mime: str | None,
    ) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]]]:
        assert self._client is not None

        # Build recent text history for context
        history = self.storage.get_messages(conversation_id, limit=14)
        contents: list[types.Content] = []
        for msg in history[:-1]:  # Exclude the current message we are building richly below
            role = "user" if msg["role"] == "user" else "model"
            contents.append(types.Content(role=role, parts=[types.Part.from_text(text=msg["text"])]))

        # Current multimodal user turn
        parts: list[types.Part] = []
        meta_notes = [f"Preferred reply language mode: {language}."]
        if self.zoho.is_demo:
            meta_notes.append("NOTE: Currently running on Zoho Books DEMO store.")
        if image_upload:
            meta_notes.append(
                f"Attached photo upload_id={image_upload['id']} filename={image_upload['filename']}. "
                "Use attach_document_to_record if saving this bill/receipt to Zoho Books."
            )
        if audio_bytes:
            meta_notes.append("An audio voice message from the user is attached; listen carefully and fulfill it.")

        prompt_text = "\n".join(meta_notes)
        if text.strip():
            prompt_text = f"{prompt_text}\n\nUser message: {text.strip()}"
        parts.append(types.Part.from_text(text=prompt_text))

        if image_bytes and image_mime:
            parts.append(types.Part.from_bytes(data=image_bytes, mime_type=image_mime))
        if audio_bytes and audio_mime:
            parts.append(types.Part.from_bytes(data=audio_bytes, mime_type=audio_mime))

        contents.append(types.Content(role="user", parts=parts))

        config = types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            tools=get_gemini_tools(),
            temperature=0.2,
        )

        tool_events: list[dict[str, Any]] = []
        pending_actions: list[dict[str, Any]] = []
        final_text = ""

        for _ in range(8):
            response = self._client.models.generate_content(
                model=self.settings.gemini_model,
                contents=contents,
                config=config,
            )

            function_calls = getattr(response, "function_calls", None) or []
            if not function_calls:
                final_text = (getattr(response, "text", None) or "").strip()
                break

            # Append model's tool call content
            if response.candidates and response.candidates[0].content:
                contents.append(response.candidates[0].content)

            fn_response_parts: list[types.Part] = []
            for fc in function_calls:
                name = fc.name
                args = dict(fc.args or {})
                needs_confirm, risk_level, summary = requires_confirmation(name, args)

                if needs_confirm:
                    pending = self.storage.create_pending_action(
                        conversation_id=conversation_id,
                        tool_name=name,
                        arguments=args,
                        summary=summary,
                        risk_level=risk_level,
                    )
                    pending_actions.append(pending)
                    tool_events.append(
                        {"tool": name, "status": "awaiting_confirmation", "summary": summary}
                    )
                    result_payload = {
                        "status": "awaiting_user_confirmation",
                        "action_id": pending["id"],
                        "summary": summary,
                        "instruction": "Tell the user clearly to tap Confirm or Cancel on the approval card.",
                    }
                else:
                    try:
                        res = await execute_tool(name, args, self.zoho, self.storage)
                        tool_events.append({"tool": name, "status": "ok", "summary": _short_summary(name, args)})
                        result_payload = res
                    except Exception as exc:
                        logger.exception("Tool execution failed: %s", name)
                        tool_events.append({"tool": name, "status": "error", "summary": str(exc)[:140]})
                        result_payload = {"error": str(exc)}

                fn_response_parts.append(
                    types.Part.from_function_response(
                        name=name,
                        response={"result": json.loads(json.dumps(result_payload, default=str))},
                    )
                )

            contents.append(types.Content(role="user", parts=fn_response_parts))

        if not final_text:
            final_text = "Done! Please check the actions above."
        return final_text, tool_events, pending_actions

    async def _offline_demo_reply(
        self,
        conversation_id: str,
        text: str,
        language: str,
        has_image: bool,
        has_audio: bool,
    ) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]]]:
        """Lightweight Marathi+English rule handler when GEMINI_API_KEY is not set yet."""
        low = text.lower()
        is_mr = language == "mr" or any("\u0900" <= ch <= "\u097f" for ch in text)
        tool_events: list[dict[str, Any]] = []
        pending_actions: list[dict[str, Any]] = []

        if has_audio and not text.strip():
            msg = (
                "तुमचा व्हॉइस मेसेज मिळाला! खरे मराठी/इंग्रजी व्हॉइस समजून घेण्यासाठी बॅकएंड `.env` मध्ये `GEMINI_API_KEY` जोडा. तोपर्यंत खालील बटनांवरून किंवा टेक्स्टमध्ये टाईप करून डेमो वापरून पहा."
                if is_mr or language == "auto"
                else "Voice message received! Add GEMINI_API_KEY in backend/.env to enable real multimodal Marathi/English voice understanding. Meanwhile you can test inventory, invoices, and reports with text."
            )
            return msg, tool_events, pending_actions

        if has_image and not text.strip():
            msg = (
                "तुमचा फोटो सुरक्षितपणे सेव्ह झाला आहे! बिलाचा/वस्तूचा फोटो आपोआप वाचून Zoho Books मध्ये ॲड करण्यासाठी `.env` मध्ये `GEMINI_API_KEY` जोडा."
                if is_mr or language == "auto"
                else "Photo received! Add GEMINI_API_KEY in backend/.env to enable automatic bill/receipt/product OCR and Zoho Books entry."
            )
            return msg, tool_events, pending_actions

        # Delete test confirmation (check BEFORE invoice/stock listing!)
        if any(k in low for k in ["delete", "डिलीट", "हटवा"]):
            pending = self.storage.create_pending_action(
                conversation_id=conversation_id,
                tool_name="delete_invoice",
                arguments={"invoice_id": "inv_002"},
                summary="Delete demo invoice INV-2026-002 (Deshmukh Electronics)",
                risk_level="high",
            )
            pending_actions.append(pending)
            tool_events.append({"tool": "delete_invoice", "status": "awaiting_confirmation", "summary": pending["summary"]})
            reply = (
                "हे डिलीट करण्यापूर्वी तुमची परवानगी हवी आहे. खालील कार्डवर मंजूर किंवा रद्द करा."
                if is_mr
                else "Please confirm before deleting. Tap Confirm or Cancel on the approval card below."
            )
            return reply, tool_events, pending_actions

        # Low stock / inventory / items
        if any(k in low for k in ["stock", "inventory", "item", "इन्व्हेंटरी", "स्टॉक", "माल", "वस्तू"]):
            if any(k in low for k in ["add", "create", "नवीन", "ॲड", "जोडा"]):
                m = re.search(r"(?:add|create|जोडा|ॲड)\s+([a-zA-Z0-9\s\-]{2,40}?)(?:\s+(?:rate|price|rs|₹)\s*(\d+(?:\.\d+)?))?$", text.strip(), re.I)
                item_name = m.group(1).strip() if m else "Demo New Item"
                rate = float(m.group(2)) if (m and m.group(2)) else 250.0
                res = await execute_tool("create_item", {"name": item_name, "rate": rate, "initial_stock": 10}, self.zoho, self.storage)
                it = res["item"]
                tool_events.append({"tool": "create_item", "status": "ok", "summary": f"Added {it['name']}"})
                reply = (
                    f"डेमो Zoho Books मध्ये नवीन आयटम ॲड केला:\n• नाव: {it['name']}\n• किंमत: ₹{it['rate']:,.0f}\n• स्टॉक: {it['stock_on_hand']} {it['unit']}"
                    if is_mr
                    else f"Added item in Demo Zoho Books:\n• Name: {it['name']}\n• Rate: ₹{it['rate']:,.0f}\n• Stock: {it['stock_on_hand']} {it['unit']}"
                )
                return reply, tool_events, pending_actions

            res = await execute_tool("list_items", {}, self.zoho, self.storage)
            items = res.get("items", [])
            tool_events.append({"tool": "list_items", "status": "ok", "summary": f"{len(items)} items"})
            if any(k in low for k in ["low", "कमी"]):
                items = [i for i in items if float(i.get("stock_on_hand", 0)) <= float(i.get("reorder_level", 10))]
            lines = [f"• {i['name']} — {i['stock_on_hand']} {i['unit']} (₹{i['rate']:,.0f})" for i in items[:8]]
            header = "कमी स्टॉक / इन्व्हेंटरी (Demo):" if is_mr else "Inventory Status (Demo):"
            return f"{header}\n" + ("\n".join(lines) or "No items found."), tool_events, pending_actions

        # Invoices / overdue
        if any(k in low for k in ["invoice", "bill", "इनव्हॉईस", "बिल", "उधारी", "overdue"]):
            res = await execute_tool("list_invoices", {}, self.zoho, self.storage)
            invs = res.get("invoices", [])
            tool_events.append({"tool": "list_invoices", "status": "ok", "summary": f"{len(invs)} invoices"})
            lines = [f"• {i['invoice_number']} | {i['customer_name']} | ₹{i['balance']:,.0f} ({i['status']})" for i in invs[:8]]
            header = "तुमचे इनव्हॉईसेस (Demo):" if is_mr else "Your Invoices (Demo):"
            return f"{header}\n" + "\n".join(lines), tool_events, pending_actions

        # P&L / summary / report
        if any(k in low for k in ["profit", "loss", "p&l", "report", "summary", "नफा", "तोटा", "रिपोर्ट", "हिशोब"]):
            res = await execute_tool("get_profit_and_loss", {}, self.zoho, self.storage)
            r = res["report"]
            tool_events.append({"tool": "get_profit_and_loss", "status": "ok", "summary": "P&L fetched"})
            if is_mr:
                return (
                    f"नफा-तोटा रिपोर्ट (Demo):\n• एकूण विक्री: ₹{r['operating_income']:,.0f}\n• खरेदी/बिलं: ₹{r['cost_of_goods_sold']:,.0f}\n• खर्च: ₹{r['operating_expenses']:,.0f}\n• निव्वळ नफा: ₹{r['net_profit']:,.0f}",
                    tool_events,
                    pending_actions,
                )
            return (
                f"Profit & Loss (Demo):\n• Income: ₹{r['operating_income']:,.0f}\n• COGS/Bills: ₹{r['cost_of_goods_sold']:,.0f}\n• Expenses: ₹{r['operating_expenses']:,.0f}\n• Net Profit: ₹{r['net_profit']:,.0f}",
                tool_events,
                pending_actions,
            )

        if is_mr:
            return (
                "हा **Demo Mode** सुरू आहे. तुम्ही विचारू शकता:\n• \"कमी स्टॉक दाखवा\"\n• \"इनव्हॉईस दाखवा\"\n• \"नफा-तोटा रिपोर्ट सांगा\"\n• \"Add USB Cable rate 150\"\n\nपूर्ण AI आवाज व फोटोसाठी `backend/.env` मध्ये `GEMINI_API_KEY` आणि खऱ्या Zoho Books साठी OAuth की जोडा.",
                tool_events,
                pending_actions,
            )
        return (
            "Running in **Demo Mode** (no GEMINI_API_KEY yet). Try:\n• \"Show low stock\"\n• \"List invoices\"\n• \"Profit and loss report\"\n• \"Add USB Cable rate 150\"\n\nAdd `GEMINI_API_KEY` and Zoho OAuth credentials in `backend/.env` to unlock full AI voice, photo OCR, and live Zoho Books control.",
            tool_events,
            pending_actions,
        )


def _short_summary(tool_name: str, args: dict[str, Any]) -> str:
    if tool_name == "zoho_books_raw_api":
        return f"{args.get('method', 'GET')} /{args.get('path', '')}"
    if "name" in args:
        return f"{args['name']}"
    if "item_id" in args:
        return f"item {args['item_id']}"
    if "invoice_id" in args:
        return f"invoice {args['invoice_id']}"
    return tool_name.replace("_", " ")
