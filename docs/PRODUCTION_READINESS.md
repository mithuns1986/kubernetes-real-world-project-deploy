# Production readiness checklist

## Reliability
- [ ] Agree service boundary, SLI definitions, SLO targets and paging policy.
- [ ] Configure multi-window error-budget burn alerts and service dashboards.
- [ ] Verify readiness, liveness, startup probes and graceful termination.
- [ ] Test rolling deployment, rollback and disruption budgets.
- [ ] Run load, soak and failure-injection tests; publish results.

## Security
- [ ] TLS at ALB using ACM; HTTPS redirect and modern security policy.
- [ ] Authentication, authorization, rate limiting and audit trail.
- [ ] Secrets Manager + External Secrets Operator; rotation tested.
- [ ] Image/dependency/IaC scans and signed image provenance.
- [ ] Network policies, least-privilege IAM and restricted cluster API access.

## Data and recovery
- [ ] RDS encryption, Multi-AZ for production, backup retention and deletion protection.
- [ ] Restore test completed and documented.
- [ ] Define RPO/RTO with business stakeholders.
- [ ] Test database failover and application reconnect behavior.
- [ ] Ensure migration jobs are repeatable and backward-compatible.

## Operations
- [ ] On-call ownership, escalation, incident roles and runbooks.
- [ ] Capacity requests/limits, HPA and cluster autoscaler/Karpenter tested.
- [ ] Cost budgets, tags, rightsizing and non-production shutdown schedule.
- [ ] Dependency inventory, change management and post-incident review.
- [ ] AI recommendations remain advisory until independently validated.
