"""Clasificador de dificultad: heurísticas + clasificador ligero (TF-IDF + LogReg).

El score final es combinacion ponderada en [0,1]:
  0 = trivial (saludo, definicion corta), 1 = dificil (razonamiento multi-paso, codigo, mates).
"""
from __future__ import annotations
import re
from pathlib import Path

import joblib

_WORD = re.compile(r"[a-záéíóúñü]+", re.I)
_CODE_HINTS = ("def ", "class ", "import ", "select ", "```", "{", ";", "function",
               "print(", "for(", "for ", "while ", "=>", "docker", "sql", "regex", "api")
_MATH_HINTS = ("∫", "∑", "√", "dx", "ecuación", "ecuacion", "teorema", "demuestra",
               "derivada", "integral", "probabilidad", "matriz", "límite", "limite")
_HARD_WORDS = ("analiza", "compara", "justifica", "diseña", "disena", "optimiza",
               "demuestra", "explica paso", "cadena de", "multi-paso", "multipaso",
               "razona", "debug", "refactoriza", "arquitectura", "tradeoff", "trade-off")
_MULTI_Q = (" y luego ", "después", "despues", "además", "ademas", "primero",
            "segundo", "paso 1", "paso 2", "1.", "2.", "3.")


def heuristic_score(prompt: str) -> tuple[float, dict]:
    """Devuelve (score 0..1, features). Puro python, sin dependencias."""
    p = prompt or ""
    n_chars = len(p)
    words = _WORD.findall(p.lower())
    n_words = max(1, len(words))
    n_sent = max(1, len(re.split(r"[.!?\n]+", p)))
    n_numbers = len(re.findall(r"\d", p))
    q_marks = p.count("?")
    code_hits = sum(1 for h in _CODE_HINTS if h in p.lower())
    math_hits = sum(1 for h in _MATH_HINTS if h in p.lower())
    hard_hits = sum(1 for h in _HARD_WORDS if h in p.lower())
    multi_hits = sum(1 for h in _MULTI_Q if h in p.lower())

    # Componentes normalizados 0..1
    length_c = min(1.0, n_chars / 900)                       # largo ~ dificil
    words_per_sent = n_words / n_sent / 25                   # sintaxis densa
    numbers_c = min(1.0, n_numbers / 12)
    code_c = min(1.0, code_hits / 3)
    math_c = min(1.0, math_hits / 2)
    hard_c = min(1.0, hard_hits / 2)
    multi_c = min(1.0, multi_hits / 3)
    questions_c = min(1.0, q_marks / 3)

    score = (
        0.22 * length_c
        + 0.10 * min(1.0, words_per_sent)
        + 0.12 * numbers_c
        + 0.18 * code_c
        + 0.16 * math_c
        + 0.12 * hard_c
        + 0.06 * multi_c
        + 0.04 * questions_c
    )
    feats = {
        "n_chars": n_chars, "n_words": n_words, "n_numbers": n_numbers,
        "code_hits": code_hits, "math_hits": math_hits, "hard_hits": hard_hits,
        "multi_hits": multi_hits,
    }
    return float(min(1.0, max(0.0, score))), feats


class DifficultyClassifier:
    def __init__(self, heuristic_weight: float = 0.5, model_weight: float = 0.5,
                 model_path: str | Path | None = None, root: Path | None = None):
        self.hw = heuristic_weight
        self.mw = model_weight
        self.model = None
        if model_path:
            mp = Path(model_path)
            if not mp.is_absolute() and root is not None:
                mp = root / mp
            if mp.exists():
                self.model = joblib.load(mp)

    def predict_proba(self, prompt: str) -> float:
        h, _ = heuristic_score(prompt)
        if self.model is None or self.mw <= 0:
            return h
        try:
            m = float(self.model.predict_proba([prompt])[0][1])
        except Exception:
            return h
        tot = self.hw + self.mw
        return (self.hw * h + self.mw * m) / tot if tot else h

    def label(self, score: float, easy: float = 0.35, hard: float = 0.65) -> str:
        if score < easy:
            return "easy"
        if score > hard:
            return "hard"
        return "medium"
