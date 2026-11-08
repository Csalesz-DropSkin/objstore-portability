output "resource_group" {
  value = azurerm_resource_group.this.name
}

output "storage_account" {
  value = azurerm_storage_account.this.name
}

output "container" {
  value = azurerm_storage_container.this.name
}

output "connection_string" {
  value     = azurerm_storage_account.this.primary_connection_string
  sensitive = true
}

output "cluster_name" {
  value = var.enable_cluster ? azurerm_kubernetes_cluster.this[0].name : null
}

output "kubeconfig_command" {
  value = var.enable_cluster ? "az aks get-credentials --resource-group ${azurerm_resource_group.this.name} --name ${azurerm_kubernetes_cluster.this[0].name}" : null
}
