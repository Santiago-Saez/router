# Router por dificultad

Enruta cada petición al modelo barato o al grande según dificultad estimada,
con escalado automático si el barato no pasa el gate de calidad.

## Uso

```bash
pip install -e .
python scripts/build_dataset.py     # 200 peticiones -> data/eval_200.jsonl
python scripts/train_classifier.py  # clasificador ligero -> artifacts/clf.joblib
python -m smart_router.eval         # eval + artifacts/dashboard.html
pytest -q
```

Todo lo tunable vive en `config.yaml`: modelos, precios por 1M tokens,
umbrales de routing, pesos del clasificador y paths de artefactos.

## Cómo funciona

1. **Clasificador** (`classifier.py`): heurísticas (longitud, código, mates,
   palabras multi-paso) + TF-IDF/LogReg. Score 0..1, umbrales easy/hard.
2. **Routing** (`router.py`): `easy → cheap`, `hard → large`,
   `medium → cheap + quality gate → large si falla`.
3. **Quality gate** (`quality.py`): reglas sin LLM (vacío, refusal, falta
   código/número pedido, repetición). Barato y con señal real.
4. **Coste** (`router.py` + `dashboard.py`): cada petición se registra en
   `artifacts/requests.jsonl`; el panel muestra coste, baseline todo-large
   y ahorro acumulado.
5. **Backends** (`models.py`): `SimulatedBackend` para eval reproducible
   sin claves; `OpenAICompatBackend` para uso real con API.

## Resultados (200 peticiones, `artifacts/eval_summary.json`, seed 42 fijada en config)

| | coste | accuracy |
|---|---|---|
| Todo-large (baseline) | $1.2292 | 89.5% |
| **Router** | **$0.4306** | **74.0%** |
| Todo-cheap | $0.1094 | 52.5% |

- **Ahorro vs todo-large: 65.0% ($0.80). Reparto final: 143 cheap / 57 large (28.5% escalados).**
- **Pérdida de calidad vs todo-large: 15.5 puntos porcentuales (74.0% vs 89.5%).**
- Robustez (seeds 1, 7, 42, 123, 999): ahorro 62.8–69.1%, pérdida 7.0–16.5 pp.
- Dónde se pierde: `hard` 52.9% vs 83.8% (el clasificador solo recupera el 65% de
  los hard: el resto va al cheap y parte de sus fallos son sutiles); `easy` 100% vs 100%.

Supuestos explícitos (recalibra con tus modelos reales): tasas de acierto por
dificultad en `config.yaml`, y 40% de los fallos del cheap son sutiles
(bien formados pero incorrectos: el gate no los detecta). Sin ese supuesto el
0.0 pp sería maquillaje. Para medir con modelos de verdad, usa
`OpenAICompatBackend` (mismo `Router`, mismos umbrales) y compara contra el
log de `artifacts/requests.jsonl`.
