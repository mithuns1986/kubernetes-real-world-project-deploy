# OrderFlow — Kubernetes Real-World Project

A hands-on, production-minded cloud-native order management platform built progressively across four branches. The project demonstrates application engineering, Kubernetes operations, AWS infrastructure, applied ML, and Site Reliability Engineering.

> Learning project inspired by real-world three-tier EKS deployment patterns. This repository is an original implementation; it does not copy another author's source code.

## Project roadmap

| Branch | Scope |
|---|---|
| `main` | React + FastAPI + PostgreSQL, Docker, Kubernetes manifests, local Prometheus instrumentation |
| `terraform-infra` | Reusable Terraform for networking, EKS, RDS, IAM and supporting infrastructure |
| `ai-ml-platform` | Metrics anomaly detection, capacity forecasting, alert enrichment and incident summaries |
| `production-sre` | Prometheus, Grafana, OpenTelemetry, SLI/SLO/error budgets, load and chaos testing, backup/DR |

## Architecture

```text
Browser
  |
AWS Application Load Balancer (EKS ingress)
  |
React web frontend ---- FastAPI REST API
                            |
                         PostgreSQL
                       (AWS RDS in the
                        private subnets)
```

For local development, Docker Compose runs the frontend, API and PostgreSQL. On AWS, the frontend and API run on EKS; PostgreSQL is an independently managed RDS service and is never exposed publicly.

## Local observability

The local Compose stack includes dedicated Prometheus and Grafana services. API metrics are exposed at `http://localhost:8000/metrics`, Prometheus is available at `http://localhost:9091`, and the pre-provisioned Grafana dashboard is available at `http://localhost:3001`. See [docs/OBSERVABILITY.md](docs/OBSERVABILITY.md) for the dashboard, [docs/DB_CONNECTION_POOL.md](docs/DB_CONNECTION_POOL.md) for pool configuration, capacity planning and the controlled saturation lab, and [docs/ALERTING.md](docs/ALERTING.md) for Prometheus alert rules and validation.

## Repository status

The default branch contains the application and Kubernetes deployment baseline. Follow-on branches add infrastructure as code, AI/ML capabilities and production SRE controls.

## Safety and cost

This project can create billable AWS resources (EKS control plane, EC2 nodes, NAT gateways, ALB and RDS). Use a dedicated sandbox account, set a budget alert first, and destroy resources after testing. Never commit AWS credentials, kubeconfigs, database passwords, Terraform state, or real customer data.

## Quick start

See [docs/LOCAL_DEVELOPMENT.md](docs/LOCAL_DEVELOPMENT.md) and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## License

MIT — see [LICENSE](LICENSE).
