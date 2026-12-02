"""Smoke tests del router: clasificador, quality gate, escalado y costes."""
from smart_router.classifier import heuristic_score, DifficultyClassifier
from smart_router.quality import quality_score
from smart_router.config import load_config, cost_usd
from smart_router.models import SimulatedBackend


def test_heuristic_orders_difficulty():
    easy, _ = heuristic_score("¿Cuál es la capital de Portugal?")
    hard, _ = heuristic_score(
        "Demuestra por inducción que la suma de 1..n es n(n+1)/2. Diseña además "
        "un rate limiter distribuido con Redis: ```python\ndef solve(): pass\n``` "
        "y analiza tradeoffs con integrales ∫ y matrices.")
    assert easy < hard, (easy, hard)


def test_quality_rejects_empty_and_refusal():
    s1, _ = quality_score("", "hola")
    s2, _ = quality_score("Lo siento, no puedo ayudarte con eso", "hola")
    s3, _ = quality_score("Aquí va una explicación general sin código concreto. " * 6,
                          "Escribe código python con una función def solve()")
    ok, _ = quality_score(
        "Primero identifico los datos clave. Después aplico el procedimiento adecuado. "
        "Verifico el resultado intermedio 42 antes de continuar con la justificación final.",
        "cuánto es 2+2, calcula")
    assert s1 < 0.3 and s2 < 0.3 and s3 < 0.5 and ok > 0.5


def test_router_escalates_and_logs(tmp_path, monkeypatch):
    cfg = load_config("config.yaml")
    from smart_router.router import Router
    cheap, large = SimulatedBackend(cfg.cheap, 0), SimulatedBackend(cfg.large, 0)
    r = Router(cfg, cheap, large)
    monkeypatch.setattr(r.logger, "path", tmp_path / "req.jsonl")
    text, log = r.handle("t1", "¿Cuál es la capital de Portugal?", "easy")
    assert log.final_model in ("cheap", "large") and log.cost_usd > 0
    # Un fallo simulado del cheap con prompt de código debe poder escalar
    n_esc = 0
    for i in range(30):
        _, lg = r.handle(f"hard-{i}", "Depura este race condition en Go con goroutines: ```go\ncode\n```",
                         "hard")
        n_esc += lg.escalated or (lg.final_model == "large")
    assert n_esc > 0


def test_cost_math():
    cfg = load_config("config.yaml")
    c = cost_usd(cfg.large, 1_000_000, 0)
    assert abs(c - 5.0) < 1e-9
