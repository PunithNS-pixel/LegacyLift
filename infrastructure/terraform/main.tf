terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = {
      source = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
variable "region" { default = "ap-south-1" }
variable "bucket_name" { type = string }
provider "aws" { region = var.region }
resource "aws_s3_bucket" "evidence" {
  bucket = var.bucket_name
}
resource "aws_s3_bucket_public_access_block" "evidence" {
  bucket = aws_s3_bucket.evidence.id
  block_public_acls = true
  block_public_policy = true
  ignore_public_acls = true
  restrict_public_buckets = true
}
resource "aws_s3_bucket_versioning" "evidence" {
  bucket = aws_s3_bucket.evidence.id
  versioning_configuration { status = "Enabled" }
}
resource "aws_s3_bucket_server_side_encryption_configuration" "evidence" {
  bucket = aws_s3_bucket.evidence.id
  rule {
    apply_server_side_encryption_by_default { sse_algorithm = "AES256" }
  }
}
resource "aws_ecr_repository" "app" {
  name = "legacylift"
  image_tag_mutability = "IMMUTABLE"
  image_scanning_configuration { scan_on_push = true }
}
resource "aws_cloudwatch_log_group" "app" {
  name = "/legacylift/app"
  retention_in_days = 14
}
output "bucket" { value = aws_s3_bucket.evidence.id }
output "repository" { value = aws_ecr_repository.app.repository_url }
