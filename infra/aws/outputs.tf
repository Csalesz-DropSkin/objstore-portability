output "bucket" {
  value = aws_s3_bucket.this.bucket
}

output "region" {
  value = var.region
}

output "access_key_id" {
  value = aws_iam_access_key.app.id
}

output "secret_access_key" {
  value     = aws_iam_access_key.app.secret
  sensitive = true
}

output "cluster_name" {
  value = var.enable_cluster ? aws_eks_cluster.this[0].name : null
}

output "kubeconfig_command" {
  value = var.enable_cluster ? "aws eks update-kubeconfig --region ${var.region} --name ${aws_eks_cluster.this[0].name}" : null
}
