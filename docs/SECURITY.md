# Security notes

- Never commit credentials, API tokens, kubeconfigs, private keys, real customer data, database dumps or Terraform state.
- Use AWS IAM roles and short-lived credentials; avoid long-lived access keys.
- Keep RDS private and allow inbound PostgreSQL only from the application security group.
- Store secrets in AWS Secrets Manager and sync only required keys into Kubernetes.
- Use image scanning, dependency scanning, non-root containers, read-only root filesystems and dropped Linux capabilities.
- Add TLS, authentication, authorization, rate limiting, audit logging and WAF controls before exposing a real workload.
- Rotate all demo credentials before reuse. Compose defaults are for local learning only.
