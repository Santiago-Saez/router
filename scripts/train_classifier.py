"""Entrena el clasificador ligero (TF-IDF + LogReg) sobre eval_200 gold labels."""
from __future__ import annotations
import json
from pathlib import Path
import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, accuracy_score

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "eval_200.jsonl"


def load():
    rows = [json.loads(l) for l in DATA.read_text(encoding="utf-8").splitlines() if l.strip()]
    X = [r["prompt"] for r in rows]
    # Binario: hard (1) vs no-hard (0) -> el router necesita detectar lo difícil
    y = [1 if r["difficulty"] == "hard" else 0 for r in rows]
    return X, y


def main():
    X, y = load()
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.25, random_state=42, stratify=y)
    pipe = Pipeline([
        ("tfidf", TfidfVectorizer(max_features=4000, ngram_range=(1, 2), sublinear_tf=True)),
        ("clf", LogisticRegression(max_iter=1000, class_weight="balanced")),
    ])
    pipe.fit(Xtr, ytr)
    pred = pipe.predict(Xte)
    print(f"acc test: {accuracy_score(yte, pred):.3f}")
    print(classification_report(yte, pred, target_names=["no-hard", "hard"]))
    out = ROOT / "artifacts" / "clf.joblib"
    out.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipe, out)
    print(f"OK -> {out}")


if __name__ == "__main__":
    main()
