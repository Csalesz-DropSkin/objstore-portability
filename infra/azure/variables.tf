variable "subscription_id" {
  type = string
}

variable "project" {
  type    = string
  default = "objstore-portability"
}

variable "location" {
  type    = string
  default = "swedencentral"
}

variable "account_prefix" {
  type    = string
  default = "szdobjstore"
}

variable "container_name" {
  type    = string
  default = "objstore"
}

variable "enable_cluster" {
  type    = bool
  default = false
}

variable "node_vm_size" {
  type    = string
  default = "Standard_B2s_v2"
}

variable "node_count" {
  type    = number
  default = 1
}
