locals {
  cluster_name = "${var.project}-cce"
  tag_summary  = join(", ", [for k in ["Owner", "Purpose", "System", "ExpireDate"] : "${k}: ${var.tags[k]}"])
}

resource "opentelekomcloud_vpc_v1" "this" {
  count = var.enable_cluster ? 1 : 0

  name = "${var.project}-vpc"
  cidr = var.vpc_cidr
  tags = var.tags
}

resource "opentelekomcloud_vpc_subnet_v1" "this" {
  count = var.enable_cluster ? 1 : 0

  name       = "${var.project}-subnet"
  vpc_id     = opentelekomcloud_vpc_v1.this[0].id
  cidr       = cidrsubnet(var.vpc_cidr, 8, 0)
  gateway_ip = cidrhost(cidrsubnet(var.vpc_cidr, 8, 0), 1)
  tags       = var.tags
}

resource "opentelekomcloud_vpc_eip_v1" "api" {
  count = var.enable_cluster ? 1 : 0

  publicip {
    type = "5_bgp"
    name = "${var.project}-api-eip"
  }

  bandwidth {
    name        = "${var.project}-api-bw"
    size        = var.eip_bandwidth_mbit
    share_type  = "PER"
    charge_mode = "traffic"
  }

  tags = var.tags
}

resource "opentelekomcloud_cce_cluster_v3" "this" {
  count = var.enable_cluster ? 1 : 0

  name                   = local.cluster_name
  description            = substr(local.tag_summary, 0, 200)
  cluster_type           = "VirtualMachine"
  flavor_id              = var.cluster_flavor
  cluster_version        = var.cluster_version
  vpc_id                 = opentelekomcloud_vpc_v1.this[0].id
  subnet_id              = opentelekomcloud_vpc_subnet_v1.this[0].id
  container_network_type = "overlay_l2"
  authentication_mode    = "rbac"
  eip                    = opentelekomcloud_vpc_eip_v1.api[0].publicip[0].ip_address
  container_network_cidr = var.container_cidr
  api_access_trustlist   = [var.admin_cidr, var.vpc_cidr, var.container_cidr]
  delete_evs             = "true"
  delete_net             = "true"

  timeouts {
    create = "40m"
    delete = "30m"
  }

  lifecycle {
    precondition {
      condition     = var.admin_cidr != ""
      error_message = "Set admin_cidr to your own public IP (for example 203.0.113.10/32) when enable_cluster is true."
    }
  }
}

resource "opentelekomcloud_compute_keypair_v2" "node" {
  count = var.enable_cluster ? 1 : 0

  name = "${var.project}-node-key"
}

resource "opentelekomcloud_vpc_eip_v1" "node" {
  count = var.enable_cluster ? 1 : 0

  publicip {
    type = "5_bgp"
    name = "${var.project}-node-eip"
  }

  bandwidth {
    name        = "${var.project}-node-bw"
    size        = var.eip_bandwidth_mbit
    share_type  = "PER"
    charge_mode = "traffic"
  }

  tags = var.tags
}

resource "opentelekomcloud_cce_node_v3" "this" {
  count = var.enable_cluster ? 1 : 0

  name              = "${var.project}-node"
  cluster_id        = opentelekomcloud_cce_cluster_v3.this[0].id
  availability_zone = var.availability_zone
  os                = var.node_os
  flavor_id         = var.node_flavor
  key_pair          = opentelekomcloud_compute_keypair_v2.node[0].name
  runtime           = "containerd"
  eip_ids           = [opentelekomcloud_vpc_eip_v1.node[0].id]
  tags              = var.tags

  root_volume {
    size       = 40
    volumetype = "SAS"
  }

  data_volumes {
    size       = 100
    volumetype = "SAS"
  }

  timeouts {
    create = "30m"
    delete = "30m"
  }
}

data "opentelekomcloud_cce_cluster_kubeconfig_v3" "this" {
  count = var.enable_cluster ? 1 : 0

  cluster_id = opentelekomcloud_cce_cluster_v3.this[0].id
  duration   = 7
}
