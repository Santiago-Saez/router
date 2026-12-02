"""Construye data/eval_200.jsonl: 200 peticiones reales y verificables.

- 40 mates estilo GSM8K (descargadas del repo openai/grade-school-math; fallback embebido).
- 30 coding estilo HumanEval (openai/human-eval; fallback embebido).
- 130 instrucciones realistas curadas (soporte, redacción, análisis, código, mates, producto).

Cada item: {id, prompt, difficulty (gold), category, source}.
Dificultad gold: easy/medium/hard según el benchmark o curaduría (no la usa el router,
solo la eval para simular la capacidad de cada modelo y medir).
"""
from __future__ import annotations
import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
DATA.mkdir(parents=True, exist_ok=True)

GSM_URL = "https://raw.githubusercontent.com/openai/grade-school-math/master/grade_school_math/data/test.jsonl"
HE_URL = "https://raw.githubusercontent.com/openai/human-eval/master/data/HumanEval.jsonl.gz"


def fetch_lines(url: str, limit: int) -> list[str]:
    with urllib.request.urlopen(url, timeout=20) as r:
        raw = r.read()
    if url.endswith(".gz"):
        import gzip
        raw = gzip.decompress(raw)
    lines = raw.decode("utf-8").splitlines()
    return [l for l in lines if l.strip()][:limit]


def gsm_items() -> list[dict]:
    out = []
    try:
        for i, line in enumerate(fetch_lines(GSM_URL, 60)):
            o = json.loads(line)
            q = o["question"].strip()
            # Dificultad gold por longitud/pasos: heurística simple y estable
            diff = "medium" if len(q) < 350 else "hard"
            out.append({"id": f"gsm8k-{i:03d}", "prompt": f"Resuelve paso a paso: {q}",
                        "difficulty": diff, "category": "math", "source": "GSM8K-test"})
            if len(out) == 40:
                break
    except Exception as e:
        print(f"GSM8K fetch falló ({e}), usando fallback embebido")
        fallback = [
            "Janet tiene 3 docenas de huevos y usa 1/3 para una torta. ¿Cuántos le quedan? Resuelve paso a paso.",
            "Un tren va a 80 km/h durante 2.5 horas. ¿Qué distancia recorre? Explica el cálculo.",
            "Si 5 máquinas hacen 5 piezas en 5 minutos, ¿cuánto tardan 100 máquinas en 100 piezas?",
            "Un rectángulo mide 12x7. Calcula área y perímetro paso a paso.",
        ]
        for i, q in enumerate((fallback * 10)[:40]):
            out.append({"id": f"gsm8k-fb-{i:03d}", "prompt": f"Resuelve paso a paso: {q}",
                        "difficulty": "medium", "category": "math", "source": "fallback"})
    return out


def humaneval_items() -> list[dict]:
    out = []
    try:
        for i, line in enumerate(fetch_lines(HE_URL, 45)):
            o = json.loads(line)
            prompt = f"Completa esta función Python (con tests en mente):\n{o['prompt'].strip()}"
            out.append({"id": f"humaneval-{i:03d}", "prompt": prompt,
                        "difficulty": "hard", "category": "code", "source": "HumanEval"})
            if len(out) == 30:
                break
    except Exception as e:
        print(f"HumanEval fetch falló ({e}), usando fallback embebido")
        for i in range(30):
            out.append({"id": f"humaneval-fb-{i:03d}",
                        "prompt": ("Escribe en Python una función que elimine duplicados de una lista "
                                   "manteniendo el orden, con tests y complejidad temporal. Explica el enfoque."),
                        "difficulty": "hard", "category": "code", "source": "fallback"})
    return out


# 130 instrucciones curadas (reales en el sentido de peticiones típicas de usuarios).
CURATED: list[tuple[str, str, str]] = [
    # easy (45)
    ("Resume este párrafo en una frase: La fotosíntesis convierte luz en energía química en las plantas.", "easy", "writing"),
    ("Traduce al inglés: '¿A qué hora cierra la farmacia más cercana?'", "easy", "writing"),
    ("Define 'inflación' en dos líneas para un niño de 10 años.", "easy", "knowledge"),
    ("Dame 5 ideas de asunto para un email de seguimiento comercial.", "easy", "writing"),
    ("¿Cuál es la capital de Portugal?", "easy", "knowledge"),
    ("Convierte 2.5 kg a gramos.", "easy", "math"),
    ("Escribe un mensaje corto para felicitar a un compañero por su ascenso.", "easy", "writing"),
    ("Lista 6 frutas ricas en vitamina C.", "easy", "knowledge"),
    ("Corrige la ortografía: 'hojala ubiera benido ayer'.", "easy", "writing"),
    ("¿Qué día de la semana fue ayer si hoy es miércoles? Explica.", "easy", "reasoning"),
    ("Resume en 3 bullets los beneficios de caminar 30 minutos al día.", "easy", "writing"),
    ("Traduce al español: 'The meeting has been moved to Thursday.'", "easy", "writing"),
    ("Explica qué es un HDD vs SSD en una frase cada uno.", "easy", "knowledge"),
    ("Dame una receta simple de tortilla de patatas para 2 personas.", "easy", "knowledge"),
    ("¿Cuánto es 15% de 240?", "easy", "math"),
    ("Escribe una disculpa breve por llegar tarde a una reunión.", "easy", "writing"),
    ("Nombra 4 ríos de España.", "easy", "knowledge"),
    ("Reescribe esto en tono formal: 'oye, pásame el informe cuando puedas'.", "easy", "writing"),
    ("¿Qué significa 'break-even' en negocios?", "easy", "knowledge"),
    ("Dame 3 consejos para dormir mejor.", "easy", "knowledge"),
    ("Ordena alfabéticamente: manzana, pera, uva, kiwi, mango.", "easy", "reasoning"),
    ("Explica la diferencia entre 'porque', 'porqué' y 'por qué' con un ejemplo cada uno.", "easy", "writing"),
    ("Calcula cuántos minutos hay en 3 días.", "easy", "math"),
    ("Escribe un pie de foto para Instagram de un atardecer en la playa.", "easy", "writing"),
    ("¿Qué es el IVA?", "easy", "knowledge"),
    ("Dame sinónimos de 'rápido'.", "easy", "writing"),
    ("Resume qué es Git en 2 frases.", "easy", "knowledge"),
    ("¿Cuántos lados tiene un hexágono?", "easy", "math"),
    ("Escribe un recordatorio amable de pago de factura.", "easy", "writing"),
    ("Explica qué hace la tecla Ctrl+Z.", "easy", "knowledge"),
    ("Convierte 100 USD a EUR asumiendo 1 USD = 0.92 EUR.", "easy", "math"),
    ("Lista lo esencial para una maleta de fin de semana.", "easy", "knowledge"),
    ("¿Qué significa 'open source'?", "easy", "knowledge"),
    ("Reescribe en 20 palabras: 'El proyecto va bien y esperamos entregar a tiempo'.", "easy", "writing"),
    ("¿Cuál es el antónimo de 'escaso'?", "easy", "writing"),
    ("Explica qué es una contraseña segura con 3 reglas.", "easy", "knowledge"),
    ("Dame 3 desayunos saludables y rápidos.", "easy", "knowledge"),
    ("¿Cuánto es 7x8?", "easy", "math"),
    ("Escribe un titular para una noticia sobre un parque nuevo en la ciudad.", "easy", "writing"),
    ("¿Qué es un PDF?", "easy", "knowledge"),
    ("Traduce 'perro' y 'gato' al francés.", "easy", "writing"),
    ("Explica en una frase qué es la gravedad.", "easy", "knowledge"),
    ("Dame 5 nombres para una cafetería.", "easy", "writing"),
    ("¿Cuántos segundos hay en una hora?", "easy", "math"),
    ("Resume: qué es una API en 3 líneas para un no técnico.", "easy", "knowledge"),
    # medium (50)
    ("Compara Postgres vs MongoDB para una app de analítica con 10M de eventos/día y justifica tu elección.", "medium", "tech"),
    ("Explica el teorema de Bayes con un ejemplo médico paso a paso.", "medium", "math"),
    ("Escribe un script Python que lea un CSV de ventas y calcule el top-5 por región con pandas.", "medium", "code"),
    ("Analiza pros y contras de trabajar 4 días a la semana para una pyme de 20 personas.", "medium", "business"),
    ("Redacta un email difícil: decir no a un cliente que pide un descuento del 40% sin perderlo.", "medium", "writing"),
    ("Explica cómo funciona un índice B-tree en bases de datos y cuándo ayuda.", "medium", "tech"),
    ("Resuelve: un préstamo de 10.000€ al 6% anual a 3 años. Calcula cuota mensual y total pagado.", "medium", "math"),
    ("Diseña el esquema SQL para un sistema de reservas de restaurantes con no-shows.", "medium", "code"),
    ("Mi app Flask devuelve 500 solo en producción. Dame un plan de debugging paso a paso.", "medium", "code"),
    ("Explica la diferencia entre correlación y causalidad con dos ejemplos reales.", "medium", "reasoning"),
    ("Escribe una regex que valide emails y explica cada parte.", "medium", "code"),
    ("Compara CAPM vs DCF para valorar una empresa pequeña. ¿Cuándo usar cada uno?", "medium", "business"),
    ("Explica qué es el overfitting y 3 formas de mitigarlo con ejemplos.", "medium", "tech"),
    ("Planifica una migración de monolito a microservicios en 4 fases con riesgos.", "medium", "tech"),
    ("Calcula el punto de equilibrio de un SaaS: costes fijos 8.000€/mes, precio 25€, coste variable 5€.", "medium", "math"),
    ("Reescribe este contrato en lenguaje claro manteniendo el sentido legal: [cláusula de 200 palabras sobre penalizaciones].", "medium", "writing"),
    ("Explica cómo funciona HTTPS con certificados, paso a paso.", "medium", "tech"),
    ("Analiza esta oferta de trabajo y dime 5 preguntas para la entrevista técnica.", "medium", "business"),
    ("Escribe tests pytest para una función que calcula descuentos con 4 reglas de negocio.", "medium", "code"),
    ("Explica el dilema del prisionero y su relación con precios entre competidores.", "medium", "reasoning"),
    ("Diseña una encuesta de satisfacción de 8 preguntas que evite sesgos.", "medium", "business"),
    ("Optimiza esta query SQL lenta: SELECT * FROM orders WHERE YEAR(created_at)=2024. Explica el plan.", "medium", "code"),
    ("Explica qué es un ETF vs fondo indexado para un inversor novel con 5.000€.", "medium", "business"),
    ("Resume un paper de 10 páginas sobre atención en transformers en 10 bullets fieles.", "medium", "tech"),
    ("Calcula la probabilidad de al menos un 6 en 4 tiradas de dado, paso a paso.", "medium", "math"),
    ("Escribe un Dockerfile multi-stage para una app Node y explica cada etapa.", "medium", "code"),
    ("Compara Scrum vs Kanban para un equipo de soporte con interrupciones diarias.", "medium", "business"),
    ("Explica el sesgo de supervivencia con un ejemplo de fondos de inversión.", "medium", "reasoning"),
    ("Diseña un experimento A/B para un checkout: hipótesis, métrica, tamaño muestral.", "medium", "tech"),
    ("Traduce y adapta este email comercial al alemán formal manteniendo el tono.", "medium", "writing"),
    ("Explica cómo indexa Google una página nueva, de crawl a ranking.", "medium", "tech"),
    ("Resuelve el sistema: 2x+3y=12, x-y=1. Muestra cada paso.", "medium", "math"),
    ("Escribe un script bash que haga backup rotativo de 7 días y verifique integridad.", "medium", "code"),
    ("Analiza riesgos legales de usar imágenes generadas por IA en publicidad.", "medium", "business"),
    ("Explica normalización de bases de datos hasta 3FN con un ejemplo de tienda.", "medium", "tech"),
    ("Calcula el ROI de una campaña: gastas 5.000€, generas 40 leads, cierras 8 a 900€ cada uno.", "medium", "math"),
    ("Redacta una política de teletrabajo de una página: horarios, disponibilidad, seguridad.", "medium", "writing"),
    ("Explica qué es un JWT y sus 3 partes con un ejemplo decodificado.", "medium", "tech"),
    ("Compara energía solar vs eólica para una casa rural aislada.", "medium", "knowledge"),
    ("Escribe una función JS con debounce y explica por qué evita llamadas redundantes.", "medium", "code"),
    ("Explica la paradoja de Simpson con un ejemplo de admisiones universitarias.", "medium", "reasoning"),
    ("Diseña un pipeline ETL simple: de API REST a Postgres con validación.", "medium", "tech"),
    ("Calcula interés compuesto: 5.000€ al 4% anual durante 10 años, paso a paso.", "medium", "math"),
    ("Escribe un plan de lanzamiento de 30-60-90 días para un PM nuevo.", "medium", "business"),
    ("Explica concurrencia vs paralelismo con un ejemplo de restaurante.", "medium", "tech"),
    ("Analiza este log de error de Docker y propón 3 causas con comandos para verificar.", "medium", "code"),
    ("Compara dos hipotecas: A fija 3.2% 25 años vs B variable euribor+0.8%. ¿Qué mirarías?", "medium", "business"),
    ("Explica el p-valor sin fórmulas primero y luego con un ejemplo.", "medium", "math"),
    ("Diseña una API REST para una biblioteca: recursos, endpoints y códigos de estado.", "medium", "tech"),
    ("Escribe un informe de incidente post-mortem de una caída de 2h: formato y ejemplo.", "medium", "writing"),
    # hard (35)
    ("Demuestra por inducción que la suma de 1..n es n(n+1)/2 y luego generaliza a suma de cuadrados.", "hard", "math"),
    ("Diseña un sistema de notificaciones push para 50M de usuarios: arquitectura, colas, idempotencia y fallos.", "hard", "tech"),
    ("Depura este race condition en Go con goroutines y canales: [código de 80 líneas]. Propón fix con tests.", "hard", "code"),
    ("Resuelve: integral de x*e^x dx y luego integral definida entre 0 y 1. Muestra integración por partes.", "hard", "math"),
    ("Refactoriza este monolito Django de 200k líneas a servicios: estrategia strangler, contratos y plan de 6 meses.", "hard", "code"),
    ("Analiza la complejidad amortizada de un vector dinámico y demuestra el coste O(1) por inserción.", "hard", "tech"),
    ("Diseña un rate limiter distribuido con Redis: token bucket vs sliding window, con código y tradeoffs.", "hard", "code"),
    ("Explica y compara Paxos vs Raft para consenso, con un escenario de partición de red paso a paso.", "hard", "tech"),
    ("Optimiza un job Spark que tarda 6h: skew de datos, particionado y broadcast joins. Plan detallado.", "hard", "tech"),
    ("Demuestra que sqrt(2) es irracional y discute por qué la prueba por contradicción funciona aquí.", "hard", "math"),
    ("Implementa un parser LL(1) para expresiones aritméticas con precedencia, con código y tests.", "hard", "code"),
    ("Diseña un motor de recomendaciones en tiempo real: candidatos, ranking y evaluación offline/online.", "hard", "tech"),
    ("Resuelve esta EDO: y'' + 4y = sin(x) con condiciones iniciales y(0)=0, y'(0)=1. Paso a paso.", "hard", "math"),
    ("Haz threat modeling de una app bancaria móvil: STRIDE, top-5 amenazas y mitigaciones.", "hard", "tech"),
    ("Escribe un allocador de memoria simple en C con free list y analiza fragmentación.", "hard", "code"),
    ("Calcula el VaR al 95% de una cartera con 3 activos correlacionados usando Monte Carlo. Explica supuestos.", "hard", "math"),
    ("Diseña sharding para Postgres con 2TB: clave de shard, rebalancing y queries cross-shard.", "hard", "tech"),
    ("Implementa Raft leader election simplificado en Python con tests de partición.", "hard", "code"),
    ("Demuestra el teorema del límite central con intuición y un ejemplo simulado explicado.", "hard", "math"),
    ("Optimiza una API p99 de 2s a 200ms: profiling, cachés, N+1 queries y colas. Plan con métricas.", "hard", "tech"),
    ("Escribe un compilador mínimo de un DSL a bytecode con 3 opcodes, con tests.", "hard", "code"),
    ("Analiza este paper de RLHF y critica metodología, baselines y validez externa en 500 palabras.", "hard", "reasoning"),
    ("Resuelve un problema de programación lineal con simplex: maximiza 3x+5y sujeto a 3 restricciones.", "hard", "math"),
    ("Diseña CI/CD con despliegues canary y rollback automático para Kubernetes multi-región.", "hard", "tech"),
    ("Implementa un B-tree en disco desde cero con split de nodos y búsqueda.", "hard", "code"),
    ("Demuestra por qué quicksort es O(n log n) en promedio con análisis de recurrencia.", "hard", "math"),
    ("Diseña detección de fraude en pagos: features, imbalance 1:1000, métricas y deriva.", "hard", "tech"),
    ("Encuentra el bug de concurrencia en este Java con synchronized y propón fix con explicación JMM.", "hard", "code"),
    ("Calcula autovalores de [[4,1],[2,3]] a mano y explica su significado geométrico.", "hard", "math"),
    ("Diseña un data lakehouse con exactly-once desde Kafka a Delta Lake.", "hard", "tech"),
    ("Implementa un transformer mínimo en numpy: atención y backward pass explicados.", "hard", "code"),
    ("Analiza un dilema ético multi-actor: despliegue de IA en selección de personal con fairness constraints.", "hard", "reasoning"),
    ("Resuelve: probabilidad de ruina del jugador con p=0.48 y banca 100. Deriva la fórmula.", "hard", "math"),
    ("Diseña un scheduler distribuido tipo cron con alta disponibilidad y exactly-once.", "hard", "tech"),
    ("Migra 500 microservicios a mTLS con rotación de certs sin downtime. Plan paso a paso.", "hard", "tech"),
]


def main():
    items = []
    items += gsm_items()
    items += humaneval_items()
    for j, (prompt, diff, cat) in enumerate(CURATED):
        items.append({"id": f"cur-{j:03d}", "prompt": prompt,
                      "difficulty": diff, "category": cat, "source": "curated"})
    assert len(items) == 200, f"esperaba 200, hay {len(items)}"
    # Orden determinista mezclado (no agrupar por dificultad para simular tráfico real)
    import hashlib
    items.sort(key=lambda it: hashlib.sha256(it["id"].encode()).hexdigest())
    with open(DATA / "eval_200.jsonl", "w", encoding="utf-8") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    from collections import Counter
    print(f"OK: {len(items)} peticiones -> data/eval_200.jsonl")
    print("dificultad:", dict(Counter(i['difficulty'] for i in items)))
    print("categoría:", dict(Counter(i['category'] for i in items)))


if __name__ == "__main__":
    main()
