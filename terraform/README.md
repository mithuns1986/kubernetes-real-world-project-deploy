# Terraform infrastructure

This branch adds a repeatable AWS foundation: VPC, public/private subnets, one NAT gateway for the lab, EKS managed node group and private PostgreSQL RDS.

## Prerequisites
- Terraform >= 1.7
- AWS CLI authenticated to a dedicated sandbox account
- AWS budget alert configured
- Your public egress IP in CIDR notation

## Configure
```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars
# Edit cluster_endpoint_public_access_cidrs to YOUR_PUBLIC_IP/32
export TF_VAR_db_password='use-a-strong-unique-lab-password'
terraform init
terraform fmt -recursive
terraform validate
terraform plan
terraform apply
```

Do not commit terraform.tfvars, credentials, or state. Configure a remote encrypted S3 backend with DynamoDB locking (or S3 native lockfile support for your Terraform version) before team use.

## Connect
```bash
aws eks update-kubeconfig --region ap-south-1 --name orderflow-dev
kubectl get nodes
```

## Follow-up configuration
- Install AWS Load Balancer Controller with IRSA using the official IAM policy.
- Install External Secrets Operator and configure Secrets Manager access.
- Create the database secret in Secrets Manager and sync it into namespace `orderflow`.
- Update ECR image references in `k8s/base/api.yaml` and `web.yaml`.
- Apply `kubectl apply -k ../k8s/base`.

## Cost and cleanup
This lab creates chargeable EKS, EC2, NAT gateway, RDS and later ALB resources. The single NAT gateway is a cost-saving lab trade-off, not a multi-AZ production design. Destroy after use:
```bash
terraform destroy
```
Back up anything you need first. The RDS resource is configured for lab cleanup (no final snapshot); change that for environments containing important data.
