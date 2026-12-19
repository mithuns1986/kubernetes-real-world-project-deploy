# Controlled failure testing

Run these experiments only in a disposable non-production namespace or sandbox cluster. Agree an abort condition and observe the SLI dashboard throughout.

## Experiment 1 — Pod termination
1. Record baseline availability, p95 latency and current replicas.
2. Delete one API pod: `kubectl delete pod -n orderflow -l app=orderflow-api --wait=false`.
3. Verify the Deployment recreates it and the Service continues routing.
4. Capture recovery time and any failed requests.

## Experiment 2 — Node drain
1. Confirm at least two healthy replicas and PDB status.
2. Select a non-critical worker node.
3. Cordon and drain it using a maintenance window and correct eviction settings.
4. Verify workloads reschedule and SLOs remain within target.
5. Uncordon the node after the experiment.

## Experiment 3 — Dependency failure
In a local Compose environment, stop PostgreSQL and observe readiness becoming 503 while liveness remains healthy. Restore PostgreSQL and verify recovery. Never perform destructive database actions against important data.

## Record results
For every experiment document hypothesis, blast radius, abort condition, expected behavior, actual impact, recovery time, evidence and corrective actions. Do not run uncontrolled chaos experiments against shared or production accounts.
