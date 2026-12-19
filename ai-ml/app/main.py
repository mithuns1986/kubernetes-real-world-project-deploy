"""Demonstration anomaly scoring service. Train only on representative, approved telemetry."""
from typing import List
import numpy as np
from fastapi import FastAPI
from pydantic import BaseModel, Field
from sklearn.ensemble import IsolationForest

app = FastAPI(title="OrderFlow ML Operations API", version="0.1.0")
FEATURES = ["cpu_pct", "memory_pct", "p95_latency_ms", "error_rate_pct"]
# Synthetic baseline keeps the demo self-contained. Replace with sanitized historical telemetry.
rng = np.random.default_rng(42)
baseline = np.column_stack([
    rng.normal(45, 8, 800), rng.normal(55, 7, 800),
    rng.normal(120, 25, 800), rng.normal(0.4, 0.15, 800)
])
baseline = np.clip(baseline, [0, 0, 1, 0], [100, 100, 5000, 100])
model = IsolationForest(n_estimators=200, contamination=0.03, random_state=42)
model.fit(baseline)

class MetricWindow(BaseModel):
    cpu_pct: float = Field(ge=0, le=100)
    memory_pct: float = Field(ge=0, le=100)
    p95_latency_ms: float = Field(ge=0)
    error_rate_pct: float = Field(ge=0, le=100)

class Batch(BaseModel):
    windows: List[MetricWindow] = Field(min_length=1, max_length=500)

@app.get("/health/live")
def live():
    return {"status": "alive"}

@app.post("/v1/anomaly-score")
def score(window: MetricWindow):
    vector = np.array([[getattr(window, name) for name in FEATURES]])
    prediction = int(model.predict(vector)[0])
    raw_score = float(model.decision_function(vector)[0])
    return {
        "anomaly": prediction == -1,
        "score": round(raw_score, 5),
        "classification": "investigate" if prediction == -1 else "normal",
        "features": window.model_dump(),
        "model": "isolation-forest-demo-v1",
        "disclaimer": "Decision support only; correlate with traces, logs and deploy events before paging."
    }

@app.post("/v1/anomaly-score/batch")
def score_batch(batch: Batch):
    matrix = np.array([[getattr(w, name) for name in FEATURES] for w in batch.windows])
    predictions = model.predict(matrix)
    scores = model.decision_function(matrix)
    return {"model": "isolation-forest-demo-v1", "results": [
        {"index": i, "anomaly": int(predictions[i]) == -1, "score": round(float(scores[i]), 5)}
        for i in range(len(batch.windows))
    ]}
