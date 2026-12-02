"""Panel de ahorro acumulado: genera artifacts/dashboard.html a partir del JSONL."""
from __future__ import annotations
from pathlib import Path


def render_dashboard(logs: list[dict], cheap_id: str, large_id: str,
                     baseline_all_large_usd: float, out_path: str | Path) -> dict:
    n = len(logs)
    total = sum(l["cost_usd"] for l in logs)
    n_cheap = sum(1 for l in logs if l["final_model"] == "cheap")
    n_large = sum(1 for l in logs if l["final_model"] == "large")
    n_esc = sum(1 for l in logs if l["escalated"])
    acc = sum(1 for l in logs if l["correct"]) / n if n else 0
    saved = baseline_all_large_usd - total
    pct = 100 * saved / baseline_all_large_usd if baseline_all_large_usd else 0

    rows = "\n".join(
        f"<tr><td>{l['request_id']}</td><td>{l['difficulty_label']}</td>"
        f"<td>{l['first_model']}{'→'+l['final_model'] if l['escalated'] else ''}</td>"
        f"<td>{l['quality_first']:.2f}</td><td>{l['cost_usd']:.6f}</td>"
        f"<td>{'✓' if l['correct'] else '✗'}</td></tr>"
        for l in logs[:500]
    )
    html = f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<title>Router · panel de coste</title>
<style>body{{font-family:system-ui,sans-serif;max-width:960px;margin:2rem auto;padding:0 1rem}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:1rem}}
.card{{border:1px solid #ddd;border-radius:12px;padding:1rem}}table{{width:100%;border-collapse:collapse;margin-top:1rem}}
td,th{{border-bottom:1px solid #eee;padding:.4rem;text-align:left;font-size:.85rem}}</style></head>
<body><h1>Router por dificultad · ahorro acumulado</h1>
<div class="cards">
<div class="card"><b>Coste router</b><br>${total:.4f}</div>
<div class="card"><b>Baseline todo-{large_id}</b><br>${baseline_all_large_usd:.4f}</div>
<div class="card"><b>Ahorro acumulado</b><br>${saved:.4f} ({pct:.1f}%)</div>
<div class="card"><b>Accuracy</b><br>{acc*100:.1f}% en {n} peticiones</div>
<div class="card"><b>Reparto final</b><br>cheap {n_cheap} · large {n_large} · escalados {n_esc}</div>
<div class="card"><b>Modelos</b><br>cheap={cheap_id}<br>large={large_id}</div>
</div>
<table><tr><th>req</th><th>dificultad</th><th>ruta</th><th>q1</th><th>coste $</th><th>ok</th></tr>{rows}</table>
<p style="color:#666;font-size:.8rem">Fuente: artifacts/requests.jsonl · baseline = mismas peticiones si todas fueran a {large_id}.</p>
</body></html>"""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")
    return {"n": n, "total_usd": total, "baseline_usd": baseline_all_large_usd,
            "saved_usd": saved, "saved_pct": pct, "accuracy": acc,
            "n_cheap": n_cheap, "n_large": n_large, "n_escalated": n_esc}
