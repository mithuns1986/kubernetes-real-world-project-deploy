# EKS deployment (manual baseline)

This guide assumes an AWS sandbox account, AWS CLI, kubectl, eksctl, Helm and Docker. Set a budget alert before provisioning. EKS, EC2, NAT gateways, ALB and RDS incur charges.

## 1. Build and push images
Create two ECR repositories named `orderflow-api` and `orderflow-web`. Authenticate Docker to ECR, then build and push both images. Replace account, region and image tags in the Kubernetes manifests.

## 2. Create EKS
Use eksctl to create a supported EKS cluster with a managed node group across multiple Availability Zones. For repeatability and least privilege, the Terraform branch will codify this infrastructure.

## 3. Database
Create an RDS PostgreSQL instance in private subnets. Set deletion protection for any environment containing data, enable encryption and automated backups, and restrict TCP/5432 ingress to the application workload security group. Store the connection string in AWS Secrets Manager.

## 4. AWS Load Balancer Controller
Associate the cluster OIDC provider, create the controller IAM policy and service account, then install the AWS Load Balancer Controller using its official Helm chart. Ensure public subnets carry the required ELB role tags.

## 5. Create Kubernetes secret and deploy
Create the namespace-scoped `orderflow-db` secret from AWS Secrets Manager via External Secrets Operator (recommended), or create it manually only for a disposable lab. Do not commit secret YAML.
```bash
kubectl apply -k k8s/base
kubectl get pods,svc,ingress -n orderflow
kubectl describe ingress orderflow -n orderflow
```

## 6. Verify and troubleshoot
```bash
kubectl rollout status deployment/orderflow-api -n orderflow
kubectl rollout status deployment/orderflow-web -n orderflow
kubectl logs deployment/orderflow-api -n orderflow
kubectl describe pods -n orderflow
```
The ingress manifest starts with HTTP for lab validation. Before production use, configure ACM TLS termination on the ALB, HTTPS redirect, WAF if required, DNS, and restrictive security controls.
