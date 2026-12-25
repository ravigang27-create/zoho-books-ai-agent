from __future__ import annotations

import copy
import re
import uuid
from datetime import date, timedelta
from typing import Any


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


class DemoZohoBooksStore:
    """Realistic Indian Zoho Books mock store for testing without live Zoho keys."""

    def __init__(self) -> None:
        today = date.today()
        self.organization = {
            "organization_id": "demo_org_in_001",
            "name": "Shree Ganesh Traders (Demo)",
            "currency_code": "INR",
            "currency_symbol": "₹",
            "fiscal_year_start_month": 3,
            "country": "India",
            "state": "Maharashtra",
            "gst_no": "27ABCDE1234F1Z5",
            "address": {"city": "Pune", "state": "Maharashtra", "country": "India"},
        }
        self.taxes = [
            {"tax_id": "tax_gst5", "tax_name": "GST5", "tax_percentage": 5, "tax_type": "tax_group"},
            {"tax_id": "tax_gst12", "tax_name": "GST12", "tax_percentage": 12, "tax_type": "tax_group"},
            {"tax_id": "tax_gst18", "tax_name": "GST18", "tax_percentage": 18, "tax_type": "tax_group"},
            {"tax_id": "tax_gst28", "tax_name": "GST28", "tax_percentage": 28, "tax_type": "tax_group"},
        ]
        self.accounts = [
            {"account_id": "acc_cash", "account_name": "Petty Cash", "account_type": "cash", "balance": 18500},
            {"account_id": "acc_bank", "account_name": "HDFC Current Account", "account_type": "bank", "balance": 248750},
            {"account_id": "acc_sales", "account_name": "Sales", "account_type": "income", "balance": 612400},
            {"account_id": "acc_cogs", "account_name": "Cost of Goods Sold", "account_type": "cost_of_goods_sold", "balance": 324000},
            {"account_id": "acc_rent", "account_name": "Shop Rent", "account_type": "expense", "balance": 75000},
            {"account_id": "acc_util", "account_name": "Electricity & Internet", "account_type": "expense", "balance": 14200},
            {"account_id": "acc_misc", "account_name": "General Expenses", "account_type": "expense", "balance": 11800},
        ]
        self.warehouses = [
            {"warehouse_id": "wh_pune", "warehouse_name": "Pune Main Godown", "is_primary": True},
            {"warehouse_id": "wh_shop", "warehouse_name": "Retail Shop Front", "is_primary": False},
        ]
        self.items: list[dict[str, Any]] = [
            {
                "item_id": "item_001",
                "name": "Wireless Barcode Scanner",
                "sku": "WBS-240",
                "rate": 1850.0,
                "purchase_rate": 1250.0,
                "unit": "pcs",
                "hsn_or_sac": "847160",
                "tax_percentage": 18,
                "stock_on_hand": 14,
                "reorder_level": 10,
                "product_type": "goods",
                "status": "active",
            },
            {
                "item_id": "item_002",
                "name": "Thermal Receipt Paper Roll 80mm",
                "sku": "TRP-80",
                "rate": 95.0,
                "purchase_rate": 62.0,
                "unit": "roll",
                "hsn_or_sac": "481190",
                "tax_percentage": 12,
                "stock_on_hand": 6,
                "reorder_level": 25,
                "product_type": "goods",
                "status": "active",
            },
            {
                "item_id": "item_003",
                "name": "LED Tube Light 20W",
                "sku": "LED-20W",
                "rate": 240.0,
                "purchase_rate": 160.0,
                "unit": "pcs",
                "hsn_or_sac": "940540",
                "tax_percentage": 18,
                "stock_on_hand": 42,
                "reorder_level": 15,
                "product_type": "goods",
                "status": "active",
            },
            {
                "item_id": "item_004",
                "name": "PVC Electrical Tape (Pack of 10)",
                "sku": "PVC-10",
                "rate": 180.0,
                "purchase_rate": 115.0,
                "unit": "pack",
                "hsn_or_sac": "391910",
                "tax_percentage": 18,
                "stock_on_hand": 4,
                "reorder_level": 12,
                "product_type": "goods",
                "status": "active",
            },
        ]
        self.contacts: list[dict[str, Any]] = [
            {
                "contact_id": "con_001",
                "contact_name": "Patil Hardware Stores",
                "company_name": "Patil Hardware Stores",
                "contact_type": "customer",
                "phone": "+91 98220 11223",
                "email": "patil.hardware@example.in",
                "gst_no": "27AAACP1234A1Z2",
                "place_of_supply": "MH",
                "outstanding_receivable_amount": 18450.0,
            },
            {
                "contact_id": "con_002",
                "contact_name": "Deshmukh Electronics",
                "company_name": "Deshmukh Electronics",
                "contact_type": "customer",
                "phone": "+91 98500 44556",
                "email": "billing@deshmukhelec.example.in",
                "gst_no": "27BBBCD5678B1Z9",
                "place_of_supply": "MH",
                "outstanding_receivable_amount": 12600.0,
            },
            {
                "contact_id": "con_003",
                "contact_name": "Mahalaxmi Wholesale Distributors",
                "company_name": "Mahalaxmi Wholesale Distributors",
                "contact_type": "vendor",
                "phone": "+91 97650 77889",
                "email": "sales@mahalaxmidist.example.in",
                "gst_no": "27CCCMW9012C1Z4",
                "place_of_supply": "MH",
                "outstanding_payable_amount": 9800.0,
            },
        ]
        self.invoices: list[dict[str, Any]] = [
            {
                "invoice_id": "inv_001",
                "invoice_number": "INV-2026-001",
                "customer_id": "con_001",
                "customer_name": "Patil Hardware Stores",
                "date": str(today - timedelta(days=12)),
                "due_date": str(today - timedelta(days=2)),
                "status": "overdue",
                "total": 18450.0,
                "balance": 18450.0,
                "line_items": [
                    {"item_id": "item_001", "name": "Wireless Barcode Scanner", "quantity": 8, "rate": 1850.0, "item_total": 14800.0},
                ],
            },
            {
                "invoice_id": "inv_002",
                "invoice_number": "INV-2026-002",
                "customer_id": "con_002",
                "customer_name": "Deshmukh Electronics",
                "date": str(today - timedelta(days=4)),
                "due_date": str(today + timedelta(days=11)),
                "status": "sent",
                "total": 12600.0,
                "balance": 12600.0,
                "line_items": [
                    {"item_id": "item_003", "name": "LED Tube Light 20W", "quantity": 40, "rate": 240.0, "item_total": 9600.0},
                ],
            },
        ]
        self.estimates: list[dict[str, Any]] = []
        self.sales_orders: list[dict[str, Any]] = []
        self.bills: list[dict[str, Any]] = [
            {
                "bill_id": "bill_001",
                "bill_number": "MWD-884",
                "vendor_id": "con_003",
                "vendor_name": "Mahalaxmi Wholesale Distributors",
                "date": str(today - timedelta(days=6)),
                "due_date": str(today + timedelta(days=9)),
                "status": "open",
                "total": 9800.0,
                "balance": 9800.0,
                "line_items": [],
            }
        ]
        self.purchase_orders: list[dict[str, Any]] = []
        self.expenses: list[dict[str, Any]] = [
            {
                "expense_id": "exp_001",
                "account_id": "acc_util",
                "account_name": "Electricity & Internet",
                "date": str(today - timedelta(days=3)),
                "amount": 2450.0,
                "total": 2450.0,
                "description": "Shop electricity bill - MSEDCL",
                "reference_number": "MSE-2026-12",
                "has_attachment": False,
            },
            {
                "expense_id": "exp_002",
                "account_id": "acc_misc",
                "account_name": "General Expenses",
                "date": str(today - timedelta(days=1)),
                "amount": 680.0,
                "total": 680.0,
                "description": "Tempo delivery charges",
                "reference_number": "TMP-109",
                "has_attachment": False,
            },
        ]
        self.customer_payments: list[dict[str, Any]] = []
        self.vendor_payments: list[dict[str, Any]] = []
        self.inventory_adjustments: list[dict[str, Any]] = []
        self.generic_records: dict[str, list[dict[str, Any]]] = {}

    def _next_invoice_number(self) -> str:
        return f"INV-2026-{len(self.invoices) + 1:03d}"

    def _find_contact_name(self, contact_id: str | None) -> str:
        if not contact_id:
            return "Walk-in Customer"
        for c in self.contacts:
            if c["contact_id"] == contact_id:
                return c["contact_name"]
        return contact_id

    def _dashboard(self) -> dict[str, Any]:
        receivables = sum(float(i.get("balance", 0)) for i in self.invoices if i.get("status") not in {"paid", "void"})
        payables = sum(float(b.get("balance", 0)) for b in self.bills if b.get("status") not in {"paid", "void"})
        overdue_invoices = [i for i in self.invoices if i.get("status") == "overdue"]
        low_stock = [it for it in self.items if float(it.get("stock_on_hand", 0)) <= float(it.get("reorder_level", 10))]
        month_expenses = sum(float(e.get("total", e.get("amount", 0))) for e in self.expenses)
        return {
            "mode": "demo",
            "organization_name": self.organization["name"],
            "currency_symbol": "₹",
            "total_receivables": round(receivables, 2),
            "total_payables": round(payables, 2),
            "overdue_invoices_count": len(overdue_invoices),
            "low_stock_count": len(low_stock),
            "total_items": len(self.items),
            "total_contacts": len(self.contacts),
            "expenses_total": round(month_expenses, 2),
            "low_stock_items": copy.deepcopy(low_stock[:5]),
            "recent_invoices": copy.deepcopy(list(reversed(self.invoices))[:5]),
            "recent_expenses": copy.deepcopy(list(reversed(self.expenses))[:5]),
        }

    def request(
        self,
        method: str,
        path: str,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        method = method.upper()
        clean = path.strip("/").split("?")[0]
        params = params or {}
        body = json_body or {}

        # Organizations
        if clean == "organizations":
            return {"code": 0, "organizations": [copy.deepcopy(self.organization)]}

        # Taxes / Accounts / Warehouses
        if clean == "settings/taxes":
            return {"code": 0, "taxes": copy.deepcopy(self.taxes)}
        if clean == "chartofaccounts":
            return {"code": 0, "chartofaccounts": copy.deepcopy(self.accounts)}
        if clean == "settings/warehouses":
            return {"code": 0, "warehouses": copy.deepcopy(self.warehouses)}

        # Items
        if clean == "items":
            if method == "GET":
                search = str(params.get("search_text") or params.get("name") or "").lower()
                items = [
                    it for it in self.items
                    if not search or search in it["name"].lower() or search in str(it.get("sku", "")).lower()
                ]
                return {"code": 0, "items": copy.deepcopy(items)}
            if method == "POST":
                item = {
                    "item_id": _new_id("item"),
                    "name": body.get("name", "Unnamed Item"),
                    "sku": body.get("sku", ""),
                    "rate": float(body.get("rate", 0)),
                    "purchase_rate": float(body.get("purchase_rate", 0)),
                    "unit": body.get("unit", "pcs"),
                    "hsn_or_sac": body.get("hsn_or_sac", ""),
                    "tax_percentage": body.get("tax_percentage", 18),
                    "stock_on_hand": float(body.get("initial_stock", body.get("stock_on_hand", 0))),
                    "reorder_level": float(body.get("reorder_level", 10)),
                    "product_type": body.get("product_type", "goods"),
                    "description": body.get("description", ""),
                    "status": "active",
                }
                self.items.append(item)
                return {"code": 0, "message": "The item has been added.", "item": copy.deepcopy(item)}

        m = re.fullmatch(r"items/([^/]+)", clean)
        if m:
            item_id = m.group(1)
            item = next((i for i in self.items if i["item_id"] == item_id), None)
            if not item:
                return {"code": 1002, "message": f"Item {item_id} not found."}
            if method == "GET":
                return {"code": 0, "item": copy.deepcopy(item)}
            if method in {"PUT", "PATCH"}:
                item.update(body)
                return {"code": 0, "message": "Item updated.", "item": copy.deepcopy(item)}
            if method == "DELETE":
                self.items.remove(item)
                return {"code": 0, "message": "Item deleted."}

        # Inventory Adjustments
        if clean == "inventoryadjustments":
            if method == "GET":
                return {"code": 0, "inventory_adjustments": copy.deepcopy(self.inventory_adjustments)}
            if method == "POST":
                adj = {"inventory_adjustment_id": _new_id("adj"), **body}
                for line in body.get("line_items", []):
                    item = next((i for i in self.items if i["item_id"] == line.get("item_id")), None)
                    if item:
                        delta = float(line.get("quantity_adjusted", 0))
                        item["stock_on_hand"] = max(0.0, float(item.get("stock_on_hand", 0)) + delta)
                self.inventory_adjustments.append(adj)
                return {"code": 0, "message": "Inventory adjusted.", "inventory_adjustment": copy.deepcopy(adj)}

        # Contacts
        if clean == "contacts":
            if method == "GET":
                search = str(params.get("search_text") or params.get("contact_name") or "").lower()
                ctype = str(params.get("contact_type") or "").lower()
                contacts = [
                    c for c in self.contacts
                    if (not search or search in c["contact_name"].lower())
                    and (not ctype or c.get("contact_type") == ctype)
                ]
                return {"code": 0, "contacts": copy.deepcopy(contacts)}
            if method == "POST":
                contact = {
                    "contact_id": _new_id("con"),
                    "contact_name": body.get("contact_name", "New Contact"),
                    "company_name": body.get("company_name", body.get("contact_name", "")),
                    "contact_type": body.get("contact_type", "customer"),
                    "phone": body.get("phone", ""),
                    "email": body.get("email", ""),
                    "gst_no": body.get("gst_no", ""),
                    "place_of_supply": body.get("place_of_supply", "MH"),
                    "outstanding_receivable_amount": 0.0,
                    "outstanding_payable_amount": 0.0,
                }
                self.contacts.append(contact)
                return {"code": 0, "message": "The contact has been added.", "contact": copy.deepcopy(contact)}

        m = re.fullmatch(r"contacts/([^/]+)", clean)
        if m:
            cid = m.group(1)
            c = next((x for x in self.contacts if x["contact_id"] == cid), None)
            if not c:
                return {"code": 1002, "message": f"Contact {cid} not found."}
            if method == "GET":
                return {"code": 0, "contact": copy.deepcopy(c)}
            if method in {"PUT", "PATCH"}:
                c.update(body)
                return {"code": 0, "message": "Contact updated.", "contact": copy.deepcopy(c)}
            if method == "DELETE":
                self.contacts.remove(c)
                return {"code": 0, "message": "Contact deleted."}

        # Invoices
        if clean == "invoices":
            if method == "GET":
                status = str(params.get("status") or "").lower()
                invs = [i for i in self.invoices if not status or i.get("status") == status]
                return {"code": 0, "invoices": copy.deepcopy(invs)}
            if method == "POST":
                line_items = body.get("line_items", [])
                total = 0.0
                resolved_lines = []
                for li in line_items:
                    qty = float(li.get("quantity", 1))
                    rate = float(li.get("rate", 0))
                    name = li.get("name", "")
                    if li.get("item_id"):
                        item = next((x for x in self.items if x["item_id"] == li["item_id"]), None)
                        if item:
                            name = name or item["name"]
                            rate = rate or float(item["rate"])
                            item["stock_on_hand"] = max(0.0, float(item["stock_on_hand"]) - qty)
                    lt = round(qty * rate, 2)
                    total += lt
                    resolved_lines.append({**li, "name": name, "quantity": qty, "rate": rate, "item_total": lt})
                inv = {
                    "invoice_id": _new_id("inv"),
                    "invoice_number": body.get("invoice_number") or self._next_invoice_number(),
                    "customer_id": body.get("customer_id"),
                    "customer_name": self._find_contact_name(body.get("customer_id")),
                    "date": body.get("date") or str(date.today()),
                    "due_date": body.get("due_date") or str(date.today() + timedelta(days=15)),
                    "status": "draft",
                    "total": round(total, 2),
                    "balance": round(total, 2),
                    "line_items": resolved_lines,
                    "notes": body.get("notes", ""),
                }
                self.invoices.append(inv)
                return {"code": 0, "message": "The invoice has been created.", "invoice": copy.deepcopy(inv)}

        m = re.fullmatch(r"invoices/([^/]+)(?:/(status/sent|status/void|email))?", clean)
        if m:
            inv_id, sub = m.group(1), m.group(2)
            inv = next((x for x in self.invoices if x["invoice_id"] == inv_id), None)
            if not inv:
                return {"code": 1002, "message": f"Invoice {inv_id} not found."}
            if sub == "status/sent" and method == "POST":
                inv["status"] = "sent"
                return {"code": 0, "message": "Invoice marked as sent.", "invoice": copy.deepcopy(inv)}
            if sub == "status/void" and method == "POST":
                inv["status"] = "void"
                inv["balance"] = 0.0
                return {"code": 0, "message": "Invoice voided.", "invoice": copy.deepcopy(inv)}
            if sub == "email" and method == "POST":
                inv["status"] = "sent"
                return {"code": 0, "message": f"Demo email queued for {inv['invoice_number']}."}
            if method == "GET":
                return {"code": 0, "invoice": copy.deepcopy(inv)}
            if method in {"PUT", "PATCH"}:
                inv.update(body)
                return {"code": 0, "message": "Invoice updated.", "invoice": copy.deepcopy(inv)}
            if method == "DELETE":
                self.invoices.remove(inv)
                return {"code": 0, "message": "The invoice has been deleted."}

        # Estimates, Sales Orders, Purchase Orders, Bills, Expenses
        collection_map = {
            "estimates": (self.estimates, "est", "estimate"),
            "salesorders": (self.sales_orders, "so", "salesorder"),
            "purchaseorders": (self.purchase_orders, "po", "purchaseorder"),
            "bills": (self.bills, "bill", "bill"),
            "expenses": (self.expenses, "exp", "expense"),
            "customerpayments": (self.customer_payments, "cpay", "payment"),
            "vendorpayments": (self.vendor_payments, "vpay", "vendorpayment"),
        }
        if clean in collection_map:
            store_list, prefix, singular = collection_map[clean]
            if method == "GET":
                return {"code": 0, clean: copy.deepcopy(store_list)}
            if method == "POST":
                rec = {f"{singular}_id": _new_id(prefix), "date": str(date.today()), **body}
                if clean == "bills":
                    total = sum(float(li.get("quantity", 1)) * float(li.get("rate", 0)) for li in body.get("line_items", []))
                    rec["bill_id"] = rec.pop("bill_id", _new_id("bill"))
                    rec["vendor_name"] = self._find_contact_name(body.get("vendor_id"))
                    rec["total"] = round(float(body.get("total", total)), 2)
                    rec["balance"] = rec["total"]
                    rec["status"] = "open"
                elif clean == "expenses":
                    rec["expense_id"] = _new_id("exp")
                    rec["total"] = round(float(body.get("amount", body.get("total", 0))), 2)
                elif clean == "customerpayments":
                    amt = float(body.get("amount", 0))
                    for inv_pay in body.get("invoices", []):
                        inv = next((x for x in self.invoices if x["invoice_id"] == inv_pay.get("invoice_id")), None)
                        if inv:
                            applied = float(inv_pay.get("amount_applied", amt))
                            inv["balance"] = max(0.0, round(float(inv["balance"]) - applied, 2))
                            if inv["balance"] == 0:
                                inv["status"] = "paid"
                elif clean == "vendorpayments":
                    amt = float(body.get("amount", 0))
                    for bp in body.get("bills", []):
                        bill = next((x for x in self.bills if x["bill_id"] == bp.get("bill_id")), None)
                        if bill:
                            applied = float(bp.get("amount_applied", amt))
                            bill["balance"] = max(0.0, round(float(bill["balance"]) - applied, 2))
                            if bill["balance"] == 0:
                                bill["status"] = "paid"
                store_list.append(rec)
                return {"code": 0, "message": f"{singular.capitalize()} created.", singular: copy.deepcopy(rec)}

        # Receipt attachment in demo mode
        m = re.fullmatch(r"(expenses|bills)/([^/]+)/receipt", clean)
        if m and method == "POST":
            coll, rec_id = m.group(1), m.group(2)
            target = self.expenses if coll == "expenses" else self.bills
            id_key = "expense_id" if coll == "expenses" else "bill_id"
            rec = next((x for x in target if x.get(id_key) == rec_id), None)
            if rec:
                rec["has_attachment"] = True
            return {"code": 0, "message": f"Receipt attached to {coll[:-1]} {rec_id} (demo mode)."}

        # Bank accounts / transactions
        if clean == "bankaccounts":
            bank_accs = [a for a in self.accounts if a["account_type"] in {"bank", "cash"}]
            return {"code": 0, "bankaccounts": copy.deepcopy(bank_accs)}
        if clean == "banktransactions":
            return {"code": 0, "banktransactions": []}

        # Reports
        if clean == "reports/profitandloss":
            revenue = sum(float(i.get("total", 0)) for i in self.invoices if i.get("status") != "void")
            expenses = sum(float(e.get("total", e.get("amount", 0))) for e in self.expenses)
            bills_total = sum(float(b.get("total", 0)) for b in self.bills)
            return {
                "code": 0,
                "report": {
                    "name": "Profit and Loss (Demo)",
                    "currency": "INR",
                    "operating_income": round(revenue, 2),
                    "cost_of_goods_sold": round(bills_total, 2),
                    "gross_profit": round(revenue - bills_total, 2),
                    "operating_expenses": round(expenses, 2),
                    "net_profit": round(revenue - bills_total - expenses, 2),
                },
            }
        if clean == "reports/balancesheet":
            cash = sum(float(a["balance"]) for a in self.accounts if a["account_type"] in {"cash", "bank"})
            ar = sum(float(i.get("balance", 0)) for i in self.invoices if i.get("status") not in {"paid", "void"})
            ap = sum(float(b.get("balance", 0)) for b in self.bills if b.get("status") not in {"paid", "void"})
            return {
                "code": 0,
                "report": {
                    "name": "Balance Sheet (Demo)",
                    "currency": "INR",
                    "cash_and_bank": round(cash, 2),
                    "accounts_receivable": round(ar, 2),
                    "accounts_payable": round(ap, 2),
                    "net_working_capital": round(cash + ar - ap, 2),
                },
            }
        if clean == "reports/aragingsummary":
            unpaid = [
                {
                    "customer_name": i["customer_name"],
                    "invoice_number": i["invoice_number"],
                    "due_date": i["due_date"],
                    "status": i["status"],
                    "balance": i["balance"],
                }
                for i in self.invoices if i.get("status") not in {"paid", "void"}
            ]
            return {"code": 0, "report": {"name": "AR Aging Summary (Demo)", "items": unpaid}}
        if clean == "reports/cashflow":
            return {
                "code": 0,
                "report": {
                    "name": "Cash Flow (Demo)",
                    "currency": "INR",
                    "beginning_cash": 215000.0,
                    "cash_in": 68400.0,
                    "cash_out": 16150.0,
                    "ending_cash": 267250.0,
                },
            }

        # Universal fallback for any other Zoho Books v3 endpoint in demo mode
        if method == "GET":
            return {"code": 0, "demo_note": f"Demo store mock GET /{clean}", "data": self.generic_records.get(clean, [])}
        rec = {"id": _new_id("gen"), **body}
        self.generic_records.setdefault(clean, []).append(rec)
        return {"code": 0, "demo_note": f"Demo store mock {method} /{clean}", "data": rec}
