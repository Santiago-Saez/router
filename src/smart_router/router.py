"""Router: clasifica -> elige modelo -> gate de calidad -> escala si hace falta. Registra coste."""
from __future__ import annotations
from dataclasses import dataclass, asdict
from pathlib import Path
import json
import time

from .config import AppConfig, cost_usd
from .classifier import DifficultyClassifier
from .quality import quality_score


@dataclass
class RouteLog:
    request_id: str
    difficulty_score: float
    difficulty_label: str
    gold_difficulty: str | None
    first_model: str
    final_model: str
    escalated: bool
    quality_first: float
    quality_final: float
    in_tokens: int
    out_tokens: int
    cost_usd: float
    correct: bool
    latency_ms: int


class CostLogger:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def log(self, entry: RouteLog):
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(asdict(entry), ensure_ascii=False) + "\n")

    def read_all(self) -> list[dict]:
        if not self.path.exists():
            return []
        return [json.loads(l) for l in self.path.read_text(encoding="utf-8").splitlines() if l.strip()]


class Router:
    def __init__(self, cfg: AppConfig, cheap_backend, large_backend):
        self.cfg = cfg
        self.cheap = cheap_backend
        self.large = large_backend
        self.clf = DifficultyClassifier(
            heuristic_weight=cfg.classifier.heuristic_weight,
            model_weight=cfg.classifier.model_weight,
            model_path=cfg.classifier.model_path,
            root=cfg.root,
        )
        self.logger = CostLogger(cfg.root / cfg.logging.get("jsonl_path", "artifacts/requests.jsonl"))

    def _pick_first(self, label: str):
        return self.large if label == "hard" else self.cheap

    def handle(self, request_id: str, prompt: str, gold_difficulty: str | None = None) -> tuple[str, RouteLog]:
        t0 = time.perf_counter()
        score = self.clf.predict_proba(prompt)
        label = self.clf.label(score, self.cfg.routing.easy_threshold, self.cfg.routing.hard_threshold)
        first = self._pick_first(label)
        first_key = "large" if first is self.large else "cheap"

        out1 = first.generate(request_id, prompt, gold_difficulty or label)
        q1, _ = quality_score(out1.text, prompt, self.cfg.quality)

        escalated = False
        # Solo la zona easy/medium que empezo en cheap puede escalar (hard ya usa large).
        if (first is self.cheap and self.cfg.routing.max_escalations >= 1
                and q1 < self.cfg.routing.quality_threshold):
            out2 = self.large.generate(request_id + "#esc", prompt, gold_difficulty or label)
            q2, _ = quality_score(out2.text, prompt, self.cfg.quality)
            final_key, final_out, qf = "large", out2, q2
            escalated = True
            in_tok = out1.in_tokens + out2.in_tokens
            out_tok = out1.out_tokens + out2.out_tokens
            cost = (cost_usd(self.cfg.cheap, out1.in_tokens, out1.out_tokens)
                    + cost_usd(self.cfg.large, out2.in_tokens, out2.out_tokens))
            correct = out2.correct  # lo que ve el usuario es el reintento
        else:
            final_key, final_out, qf = first_key, out1, q1
            in_tok, out_tok = out1.in_tokens, out1.out_tokens
            model_cfg = self.cfg.large if first is self.large else self.cfg.cheap
            cost = cost_usd(model_cfg, in_tok, out_tok)
            correct = out1.correct

        latency_ms = int((time.perf_counter() - t0) * 1000)
        log = RouteLog(request_id, round(score, 4), label, gold_difficulty,
                       first_key, final_key, escalated,
                       round(q1, 4), round(qf, 4),
                       in_tok, out_tok, round(cost, 6), bool(correct), latency_ms)
        self.logger.log(log)
        return final_out.text, log
