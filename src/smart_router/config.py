"""Configuración declarativa: modelos, precios y umbrales. Todo vive en config.yaml."""
from __future__ import annotations
import yaml
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class ModelCfg:
    key: str
    id: str
    input_price_per_1m_usd: float
    output_price_per_1m_usd: float
    p_correct: dict = field(default_factory=dict)
    avg_output_tokens: dict = field(default_factory=dict)


@dataclass
class RoutingCfg:
    easy_threshold: float = 0.35
    hard_threshold: float = 0.65
    quality_threshold: float = 0.60
    max_escalations: int = 1


@dataclass
class ClassifierCfg:
    heuristic_weight: float = 0.5
    model_weight: float = 0.5
    model_path: str = "artifacts/clf.joblib"


@dataclass
class AppConfig:
    models: dict
    routing: RoutingCfg
    classifier: ClassifierCfg
    quality: dict
    logging: dict
    eval: dict
    root: Path

    @property
    def cheap(self) -> ModelCfg:
        return self.models["cheap"]

    @property
    def large(self) -> ModelCfg:
        return self.models["large"]


def load_config(path: str | Path = "config.yaml") -> AppConfig:
    path = Path(path)
    root = path.resolve().parent
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    models = {k: ModelCfg(key=k, **v) for k, v in raw["models"].items()}
    routing = RoutingCfg(**raw.get("routing", {}))
    classifier = ClassifierCfg(**raw.get("classifier", {}))
    return AppConfig(
        models=models,
        routing=routing,
        classifier=classifier,
        quality=raw.get("quality", {}),
        logging=raw.get("logging", {}),
        eval=raw.get("eval", {}),
        root=root,
    )


def estimate_tokens(text: str) -> int:
    """Aproximación barata y estable: ~4 chars por token."""
    return max(1, int(len(text) / 4))


def cost_usd(model: ModelCfg, in_tokens: int, out_tokens: int) -> float:
    return (
        in_tokens / 1_000_000 * model.input_price_per_1m_usd
        + out_tokens / 1_000_000 * model.output_price_per_1m_usd
    )
