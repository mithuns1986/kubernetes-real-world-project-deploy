# OrderFlow service-level indicators and objectives

These are initial engineering targets for the learning environment. They are proposed objectives, not measured production performance or contractual SLAs. Validate them with load tests and an agreed measurement window before treating them as commitments.

## Service boundary
The primary user-facing service is the OrderFlow API. Measure business endpoints only (`/api/orders`); exclude health checks, metrics, docs and synthetic probes from request-based SLI denominators unless explicitly reporting synthetic availability separately.

## SLIs and initial SLOs

| SLI | Definition | Initial objective | Window |
|---|---|---:|---|
| Availability | Successful eligible API requests (non-5xx) / eligible API requests | 99.9% | Rolling 30 days |
| Latency | Eligible API requests completed in <= 300 ms / eligible API requests | 95% | Rolling 30 days |
| Order write success | Successful order-create responses / valid order-create attempts | 99.5% | Rolling 30 days |
| Data durability | Verified successful backup jobs and restore tests | 100% of scheduled checks | Monthly |

### Error budget
For a 99.9% availability SLO over a 30-day month:
- Total minutes: 43,200
- Allowed unavailability fraction: 0.1%
- Error budget: 43.2 minutes (or 0.001 × eligible request volume for request-based accounting).

Burn-rate alerting should use multi-window, multi-burn-rate policies (for example fast burn over 1h and 6h, slower burn over 6h and 24h). Tune thresholds to traffic volume and paging policy rather than alerting on a single short spike.

## Measurement rules
1. Define the request population and status-code policy explicitly.
2. Use server-side metrics and an external synthetic check to detect edge / ingress failures.
3. Avoid double-counting retries; document whether each retry is a separate user attempt.
4. Track latency using histogram buckets and calculate p95 from histogram series.
5. Publish dashboards with current SLI, SLO attainment, remaining error budget and burn rate.
6. Review objectives quarterly with product and engineering stakeholders.

## SLA distinction
An SLA is a customer-facing agreement with scope, exclusions, support response commitments and remedies. Do not publish an SLA or promise financial credits based only on these internal SLO targets.
