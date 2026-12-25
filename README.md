# Zoho Books AI Agent (Android + FastAPI Backend)

Voice + Photo + Text AI agent for managing your **Zoho Books** account in **Marathi (मराठी)** and **English**.

> **मोबाईल बंद किंवा स्क्रीन ऑफ असतानाही चालेल का?**  
> **हो!** एआय एजंटचा मेंदू (FastAPI बॅकएंड) आणि Zoho Books चे कनेक्शन **क्लाउड सर्व्हरवर 24x7** चालते. त्यामुळे:
> - तुम्ही बोलून/फोटो पाठवून कमांड दिल्यानंतर लगेच स्क्रीन ऑफ किंवा ॲप बंद केले तरी **ते काम सर्व्हरवर पूर्ण होईल**.
> - पुढच्या टप्प्यात शेड्युल्ड टास्क्स (उदा. रोज सकाळी ९ वाजता कमी स्टॉक / थकीत बिल रिपोर्ट) मोबाईल बंद असतानाही सर्व्हरवर आपोआप चालतात.
> - फक्त नवीन आवाज ऐकण्यासाठी किंवा नवीन फोटो पाठवण्यासाठी मोबाईल चालू असायला हवा.

---

## Project Structure

```
zoho_books_agent/
├── backend/                  # Python FastAPI + Gemini 2.5 Flash + Zoho Books v3 API
│   ├── app/
│   │   ├── main.py           # REST API (chat, audio/image upload, dashboard, confirmations, OAuth)
│   │   ├── agent.py          # Multimodal Marathi/English AI agent loop + demo rules fallback
│   │   ├── tools.py          # 35+ Zoho Books tools + universal zoho_books_raw_api
│   │   ├── zoho_client.py    # Async Zoho Books v3 client (live/demo) + SSRF path guard
│   │   ├── zoho_oauth.py     # Zoho India (zoho.in) OAuth 2.0 + auto token refresh
│   │   ├── demo_store.py     # Realistic Indian Zoho Books demo store (GST, ₹ INR)
│   │   ├── storage.py        # SQLite conversations, uploads, pending confirmations
│   │   └── config.py         # Environment config
│   ├── tests/test_backend.py # Automated pytest suite
│   ├── Dockerfile            # Ready for 24x7 cloud hosting (Render / Railway / Fly.io / VPS)
│   ├── .env.example
│   └── requirements.txt
└── android_app/              # Flutter Android App (Material 3)
    ├── lib/
    │   ├── main.dart
    │   ├── api_service.dart
    │   ├── app_settings.dart
    │   ├── models.dart
    │   └── screens/
    │       ├── chat_screen.dart      # Voice recorder + Camera/Gallery + Confirmation cards + TTS
    │       ├── dashboard_screen.dart # Receivables, Payables, Expenses, Low Stock Alerts
    │       └── settings_screen.dart  # Backend URL, Auth Token, Language, Zoho OAuth Connect
    └── android/app/src/main/AndroidManifest.xml
```

---

## 1. Run Backend Locally (Demo Mode — zero keys needed!)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Run tests:
```bash
pytest -v
```

---

## 2. Connect Real Gemini AI + Real Zoho Books (`zoho.in`)

Edit `backend/.env`:

1. **Gemini API Key** (for real Marathi/English voice understanding, bill/receipt OCR, and smart tool calling):
   - Get a key from Google AI Studio and set `GEMINI_API_KEY=...`
2. **Zoho Books India OAuth** (`https://api-console.zoho.in/`):
   - Create a **Server-based Application** (or **Self Client** for quickest setup):
     - Set Redirect URI to `https://<your-backend-domain>/auth/zoho/callback` (or `http://localhost:8000/auth/zoho/callback` locally).
   - Fill in `ZOHO_DC=in`, `ZOHO_CLIENT_ID`, `ZOHO_CLIENT_SECRET`, `ZOHO_REDIRECT_URI`, and optionally `ZOHO_ORGANIZATION_ID`.
   - Set `DEMO_MODE=false`.
   - Set a strong random `APP_AUTH_TOKEN` (and enter the same token inside the Android app's **Settings** tab).
3. Open **Settings → Connect Zoho Books (OAuth)** in the Android app (or visit `/auth/zoho/login` in a browser) to authorize your Zoho Books organization.

---

## 3. Deploy Backend 24x7 (So it works even when your phone is off)

Deploy `backend/Dockerfile` to any cloud host with HTTPS and a persistent volume mounted at `/app/data`:
- **Render / Railway / Fly.io / Oracle Cloud / DigitalOcean VPS**
- Put the HTTPS URL (e.g., `https://zoho-agent.onrender.com`) in the Android app's **Settings → Backend Server URL**.

---

## 4. Build & Install the Android APK

```bash
cd android_app
flutter pub get
flutter build apk --debug
# APK output: android_app/build/app/outputs/flutter-apk/app-debug.apk
```

For a release build (with your own keystore), run `flutter build apk --release`.

Copy `app-debug.apk` to your Android phone and install it (allow "Install unknown apps" when prompted).

---

## What the Agent Can Do in Zoho Books
- **Items / Inventory:** List, search, add new items (HSN/SAC, GST %, SKU, opening stock), update prices/stock, inventory adjustments.
- **Contacts:** Create/search/update Customers & Vendors (GSTIN, place of supply).
- **Invoices & Quotes:** Create, list, update, mark sent, email *(asks confirmation)*, void *(asks confirmation)*, delete *(asks confirmation)*.
- **Bills, POs & Sales Orders:** Scan bill photos, create vendor bills/POs/SOs, attach receipt photos directly to Zoho Books expenses/bills.
- **Expenses & Payments:** Record expenses (with receipt attachment), record customer/vendor payments *(asks confirmation)*.
- **Banking & Reports:** Bank/cash balances, transactions, Profit & Loss, Balance Sheet, AR Aging, Cash Flow.
- **Universal Escape Hatch (`zoho_books_raw_api`):** Supports any remaining Zoho Books v3 API endpoint (`creditnotes`, `vendorcredits`, `journals`, `recurringinvoices`, `deliverychallans`, `projects`, `timesheets`, `currencies`, `settings/*`, etc.). Destructive (`DELETE`) and sensitive write calls always show a **Confirm / Cancel** card in the app before executing.
