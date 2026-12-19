# Incident response runbook

## Severity
- SEV1: broad customer impact, sustained API outage or data integrity concern.
- SEV2: significant degradation, elevated errors or critical workflow unavailable.
- SEV3: limited impact with workaround.

## First five minutes
1. Acknowledge the alert and open an incident record.
2. Confirm customer impact using synthetic checks and the SLI dashboard.
3. Identify recent deployments, infrastructure changes and dependency health.
4. Assign incident commander, communications lead and operations lead for SEV1/SEV2.
5. Preserve evidence; avoid destructive or speculative actions.

## Triage commands
```bash
kubectl get pods,deploy,svc,ingress -n orderflow
kubectl get events -n orderflow --sort-by=.lastTimestamp
kubectl describe pod -n orderflow <pod>
kubectl logs deployment/orderflow-api -n orderflow --since=15m
kubectl rollout history deployment/orderflow-api -n orderflow
kubectl top pods -n orderflow
```

## Common failure paths
- **API 5xx:** inspect API logs, database readiness, connection saturation and recent deployment.
- **High latency:** inspect p95, CPU throttling, database query latency, connection pools and downstream dependencies.
- **Pods restarting:** inspect previous container logs, OOMKilled status, probes, limits and node pressure.
- **Ingress unavailable:** inspect ALB target health, AWS Load Balancer Controller logs, subnet tags, security groups and DNS/TLS.
- **Database unavailable:** verify RDS status, network path, security-group source, credentials rotation and connection limits.

## Recovery principles
- Roll back only when a recent change is a credible cause and rollback is safe.
- Do not delete PVCs, RDS instances, volumes or production data during triage.
- For data incidents, stop writes if necessary and follow the approved restore plan.
- Record timeline, customer impact, mitigation and follow-up owners.
- Run a blameless post-incident review with corrective actions and measurable prevention work.
