# AI/ML for SRE — OrderFlow

This branch adds a small anomaly-scoring API using scikit-learn Isolation Forest. It is deliberately a decision-support demo, not an autonomous remediation system.

## Why this helps an SRE portfolio
- Demonstrates an end-to-end ML inference service deployed beside a cloud-native workload.
- Uses operational signals (CPU, memory, p95 latency and error rate), not an unrelated toy dataset.
- Exposes single-window and batch scoring APIs.
- Creates a foundation for evaluating precision/recall, false-positive rates, model drift and alert quality.

## Run locally
```bash
cd ai-ml
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8100
```

Score a normal-looking window:
```bash
curl -X POST http://localhost:8100/v1/anomaly-score \
  -H 'Content-Type: application/json' \
  -d '{"cpu_pct":42,"memory_pct":56,"p95_latency_ms":115,"error_rate_pct":0.3}'
```

Score a suspicious window:
```bash
curl -X POST http://localhost:8100/v1/anomaly-score \
  -H 'Content-Type: application/json' \
  -d '{"cpu_pct":99,"memory_pct":96,"p95_latency_ms":4200,"error_rate_pct":18}'
```

## Next ML engineering steps
1. Replace synthetic training data with approved, sanitized Prometheus time-series exports.
2. Split train/validation/test data by time to prevent leakage.
3. Compare Isolation Forest with robust statistical baselines and seasonal forecasting.
4. Track precision, recall, false-positive rate and detection delay; tune thresholds to the cost of missed incidents.
5. Version datasets, features and models; record training metadata and model evaluation reports.
6. Monitor drift and retrain only through a reviewed pipeline.
7. Add explainability (feature contribution / contextual baselines) and attach deploy/incident metadata.
8. Keep humans in the loop: never auto-scale, restart or roll back solely from an anomaly score.

## Important limitations
The current model is trained on deterministic synthetic data when the process starts. Its scores are illustrative and must not be used for real paging or automated production actions. The next iteration should evaluate a time-series forecasting model for capacity planning and an alert-correlation workflow using service topology and trace context.
