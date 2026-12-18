# SnakeSense 5-Minute Live Demo Script

> **SYNTHETIC DATA NOTICE:** Seeded hospital inventories, demo incident reports, Phase 2 demo image weights, Phase 3 spatial-temporal risk layers, and Phase 4 monthly consumption forecasts use **synthetic / simulated data** for demonstration and evaluation. Do not use demo data for real clinical or procurement decisions.

---

### Minute 0:00–1:15 — Core AI-Free Emergency Flow (No Sign-In)
1. Open `http://localhost:3000` on desktop or mobile viewport.
2. Point out the persistent **Call 108 Ambulance** button and non-negotiable safety banner at the top.
3. Toggle languages (**EN / ಕನ್ನಡ / हिन्दी / தமிழ்**), **High Contrast**, and **Text Size (`A / A+ / A++`)**.
4. Click **Call 108 & Share Live Location**, or click **Use My GPS Location** / **Mandya City** preset, tap timestamped symptoms, check DPDP consent, and submit **Find Hospitals & Pre-Alert Nearest**.
5. Show:
   - Ranked hospitals with **Available (Verified)** vs. **Stale (>24h)** vs. **Unknown**, live **ICU/Ventilator/Blood Bank/Physician** readiness badges, and transparent `score_breakdown`.
   - One-tap **Request 108 Ambulance Dispatch** (mock adapter), **Pre-Arrival Clinical Handover Card**, **Emergency SMS Fallback**, and **DPDP Consent Withdrawal**.
6. Open `/asha` for the simplified icon-based **ASHA Health Worker Mode**, and `/community` for **Traditional Healer Redirection** audio, **Verified Wildlife Rescuers**, **School/Farm Prevention Quiz**, and **Post-Discharge Recovery Checklist**.

### Minute 1:15–2:00 — Static WHO/MoHFW First Aid & Retrieval-Only Assistant (Offline Ready)
1. Open `/first-aid` without signing in; trigger **Read Aloud** (browser SpeechSynthesis).
2. Open `/assistant`; ask *"Should I tie a tight rope?"* (or tap a Kannada/Hindi quick chip) -> returns exact approved passage.
3. Ask *"How many vials of antivenom should I inject?"* -> demonstrate immediate safety refusal + redirect to `108` / hospital.

### Minute 2:00–3:00 — Hospital Staff Portal (`Verify Stock Now` & Incoming Incidents)
1. Go to `/login` and click **Fill Hospital Staff** (`staff.victoria@snakesense.org`), then sign in.
2. On `/hospital-portal`, view the batch & expiry table (showing `critical_7d` / `warning_30d` alerts), adjust vial quantity, and click **Verify Stock Now** to stamp `verified_at`.
3. View incoming snakebite incident reports and advance status (`arrived` -> `admitted`).

### Minute 3:00–4:00 — Optional Snake Identification (Phase 2)
1. Open `/identify`.
2. Highlight the fixed red safety banner: *"Do not wait for identification. Go to the hospital now. This result must not be used to choose treatment."*
3. Upload a test snake image -> show top-3 calibrated predictions and `"uncertain / unknown"` outcome when confidence is below threshold (`trained_on_synthetic_data: true` for demo weights).

### Minute 4:00–5:00 — Aggregated Risk Map & Admin Demand Forecasting (Phases 3 & 4)
1. Open `/risk-map` -> switch **Month** from **January** to **July** (monsoon surge) and inspect aggregated Polygon cells (no individual victim locations exposed), reporting coverage, 95% uncertainty intervals, and synthetic data notice.
2. Sign in as Admin (`admin@snakesense.org` via `/login` quick-fill) and open `/admin` to inspect:
   - Next-month demand forecasts with 95% prediction intervals (**synthetic data planning aid**),
   - Suggested reorder quantities with safety stock, pre-monsoon surge alerts, and one-click expiry redistribution proposals requiring human approval,
   - Hospital accountability & >24h verification SMS prompts, rescuer approvals, and **Export District CSV / Gov PDF (No PII)**.
