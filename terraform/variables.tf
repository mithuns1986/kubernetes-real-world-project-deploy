variable "aws_region" {
  description = "AWS region for the lab"
  type        = string
  default     = "ap-south-1"
}
variable "project_name" {
  type    = string
  default = "orderflow"
}
variable "environment" {
  type    = string
  default = "dev"
}
variable "vpc_cidr" {
  type    = string
  default = "10.40.0.0/16"
}
variable "cluster_version" {
  type    = string
  default = "1.36"
}
variable "cluster_endpoint_public_access_cidrs" {
  description = "Your public IP in CIDR notation, e.g. 203.0.113.10/32. Never use 0.0.0.0/0."
  type        = list(string)
}
variable "node_instance_types" {
  type    = list(string)
  default = ["t3.medium"]
}
variable "node_desired_size" {
  type    = number
  default = 2
}
variable "node_min_size" {
  type    = number
  default = 1
}
variable "node_max_size" {
  type    = number
  default = 3
}
variable "db_instance_class" {
  type    = string
  default = "db.t4g.micro"
}
variable "db_name" {
  type    = string
  default = "orderflow"
}
variable "db_username" {
  type    = string
  default = "orderflow_admin"
}
variable "db_password" {
  description = "Supply through TF_VAR_db_password or a secrets manager. Do not commit it."
  type        = string
  sensitive   = true
}
variable "db_backup_retention_days" {
  type    = number
  default = 7
}
