from __future__ import annotations

from typing import Any

from google.genai import types

from app.storage import AgentStorage
from app.zoho_client import ZohoBooksClient

# Actions that ALWAYS require user confirmation before execution
ALWAYS_CONFIRM_TOOLS = {
    "delete_invoice",
    "email_invoice",
    "void_invoice",
    "record_customer_payment",
    "record_vendor_payment",
}

_RISKY_RAW_KEYWORDS = (
    "/email",
    "/status/void",
    "/status/sent",
    "/submit",
    "/approve",
    "customerpayments",
    "vendorpayments",
    "refund",
)


def requires_confirmation(tool_name: str, args: dict[str, Any]) -> tuple[bool, str, str]:
    """Return (needs_confirm, risk_level, human_summary)."""
    if tool_name in ALWAYS_CONFIRM_TOOLS:
        if tool_name == "delete_invoice":
            return True, "high", f"Delete invoice {args.get('invoice_id', '')}"
        if tool_name == "void_invoice":
            return True, "high", f"Void invoice {args.get('invoice_id', '')}"
        if tool_name == "email_invoice":
            to_email = args.get("to_mail_ids") or "customer email"
            return True, "medium", f"Send invoice {args.get('invoice_id', '')} via email to {to_email}"
        if tool_name == "record_customer_payment":
            return (
                True,
                "medium",
                f"Record customer payment of ₹{args.get('amount', 0)} (customer: {args.get('customer_id', '')})",
            )
        if tool_name == "record_vendor_payment":
            return (
                True,
                "medium",
                f"Record vendor payment of ₹{args.get('amount', 0)} (vendor: {args.get('vendor_id', '')})",
            )

    if tool_name == "zoho_books_raw_api":
        method = str(args.get("method", "GET")).upper()
        path = str(args.get("path", "")).lower()
        reason = str(args.get("reason", "")).strip()
        if method == "DELETE":
            return True, "high", f"DELETE /books/v3/{path}" + (f" — {reason}" if reason else "")
        if method in {"POST", "PUT", "PATCH"} and any(k in path for k in _RISKY_RAW_KEYWORDS):
            return True, "medium", f"{method} /books/v3/{path}" + (f" — {reason}" if reason else "")

    return False, "low", ""


def _fn(
    name: str,
    description: str,
    properties: dict[str, Any] | None = None,
    required: list[str] | None = None,
) -> types.FunctionDeclaration:
    return types.FunctionDeclaration(
        name=name,
        description=description,
        parameters_json_schema={
            "type": "object",
            "properties": properties or {},
            "required": required or [],
        },
    )


def get_gemini_tools() -> list[types.Tool]:
    """Return Gemini function declarations covering all Zoho Books v3 modules + universal raw API."""
    declarations = [
        # --- Organization & Meta ---
        _fn("get_organization_info", "Get Zoho Books organization details (name, currency, GSTIN, state)."),
        _fn("list_taxes", "List configured GST/tax rates in Zoho Books."),
        _fn("list_chart_of_accounts", "List chart of accounts (income, expense, bank, cash, asset, liability)."),
        _fn("list_warehouses", "List warehouses/godowns configured in Zoho Books."),
        # --- Items / Inventory ---
        _fn(
            "list_items",
            "List or search items/products/inventory in Zoho Books.",
            {"search_text": {"type": "string", "description": "Optional name or SKU search term."}},
        ),
        _fn(
            "get_item",
            "Get full details of a single item by item_id.",
            {"item_id": {"type": "string"}},
            ["item_id"],
        ),
        _fn(
            "create_item",
            "Add a new product/item/service to Zoho Books inventory.",
            {
                "name": {"type": "string"},
                "rate": {"type": "number", "description": "Selling price in INR."},
                "purchase_rate": {"type": "number", "description": "Cost/purchase price in INR."},
                "sku": {"type": "string"},
                "unit": {"type": "string", "description": "e.g. pcs, kg, box, roll, ltr, service"},
                "hsn_or_sac": {"type": "string", "description": "Indian HSN or SAC code."},
                "tax_percentage": {"type": "number", "description": "GST rate e.g. 0, 5, 12, 18, 28."},
                "initial_stock": {"type": "number", "description": "Opening stock quantity."},
                "reorder_level": {"type": "number"},
                "product_type": {"type": "string", "enum": ["goods", "service"]},
                "description": {"type": "string"},
            },
            ["name", "rate"],
        ),
        _fn(
            "update_item",
            "Update fields of an existing item (price, name, SKU, HSN, reorder_level, etc.).",
            {
                "item_id": {"type": "string"},
                "updates": {"type": "object", "description": "Zoho Books item fields to update."},
            },
            ["item_id", "updates"],
        ),
        _fn(
            "adjust_inventory",
            "Increase or decrease stock quantity for one or more items via inventory adjustment.",
            {
                "reason": {"type": "string", "description": "Reason e.g. Stock Received, Damaged, Stock Count."},
                "date": {"type": "string", "description": "YYYY-MM-DD"},
                "description": {"type": "string"},
                "line_items": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "item_id": {"type": "string"},
                            "quantity_adjusted": {
                                "type": "number",
                                "description": "Positive to add stock, negative to reduce stock.",
                            },
                        },
                        "required": ["item_id", "quantity_adjusted"],
                    },
                },
            },
            ["reason", "line_items"],
        ),
        # --- Contacts (Customers & Vendors) ---
        _fn(
            "list_contacts",
            "List or search customers and vendors in Zoho Books.",
            {
                "search_text": {"type": "string"},
                "contact_type": {"type": "string", "enum": ["customer", "vendor"]},
            },
        ),
        _fn(
            "get_contact",
            "Get details of a customer or vendor by contact_id.",
            {"contact_id": {"type": "string"}},
            ["contact_id"],
        ),
        _fn(
            "create_contact",
            "Create a new customer or vendor contact in Zoho Books.",
            {
                "contact_name": {"type": "string"},
                "contact_type": {"type": "string", "enum": ["customer", "vendor"]},
                "company_name": {"type": "string"},
                "phone": {"type": "string"},
                "email": {"type": "string"},
                "gst_no": {"type": "string"},
                "place_of_supply": {"type": "string", "description": "2-letter Indian state code e.g. MH, DL, KA."},
            },
            ["contact_name", "contact_type"],
        ),
        _fn(
            "update_contact",
            "Update an existing customer or vendor contact.",
            {
                "contact_id": {"type": "string"},
                "updates": {"type": "object"},
            },
            ["contact_id", "updates"],
        ),
        # --- Invoices ---
        _fn(
            "list_invoices",
            "List invoices, optionally filtered by status (draft, sent, overdue, paid, void, unpaid).",
            {"status": {"type": "string"}},
        ),
        _fn(
            "get_invoice",
            "Get full details of an invoice by invoice_id.",
            {"invoice_id": {"type": "string"}},
            ["invoice_id"],
        ),
        _fn(
            "create_invoice",
            "Create a sales invoice for a customer.",
            {
                "customer_id": {"type": "string"},
                "date": {"type": "string", "description": "YYYY-MM-DD"},
                "due_date": {"type": "string", "description": "YYYY-MM-DD"},
                "notes": {"type": "string"},
                "line_items": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "item_id": {"type": "string"},
                            "name": {"type": "string"},
                            "quantity": {"type": "number"},
                            "rate": {"type": "number"},
                            "tax_id": {"type": "string"},
                        },
                        "required": ["quantity"],
                    },
                },
            },
            ["customer_id", "line_items"],
        ),
        _fn(
            "update_invoice",
            "Update an existing invoice.",
            {"invoice_id": {"type": "string"}, "updates": {"type": "object"}},
            ["invoice_id", "updates"],
        ),
        _fn(
            "mark_invoice_sent",
            "Mark a draft invoice as sent.",
            {"invoice_id": {"type": "string"}},
            ["invoice_id"],
        ),
        _fn(
            "email_invoice",
            "Email an invoice to the customer (ALWAYS asks user confirmation first).",
            {
                "invoice_id": {"type": "string"},
                "to_mail_ids": {"type": "array", "items": {"type": "string"}},
                "subject": {"type": "string"},
                "body": {"type": "string"},
            },
            ["invoice_id"],
        ),
        _fn(
            "void_invoice",
            "Void an invoice (ALWAYS asks user confirmation first).",
            {"invoice_id": {"type": "string"}},
            ["invoice_id"],
        ),
        _fn(
            "delete_invoice",
            "Delete an invoice permanently (ALWAYS asks user confirmation first).",
            {"invoice_id": {"type": "string"}},
            ["invoice_id"],
        ),
        # --- Estimates / Sales Orders / Purchase Orders / Bills ---
        _fn("list_estimates", "List quotes/estimates."),
        _fn(
            "create_estimate",
            "Create a customer quote/estimate.",
            {
                "customer_id": {"type": "string"},
                "line_items": {"type": "array", "items": {"type": "object"}},
                "notes": {"type": "string"},
            },
            ["customer_id", "line_items"],
        ),
        _fn("list_sales_orders", "List sales orders."),
        _fn(
            "create_sales_order",
            "Create a sales order.",
            {
                "customer_id": {"type": "string"},
                "line_items": {"type": "array", "items": {"type": "object"}},
                "notes": {"type": "string"},
            },
            ["customer_id", "line_items"],
        ),
        _fn("list_purchase_orders", "List purchase orders."),
        _fn(
            "create_purchase_order",
            "Create a purchase order for a vendor.",
            {
                "vendor_id": {"type": "string"},
                "line_items": {"type": "array", "items": {"type": "object"}},
                "notes": {"type": "string"},
            },
            ["vendor_id", "line_items"],
        ),
        _fn("list_bills", "List vendor bills (purchases payable)."),
        _fn(
            "create_bill",
            "Create a vendor bill (e.g. extracted from an uploaded purchase bill photo).",
            {
                "vendor_id": {"type": "string"},
                "bill_number": {"type": "string"},
                "date": {"type": "string"},
                "due_date": {"type": "string"},
                "total": {"type": "number"},
                "line_items": {"type": "array", "items": {"type": "object"}},
                "notes": {"type": "string"},
            },
            ["vendor_id", "bill_number"],
        ),
        # --- Expenses & Attachments ---
        _fn("list_expenses", "List business expenses."),
        _fn(
            "create_expense",
            "Record a business expense (e.g. from a receipt photo or voice command).",
            {
                "account_id": {"type": "string", "description": "Expense account ID from list_chart_of_accounts."},
                "amount": {"type": "number"},
                "date": {"type": "string", "description": "YYYY-MM-DD"},
                "description": {"type": "string"},
                "reference_number": {"type": "string"},
                "vendor_id": {"type": "string"},
            },
            ["amount", "description"],
        ),
        _fn(
            "attach_document_to_record",
            "Attach an uploaded photo/receipt (using upload_id from context) to a Zoho Books expense or bill.",
            {
                "record_type": {"type": "string", "enum": ["expenses", "bills"]},
                "record_id": {"type": "string"},
                "upload_id": {"type": "string"},
            },
            ["record_type", "record_id", "upload_id"],
        ),
        # --- Payments ---
        _fn("list_customer_payments", "List customer payments received."),
        _fn(
            "record_customer_payment",
            "Record a customer payment received against invoice(s) (asks confirmation first).",
            {
                "customer_id": {"type": "string"},
                "amount": {"type": "number"},
                "date": {"type": "string"},
                "payment_mode": {"type": "string", "description": "cash, upi, banktransfer, cheque, card"},
                "reference_number": {"type": "string"},
                "invoices": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "invoice_id": {"type": "string"},
                            "amount_applied": {"type": "number"},
                        },
                        "required": ["invoice_id", "amount_applied"],
                    },
                },
            },
            ["customer_id", "amount"],
        ),
        _fn("list_vendor_payments", "List vendor payments made."),
        _fn(
            "record_vendor_payment",
            "Record a payment made to a vendor against bill(s) (asks confirmation first).",
            {
                "vendor_id": {"type": "string"},
                "amount": {"type": "number"},
                "date": {"type": "string"},
                "payment_mode": {"type": "string"},
                "reference_number": {"type": "string"},
                "bills": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "bill_id": {"type": "string"},
                            "amount_applied": {"type": "number"},
                        },
                        "required": ["bill_id", "amount_applied"],
                    },
                },
            },
            ["vendor_id", "amount"],
        ),
        # --- Banking & Reports ---
        _fn("list_bank_accounts", "List bank and cash accounts with balances."),
        _fn(
            "list_bank_transactions",
            "List bank transactions for a bank account.",
            {"account_id": {"type": "string"}},
        ),
        _fn(
            "get_profit_and_loss",
            "Fetch Profit and Loss report.",
            {"from_date": {"type": "string"}, "to_date": {"type": "string"}},
        ),
        _fn("get_balance_sheet", "Fetch Balance Sheet report."),
        _fn("get_ar_aging_summary", "Fetch Accounts Receivable aging summary (unpaid/overdue invoices)."),
        _fn("get_cash_flow", "Fetch Cash Flow report."),
        # --- UNIVERSAL Zoho Books v3 API ESCAPE HATCH ---
        _fn(
            "zoho_books_raw_api",
            (
                "Universal Zoho Books v3 API caller. Use this for ANY Zoho Books endpoint not covered by a "
                "specific tool above — e.g., creditnotes, vendorcredits, journals, recurringinvoices, "
                "recurringexpenses, deliverychallans, packages, shipments, retainerinvoices, projects, "
                "timesheets, currencies, users, customfields, webhooks, taxes, settings/*, reports/*. "
                "DELETE and risky write calls automatically ask the user for confirmation."
            ),
            {
                "method": {"type": "string", "enum": ["GET", "POST", "PUT", "PATCH", "DELETE"]},
                "path": {
                    "type": "string",
                    "description": "Relative path under /books/v3/, e.g. 'creditnotes' or 'journals/123'.",
                },
                "query_params": {"type": "object"},
                "body": {"type": "object"},
                "reason": {"type": "string", "description": "Short explanation of why this API call is needed."},
            },
            ["method", "path"],
        ),
    ]
    return [types.Tool(function_declarations=declarations)]


async def execute_tool(
    tool_name: str,
    args: dict[str, Any],
    zoho: ZohoBooksClient,
    storage: AgentStorage,
) -> dict[str, Any]:
    """Execute a Zoho Books tool against the live API or demo store."""
    # Organization & Meta
    if tool_name == "get_organization_info":
        return await zoho.list_organizations()
    if tool_name == "list_taxes":
        return await zoho.request("GET", "settings/taxes")
    if tool_name == "list_chart_of_accounts":
        return await zoho.request("GET", "chartofaccounts")
    if tool_name == "list_warehouses":
        return await zoho.request("GET", "settings/warehouses")

    # Items / Inventory
    if tool_name == "list_items":
        params = {"search_text": args["search_text"]} if args.get("search_text") else None
        return await zoho.request("GET", "items", params=params)
    if tool_name == "get_item":
        return await zoho.request("GET", f"items/{args['item_id']}")
    if tool_name == "create_item":
        return await zoho.request("POST", "items", json_body=args)
    if tool_name == "update_item":
        return await zoho.request("PUT", f"items/{args['item_id']}", json_body=args.get("updates", {}))
    if tool_name == "adjust_inventory":
        body = {
            "adjustment_type": "quantity",
            "reason": args.get("reason", "Manual Stock Adjustment"),
            "description": args.get("description", ""),
            "line_items": args.get("line_items", []),
        }
        if args.get("date"):
            body["date"] = args["date"]
        return await zoho.request("POST", "inventoryadjustments", json_body=body)

    # Contacts
    if tool_name == "list_contacts":
        params = {}
        if args.get("search_text"):
            params["search_text"] = args["search_text"]
        if args.get("contact_type"):
            params["contact_type"] = args["contact_type"]
        return await zoho.request("GET", "contacts", params=params or None)
    if tool_name == "get_contact":
        return await zoho.request("GET", f"contacts/{args['contact_id']}")
    if tool_name == "create_contact":
        return await zoho.request("POST", "contacts", json_body=args)
    if tool_name == "update_contact":
        return await zoho.request("PUT", f"contacts/{args['contact_id']}", json_body=args.get("updates", {}))

    # Invoices
    if tool_name == "list_invoices":
        params = {"status": args["status"]} if args.get("status") else None
        return await zoho.request("GET", "invoices", params=params)
    if tool_name == "get_invoice":
        return await zoho.request("GET", f"invoices/{args['invoice_id']}")
    if tool_name == "create_invoice":
        return await zoho.request("POST", "invoices", json_body=args)
    if tool_name == "update_invoice":
        return await zoho.request("PUT", f"invoices/{args['invoice_id']}", json_body=args.get("updates", {}))
    if tool_name == "mark_invoice_sent":
        return await zoho.request("POST", f"invoices/{args['invoice_id']}/status/sent")
    if tool_name == "email_invoice":
        body = {k: v for k, v in args.items() if k != "invoice_id"}
        return await zoho.request("POST", f"invoices/{args['invoice_id']}/email", json_body=body)
    if tool_name == "void_invoice":
        return await zoho.request("POST", f"invoices/{args['invoice_id']}/status/void")
    if tool_name == "delete_invoice":
        return await zoho.request("DELETE", f"invoices/{args['invoice_id']}")

    # Estimates / SO / PO / Bills
    if tool_name == "list_estimates":
        return await zoho.request("GET", "estimates")
    if tool_name == "create_estimate":
        return await zoho.request("POST", "estimates", json_body=args)
    if tool_name == "list_sales_orders":
        return await zoho.request("GET", "salesorders")
    if tool_name == "create_sales_order":
        return await zoho.request("POST", "salesorders", json_body=args)
    if tool_name == "list_purchase_orders":
        return await zoho.request("GET", "purchaseorders")
    if tool_name == "create_purchase_order":
        return await zoho.request("POST", "purchaseorders", json_body=args)
    if tool_name == "list_bills":
        return await zoho.request("GET", "bills")
    if tool_name == "create_bill":
        return await zoho.request("POST", "bills", json_body=args)

    # Expenses & Document Attachments
    if tool_name == "list_expenses":
        return await zoho.request("GET", "expenses")
    if tool_name == "create_expense":
        return await zoho.request("POST", "expenses", json_body=args)
    if tool_name == "attach_document_to_record":
        upload = storage.get_upload(args["upload_id"])
        if not upload:
            raise RuntimeError(f"Upload {args['upload_id']} not found.")
        from pathlib import Path
        data = Path(upload["disk_path"]).read_bytes()
        path = f"{args['record_type']}/{args['record_id']}/receipt"
        return await zoho.upload_attachment(
            path=path,
            filename=upload["filename"],
            data=data,
            mime_type=upload["mime_type"],
            field_name="receipt",
        )

    # Payments
    if tool_name == "list_customer_payments":
        return await zoho.request("GET", "customerpayments")
    if tool_name == "record_customer_payment":
        return await zoho.request("POST", "customerpayments", json_body=args)
    if tool_name == "list_vendor_payments":
        return await zoho.request("GET", "vendorpayments")
    if tool_name == "record_vendor_payment":
        return await zoho.request("POST", "vendorpayments", json_body=args)

    # Banking & Reports
    if tool_name == "list_bank_accounts":
        return await zoho.request("GET", "bankaccounts")
    if tool_name == "list_bank_transactions":
        params = {"account_id": args["account_id"]} if args.get("account_id") else None
        return await zoho.request("GET", "banktransactions", params=params)
    if tool_name == "get_profit_and_loss":
        return await zoho.request("GET", "reports/profitandloss", params=args or None)
    if tool_name == "get_balance_sheet":
        return await zoho.request("GET", "reports/balancesheet")
    if tool_name == "get_ar_aging_summary":
        return await zoho.request("GET", "reports/aragingsummary")
    if tool_name == "get_cash_flow":
        return await zoho.request("GET", "reports/cashflow")

    # Universal Zoho Books v3 API
    if tool_name == "zoho_books_raw_api":
        return await zoho.request(
            method=args["method"],
            path=args["path"],
            params=args.get("query_params"),
            json_body=args.get("body"),
        )

    raise ValueError(f"Unknown tool: {tool_name}")
