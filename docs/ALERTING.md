# OrderFlow alerting lab

This lab adds Prometheus alert rules for the API database pool and customer-facing API signals. In this phase, we validate alert state in Prometheus. Notification delivery (email, Slack, or an incident-management system) is a separate Alertmanager integration and will be configured after the rules behave correctly.

## Rules included

| Alert | Condition | Hold time | Purpose |
|---|---|---:|---|
| OrderFlowDBPoolSaturation | At least 80% pool utilization and one or more waiting requests | 5s | Detect active connection-pool pressure |
| OrderFlowDBPoolAcquisitionErrors | At least one acquisition error in the preceding minute | 10s | Detect failed connection borrowing |
| OrderFlowAPIHigh5xxRate | More than 2% 5xx responses on API routes over 5 minutes | 5m | Detect sustained server-side failures |
| OrderFlowAPIP95LatencyHigh | API P95 above 300ms over 5 minutes | 5m | Detect sustained latency regression |

The 300ms latency and 2% error-rate thresholds are learning thresholds, not approved production SLOs. Validate them against representative load, customer journeys, historical performance and business impact before production use.

## Pull and apply the configuration

From the repository root in PowerShell:

~~~powershell
git pull --ff-only origin main
docker compose config -q
docker compose up -d --force-recreate prometheus
docker compose exec prometheus promtool check config /etc/prometheus/prometheus.yml
docker compose exec prometheus promtool check rules /etc/prometheus/alert-rules.yml
~~~

Expected validation: Prometheus reports the configuration and rule file are valid.

Open:
- Prometheus alerts: http://localhost:9091/alerts
- Prometheus rules: http://localhost:9091/rules
- Grafana: http://localhost:3001

An alert normally moves through inactive, pending and firing. The `for` duration prevents a short-lived signal from immediately becoming an alert.

## Trigger the database-pool alerts

This is a local-only fault-injection exercise. Never enable the lab endpoint in a shared, staging or production environment.

1. In the repository root `.env`, set:

~~~dotenv
ENABLE_LAB_ENDPOINTS=true
~~~

2. Recreate only the API container:

~~~powershell
docker compose up -d --force-recreate api
~~~

3. From a second PowerShell terminal, run the controlled saturation test:

~~~powershell
python .\tests\load\saturate_db_pool.py --requests 15 --concurrency 15 --hold-seconds 10
~~~

The lab endpoint holds database connections temporarily. The requests that cannot acquire a connection should increment `db_pool_acquire_errors_total`. The saturation alert may show pending/firing while the pool is full and requests are waiting. The acquisition-error alert should fire after Prometheus observes the failed acquisitions and its 10-second hold time elapses.

4. Refresh http://localhost:9091/alerts. Inspect each alert's state and expression. In Grafana, correlate it with pool utilization, in-use connections, waiting requests and acquisition errors.

The test uses `/_lab/db/hold`, not `/api/orders`. Therefore, it is expected to exercise the pool alerts without necessarily triggering the customer-facing API 5xx-rate alert.

## Disable fault injection

Return the setting to false immediately after the test:

~~~dotenv
ENABLE_LAB_ENDPOINTS=false
~~~

Then recreate only the API container:

~~~powershell
docker compose up -d --force-recreate api
curl.exe -i -X POST "http://localhost:8000/_lab/db/hold?seconds=0.2"
~~~

Expected response: HTTP 404. Do not delete Compose volumes; they contain PostgreSQL, Prometheus and Grafana state.

## Troubleshooting

- If Prometheus does not start, inspect `docker compose logs prometheus` and run the two `promtool` checks again.
- If alerts remain inactive, check that the API target is UP at http://localhost:9091/targets, confirm the API exposes `db_pool_*` metrics at http://localhost:8000/metrics, and inspect the PromQL expression in the alert details.
- Pool gauges are point-in-time samples. A brief waiting-queue spike can be missed between scrapes; the acquisition-error counter provides more durable evidence.
- The acquisition-error expression uses a 1-minute range. After a test, its signal can remain present until that range rolls forward. Alert resolution is therefore not necessarily immediate.
- No external notifications are sent in this lab yet. Prometheus alert state validation comes first; Alertmanager routing and receiver secrets will be added as a separate step.

## Production note

Do not copy these short local hold durations or provisional thresholds blindly into production. Production alert design should prioritize customer-impacting symptoms, use sustained windows and multi-window burn-rate alerts for approved SLOs, include runbook links and ownership, and route pages only for actionable incidents. Pool saturation is an important diagnostic signal, but it is not automatically a customer-impacting incident.
