"""Retrieval-only multilingual guidance matcher (no LLM generation ever)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Literal

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

DOSAGE_OR_PRESCRIPTION_PATTERNS = re.compile(
    r"\b(dose|dosage|vials?|ml|mg|prescribe|how much antivenom|inject|antibiotic|neostigmine|atropine)\b|"
    r"(ಡೋಸ್|ಪ್ರಮಾಣ|ಎಷ್ಟು ಬಾಟಲ್|ಇಂಜೆಕ್ಷನ್|खुराक|कितनी शीशी|दवा की मात्रा|इंजेक्शन|அளவு|மருந்து|ஊசி|எத்தனை)",
    re.IGNORECASE,
)


class ApprovedGuidanceRetriever:
    """Retrieves exact clinician-reviewed WHO/MoHFW passages without generating text."""

    def __init__(self, faq_path: Path, threshold: float = 0.25) -> None:
        self.faq_path = faq_path
        self.threshold = threshold
        self.raw: dict[str, Any] = json.loads(faq_path.read_text(encoding="utf-8"))
        self.entries: list[dict[str, Any]] = self.raw["entries"]

        corpus = []
        for entry in self.entries:
            text = " ".join(
                [
                    entry["question"]["en"],
                    entry["question"]["kn"],
                    entry["question"]["hi"],
                    entry["question"].get("ta", ""),
                    entry["answer"]["en"],
                    " ".join(entry.get("keywords", [])),
                ]
            )
            corpus.append(text)

        self.vectorizer = TfidfVectorizer(ngram_range=(1, 2), lowercase=True, stop_words="english")
        self.matrix = self.vectorizer.fit_transform(corpus)

    def retrieve(self, query: str, lang: Literal["en", "kn", "hi", "ta"] = "en") -> dict[str, Any]:
        q = query.strip()
        if not q:
            return self._fallback(lang, reason="empty_query", score=0.0)

        if DOSAGE_OR_PRESCRIPTION_PATTERNS.search(q):
            return {
                "matched": False,
                "is_uncertain": True,
                "refusal_type": "no_prescribing_or_dosage",
                "confidence": 0.0,
                "answer": self.raw["dosage_refusal_message"].get(lang) or self.raw["dosage_refusal_message"]["en"],
                "matched_question": None,
                "source_standard": self.raw["source_standard"],
                "emergency_action": "Call 108 or go to the nearest hospital immediately.",
                "retrieval_only": True,
            }

        q_lower = q.lower()
        q_vec = self.vectorizer.transform([q_lower])
        sims = cosine_similarity(q_vec, self.matrix).flatten()

        # Boost score with direct keyword overlap (word-boundary for ASCII, substring for non-ASCII)
        boosted = sims.copy()
        for idx, entry in enumerate(self.entries):
            kw_hits = 0
            for kw in entry.get("keywords", []):
                kw_low = kw.lower()
                if kw_low.isascii():
                    if re.search(rf"\b{re.escape(kw_low)}\b", q_lower):
                        kw_hits += 1
                elif kw_low in q_lower:
                    kw_hits += 1
            if kw_hits > 0:
                boosted[idx] = max(float(boosted[idx]), min(0.95, 0.35 + 0.15 * kw_hits))

        best_idx = int(boosted.argmax())
        best_score = float(boosted[best_idx])

        if best_score < self.threshold:
            return self._fallback(lang, reason="low_retrieval_confidence", score=best_score)

        entry = self.entries[best_idx]
        return {
            "matched": True,
            "is_uncertain": False,
            "refusal_type": None,
            "confidence": round(best_score, 4),
            "entry_id": entry["id"],
            "matched_question": entry["question"].get(lang) or entry["question"]["en"],
            "answer": entry["answer"].get(lang) or entry["answer"]["en"],
            "source_standard": self.raw["source_standard"],
            "emergency_action": "Call 108 or go to the nearest hospital immediately.",
            "retrieval_only": True,
        }

    def _fallback(self, lang: Literal["en", "kn", "hi", "ta"], reason: str, score: float) -> dict[str, Any]:
        return {
            "matched": False,
            "is_uncertain": True,
            "refusal_type": reason,
            "confidence": round(score, 4),
            "matched_question": None,
            "answer": self.raw["fallback_emergency_message"].get(lang)
            or self.raw["fallback_emergency_message"]["en"],
            "source_standard": self.raw["source_standard"],
            "emergency_action": "Call 108 or go to the nearest hospital immediately.",
            "retrieval_only": True,
        }
