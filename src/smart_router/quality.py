"""Comprobación de calidad barata (sin LLM-juez) para decidir el escalado.

Score 0..1 con reglas transparentes. Si el cheap falla el umbral -> reintento con large.
"""
from __future__ import annotations
import re

_REFUSAL = ("no puedo", "como modelo", "lo siento, no", "i'm sorry", "as an ai",
            "no soy capaz", "unable to")
_REP = re.compile(r"(.{20,}?)\1{2,}", re.S)


def quality_score(answer: str, prompt: str = "", cfg: dict | None = None) -> tuple[float, dict]:
    cfg = cfg or {}
    a = (answer or "").strip()
    p = (prompt or "").lower()
    min_chars = int(cfg.get("min_chars", 40))
    max_chars = int(cfg.get("max_chars", 8000))
    refusal_phrases = cfg.get("refusal_phrases", list(_REFUSAL))

    if not a:
        return 0.0, {"reason": "empty"}
    low = a.lower()
    if any(r in low for r in refusal_phrases):
        return 0.05, {"reason": "refusal"}

    score = 0.55  # base: respuesta no vacia y sin refusal
    notes: dict = {}

    n = len(a)
    if n < min_chars:
        score -= 0.30
        notes["too_short"] = n
    elif n > max_chars:
        score -= 0.10
        notes["too_long"] = n
    else:
        score += 0.05

    # Pide codigo y no trae codigo -> penaliza fuerte
    wants_code = any(k in p for k in ("código", "codigo", "función", "funcion", "python",
                                      "sql", "script", "bug", "debug", "regex"))
    has_code = ("```" in a) or ("def " in a) or (";" in a and "{" in a) or ("SELECT" in a.upper())
    if wants_code and not has_code:
        score -= 0.25
        notes["missing_code"] = True
    elif wants_code and has_code:
        score += 0.10

    # Pide numero/resultado y no trae digitos -> penaliza
    wants_num = any(k in p for k in ("calcula", "cuánto", "cuanto", "ecuación",
                                     "ecuacion", "resuelve", "promedio", "porcentaje"))
    if wants_num and not re.search(r"\d", a):
        score -= 0.20
        notes["missing_number"] = True

    # Repeticion degenerada
    if _REP.search(a):
        score -= 0.25
        notes["repetition"] = True

    # Variedad lexica minima (evita relleno)
    toks = re.findall(r"\w+", low)
    if len(toks) >= 20 and len(set(toks)) / len(toks) < 0.25:
        score -= 0.15
        notes["low_diversity"] = True

    return float(min(1.0, max(0.0, score))), notes
