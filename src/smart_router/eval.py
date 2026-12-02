"""Eval con 200 peticiones: compara todo-large (baseline) vs router vs todo-cheap.

Calidad = acierto del simulador (RNG sembrado -> reproducible).
Coste = precios declarados en config.yaml (tokens estimados/informados).
"""
from __future__ import annotations
import json
from pathlib import Path

from .config import load_config, cost_usd, estimate_tokens
from .models import SimulatedBackend
from .router import Router
from .dashboard import render_dashboard


def _large_baseline_cost(cfg, items) -> float:
    tot = 0.0
    for it in items:
        itok = estimate_tokens(it["prompt"])
        otok = int(cfg.large.avg_output_tokens.get(it["difficulty"], 300))
        tot += cost_usd(cfg.large, itok, otok)
    return tot


def run_eval(config_path: str = "config.yaml", write_dashboard: bool = True, seed: int | None = None) -> dict:
    cfg = load_config(config_path)
    if seed is not None:
        cfg.eval["seed"] = seed
    items = [json.loads(l) for l in
             (cfg.root / cfg.eval.get("dataset_path", "data/eval_200.jsonl")).read_text(encoding="utf-8").splitlines()
             if l.strip()]
    seed = int(cfg.eval.get("seed", 42))

    # Limpia log anterior para que el panel refleje solo esta eval
    log_path = cfg.root / cfg.logging.get("jsonl_path", "artifacts/requests.jsonl")
    if log_path.exists():
        log_path.unlink()

    router = Router(cfg, SimulatedBackend(cfg.cheap, seed), SimulatedBackend(cfg.large, seed))
    logs = []
    for it in items:
        _, log = router.handle(it["id"], it["prompt"], it["difficulty"])
        logs.append(log.__dict__ if hasattr(log, "__dict__") else log)

    # Baselines con el MISMO simulador (comparación justa, mismo seed)
    cheap_b, large_b = SimulatedBackend(cfg.cheap, seed), SimulatedBackend(cfg.large, seed)
    acc_router = sum(1 for l in logs if l["correct"]) / len(logs)
    # Baselines + desglose por dificultad (misma semilla -> comparación justa)
    per_diff: dict[str, dict] = {}
    acc_cheap_hits = acc_large_hits = 0
    for it in items:
        d = it["difficulty"]
        per_diff.setdefault(d, {"n": 0, "router_ok": 0, "large_ok": 0})
        per_diff[d]["n"] += 1
        per_diff[d]["router_ok"] += sum(1 for l in logs if l["request_id"] == it["id"] and l["correct"])
        large_ok = large_b.generate(it["id"], it["prompt"], it["difficulty"]).correct
        cheap_ok = cheap_b.generate(it["id"], it["prompt"], it["difficulty"]).correct
        acc_large_hits += large_ok
        acc_cheap_hits += cheap_ok
        per_diff[d]["large_ok"] += large_ok
    acc_cheap = acc_cheap_hits / len(items)
    acc_large = acc_large_hits / len(items)
    for d, v in per_diff.items():
        v["router_acc"] = round(v["router_ok"] / v["n"], 3)
        v["large_acc"] = round(v["large_ok"] / v["n"], 3)
    cost_router = sum(l["cost_usd"] for l in logs)
    cost_large = _large_baseline_cost(cfg, items)
    cost_cheap = sum(cost_usd(cfg.cheap, estimate_tokens(it["prompt"]),
                              int(cfg.cheap.avg_output_tokens.get(it["difficulty"], 300))) for it in items)

    saved_pct = 100 * (cost_large - cost_router) / cost_large
    quality_delta_pp = 100 * (acc_large - acc_router)  # puntos porcentuales perdidos vs todo-large

    summary = {
        "n": len(items),
        "cost_router_usd": round(cost_router, 4),
        "cost_all_large_usd": round(cost_large, 4),
        "cost_all_cheap_usd": round(cost_cheap, 4),
        "ahorro_vs_all_large_pct": round(saved_pct, 1),
        "ahorro_usd": round(cost_large - cost_router, 4),
        "acc_router": round(acc_router, 4),
        "acc_all_large": round(acc_large, 4),
        "acc_all_cheap": round(acc_cheap, 4),
        "perdida_calidad_pp_vs_large": round(quality_delta_pp, 1),
        "n_escalated": sum(1 for l in logs if l["escalated"]),
        "accuracy_por_dificultad": per_diff,
        "reparto_final": {
            "cheap": sum(1 for l in logs if l["final_model"] == "cheap"),
            "large": sum(1 for l in logs if l["final_model"] == "large"),
        },
    }
    if write_dashboard:
        render_dashboard(logs, cfg.cheap.id, cfg.large.id, cost_large,
                         cfg.root / cfg.logging.get("dashboard_path", "artifacts/dashboard.html"))
        (cfg.root / "artifacts" / "eval_summary.json").write_text(
            json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return summary


if __name__ == "__main__":
    import sys
    print(json.dumps(run_eval(sys.argv[1] if len(sys.argv) > 1 else "config.yaml"),
                     indent=2, ensure_ascii=False))
