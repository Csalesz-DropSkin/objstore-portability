output "bucket" {
  value = opentelekomcloud_obs_bucket.this.bucket
}

output "region" {
  value = var.region
}

output "endpoint_url" {
  value = "https://obs.${var.region}.otc.t-systems.com"
}

output "cluster_name" {
  value = var.enable_cluster ? opentelekomcloud_cce_cluster_v3.this[0].name : null
}

output "api_eip" {
  value = var.enable_cluster ? opentelekomcloud_vpc_eip_v1.api[0].publicip[0].ip_address : null
}

output "kubeconfig" {
  value     = var.enable_cluster ? data.opentelekomcloud_cce_cluster_kubeconfig_v3.this[0].kubeconfig : null
  sensitive = true
}
