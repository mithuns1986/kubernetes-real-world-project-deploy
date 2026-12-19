# Architecture

## Components
- **Web:** React + Vite static frontend served by NGINX.
- **API:** Python FastAPI service exposing order and health endpoints.
- **Database:** PostgreSQL. Local Compose uses a container; AWS deployment uses private Amazon RDS.
- **Runtime:** Kubernetes Deployments and ClusterIP Services on Amazon EKS.
- **Edge:** AWS Load Balancer Controller provisions an ALB from the Kubernetes Ingress.

## Request flow
1. A browser requests the web application through the ALB.
2. The frontend calls the API under `/api`.
3. FastAPI validates requests and uses parameterized SQL statements.
4. PostgreSQL persists order records.
5. Kubernetes readiness and liveness probes distinguish dependency readiness from process liveness.

## AWS network design
Use public subnets only for the internet-facing ALB and private subnets for EKS worker nodes and RDS. Permit database ingress only from the workload security group on TCP/5432. Do not assign a public IP to RDS. Use IAM roles for service accounts (IRSA) or EKS Pod Identity for AWS API access.

## Production evolution
The `terraform-infra`, `ai-ml-platform` and `production-sre` branches extend this baseline with repeatable infrastructure, model-assisted operations and measurable reliability objectives.
