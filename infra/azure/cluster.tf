resource "azurerm_kubernetes_cluster" "this" {
  count               = var.enable_cluster ? 1 : 0
  name                = "${var.project}-aks"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  dns_prefix          = var.project
  sku_tier            = "Free"

  default_node_pool {
    name       = "default"
    node_count = var.node_count
    vm_size    = var.node_vm_size
  }

  identity {
    type = "SystemAssigned"
  }

  tags = {
    project = var.project
  }
}
