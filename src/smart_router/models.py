"""Backends de modelo: simulados (para eval reproducible) + OpenAI-compatible (uso real)."""
from __future__ import annotations
import hashlib
import os
import random
from dataclasses import dataclass

from .config import ModelCfg, estimate_tokens


@dataclass
class ModelOutput:
    text: str
    in_tokens: int
    out_tokens: int
    correct: bool  # solo el simulador conoce la verdad; en prod se ignora


class SimulatedBackend:
    """Simula cheap/large con tasas de acierto por dificultad (ver config.yaml).

    - correct ~ Bernoulli(p_correct[difficulty]), RNG sembrado por (seed, request_id, model).
    - Si falla: genera respuesta degradada (corta / sin codigo / con repeticion) para que
      el quality gate tenga señal real que detectar.
    - Si acierta: respuesta bien formada con longitud ~ avg_output_tokens.
    """

    def __init__(self, cfg: ModelCfg, seed: int = 42):
        self.cfg = cfg
        self.seed = seed

    def _rng(self, request_id: str) -> random.Random:
        h = hashlib.sha256(f"{self.seed}|{self.cfg.key}|{request_id}".encode()).hexdigest()
        return random.Random(int(h[:16], 16))

    def generate(self, request_id: str, prompt: str, difficulty: str) -> ModelOutput:
        rng = self._rng(request_id)
        p = float(self.cfg.p_correct.get(difficulty, 0.5))
        correct = rng.random() < p
        in_tok = estimate_tokens(prompt)
        base_out = int(self.cfg.avg_output_tokens.get(difficulty, 300))
        wants_code = any(k in prompt.lower() for k in ("código", "codigo", "python", "sql", "función", "funcion", "bug"))

        if correct:
            out_tok = max(40, int(rng.gauss(base_out, base_out * 0.15)))
            # Texto variado (sin repeticiones literales) para no trippear el gate.
            steps = [
                "Primero identifico los datos clave de la petición.",
                "Después aplico el procedimiento adecuado a este caso.",
                "Verifico el resultado intermedio antes de continuar.",
                "Formulo la respuesta final con el resultado 42 y su justificación.",
                "Añado una comprobación alternativa que confirma el valor obtenido.",
                "Cierro con las limitaciones y cuándo revisar el resultado.",
            ]
            rng.shuffle(steps)
            body = f"Respuesta ({self.cfg.id}): " + " ".join(steps)
            if wants_code:
                body += "\n```python\ndef solve(data):\n    total = sum(data)\n    return total / len(data)\n```\n"
            # Ajusta longitud aprox. al out_tok sin repetir bloques literales
            while estimate_tokens(body) < out_tok:
                body += " Nota adicional: este criterio se sostiene bajo supuestos estándar del dominio."
                break  # una sola extensión: evita repetición degenerada
        else:
            # Fallos sutiles (40%): respuesta bien formada pero incorrecta -> el gate
            # NO la detecta y el router se queda con ella. Así la pérdida de calidad
            # medida es honesta en vez de un 0.0 maquillado.
            mode = rng.choice(["short", "nocode", "repetitive", "fluent", "fluent"])
            if mode == "fluent":
                body = ("Respuesta (%s): tras analizar los datos clave, el procedimiento "
                        "indica un resultado de 37 con justificación parcial. Se verificó "
                        "el paso intermedio y se confirma la conclusión con reservas "
                        "menores sobre los supuestos del dominio." % self.cfg.id)
                if wants_code:
                    body += "\n```python\ndef solve(data):\n    return None  # pendiente\n```\n"
                out_tok = max(40, int(base_out * 0.7))
            elif mode == "short":
                body, out_tok = "No estoy seguro.", 8
            elif mode == "nocode" and wants_code:
                body = ("Esta explicación general cubre el contexto del problema "
                        "y los pasos habituales sin entrar en detalles de implementación. " * 3)
                out_tok = max(40, int(base_out * 0.5))
            else:
                body = ("Lo mismo una y otra vez. " * 40)[:2000]
                out_tok = max(40, int(base_out * 0.6))
        return ModelOutput(text=body, in_tokens=in_tok, out_tokens=out_tok, correct=correct)


class OpenAICompatBackend:
    """Backend real (OpenAI u otro endpoint compatible). Requiere `pip install -e .[openai]`."""

    def __init__(self, model_id: str, base_url: str | None = None, api_key: str | None = None):
        from openai import OpenAI  # import diferido
        self.client = OpenAI(api_key=api_key or os.environ.get("OPENAI_API_KEY"),
                             base_url=base_url or os.environ.get("OPENAI_BASE_URL"))
        self.model_id = model_id

    def generate(self, request_id: str, prompt: str, difficulty: str) -> ModelOutput:
        from .config import estimate_tokens as _et
        r = self.client.chat.completions.create(
            model=self.model_id,
            messages=[{"role": "user", "content": prompt}],
        )
        text = r.choices[0].message.content or ""
        u = r.usage
        in_tok = u.prompt_tokens if u else _et(prompt)
        out_tok = u.completion_tokens if u else _et(text)
        return ModelOutput(text=text, in_tokens=in_tok, out_tokens=out_tok, correct=True)
