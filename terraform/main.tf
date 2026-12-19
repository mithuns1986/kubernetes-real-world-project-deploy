locals {
  name = "${var.project_name}-${var.environment}"
  common_tags = { Project = var.project_name, Environment = var.environment, ManagedBy = "Terraform" }
  azs = slice(data.aws_availability_zones.available.names, 0, 2)
}
module "vpc" {
  source = "terraform-aws-modules/vpc/aws"
  version = "5.21.0"
  name = local.name
  cidr = var.vpc_cidr
  azs = local.azs
  public_subnets = ["10.40.0.0/24", "10.40.1.0/24"]
  private_subnets = ["10.40.10.0/24", "10.40.11.0/24"]
  enable_nat_gateway = true
  single_nat_gateway = true
  enable_dns_hostnames = true
  enable_dns_support = true
  public_subnet_tags = { "kubernetes.io/role/elb" = "1" }
  private_subnet_tags = { "kubernetes.io/role/internal-elb" = "1", "kubernetes.io/cluster/${local.name}" = "shared" }
  tags = local.common_tags
}
module "eks" {
  source = "terraform-aws-modules/eks/aws"
  version = "20.33.1"
  cluster_name = local.name
  cluster_version = var.cluster_version
  cluster_endpoint_public_access = true
  cluster_endpoint_public_access_cidrs = var.cluster_endpoint_public_access_cidrs
  enable_irsa = true
  vpc_id = module.vpc.vpc_id
  subnet_ids = module.vpc.private_subnets
  eks_managed_node_groups = {
    default = {
      name = "${local.name}-workers"
      instance_types = var.node_instance_types
      min_size = var.node_min_size
      max_size = var.node_max_size
      desired_size = var.node_desired_size
      capacity_type = "ON_DEMAND"
      labels = { workload = "general" }
    }
  }
  tags = local.common_tags
}
resource "aws_security_group" "rds" {
  name_prefix = "${local.name}-rds-"
  description = "PostgreSQL access only from EKS cluster security group"
  vpc_id = module.vpc.vpc_id
  ingress {
    description = "PostgreSQL from EKS workloads"
    from_port = 5432
    to_port = 5432
    protocol = "tcp"
    security_groups = [module.eks.cluster_security_group_id]
  }
  egress {
    from_port = 0
    to_port = 0
    protocol = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
  tags = local.common_tags
}
resource "aws_db_subnet_group" "postgres" {
  name = "${local.name}-postgres"
  subnet_ids = module.vpc.private_subnets
  tags = local.common_tags
}
resource "aws_db_instance" "postgres" {
  identifier = "${local.name}-postgres"
  engine = "postgres"
  engine_version = "16"
  instance_class = var.db_instance_class
  allocated_storage = 20
  max_allocated_storage = 100
  storage_type = "gp3"
  storage_encrypted = true
  db_name = var.db_name
  username = var.db_username
  password = var.db_password
  db_subnet_group_name = aws_db_subnet_group.postgres.name
  vpc_security_group_ids = [aws_security_group.rds.id]
  publicly_accessible = false
  multi_az = false
  backup_retention_period = var.db_backup_retention_days
  deletion_protection = false
  skip_final_snapshot = true
  auto_minor_version_upgrade = true
  tags = local.common_tags
}
