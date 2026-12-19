# Grafana dashboard

Import `orderflow-dashboard.json` from Grafana's Dashboards → Import screen after Prometheus is configured as a data source.

The dashboard includes request rate, p95 latency, API 5xx ratio and pod CPU. Confirm the metric names and labels in your deployed Prometheus instance before using these panels as operational alerts.

For the Kubernetes manifests:
1. Install kube-prometheus-stack / Prometheus Operator.
2. Apply `k8s/observability/namespace.yaml`.
3. Apply `k8s/observability/servicemonitor.yaml` and `alerts.yaml`.
4. Apply `k8s/production/slo-burn-rules.yaml`.

For autoscaling, install/enable metrics-server before applying `k8s/production/hpa-pdb.yaml`.
