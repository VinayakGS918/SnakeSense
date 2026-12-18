# Model Card: SnakeSense Multilingual Guidance Assistant (Phase 5)

## Architecture & Policy
- **Retrieval-Only Design:** Uses TF-IDF n-gram cosine similarity + multilingual keyword matching (`ml/guidance_rag/retriever.py`) over a static, clinician-reviewed JSON repository (`content/first_aid/guidance_assistant_faq.v1.json`) in English, Kannada, and Hindi.
- **Zero LLM Generation:** Never generates free-form medical advice, diagnoses, or antivenom prescriptions.

## Safety Controls
- **Dosage / Prescribing Guardrail:** Any query matching antivenom dosing, vial count, or drug prescription terms immediately triggers a static refusal redirecting the user to hospital care.
- **Low-Confidence Fallback:** Queries scoring below `threshold` (`0.16`) return an explicit fallback directing the user to call `108` or visit the nearest hospital.
- **Offline Availability:** The approved FAQ bundle is packaged directly into `apps/web/src/content/guidance_assistant_faq.v1.json` and cached via `public/sw.js` so guidance Q&A functions without internet access.
