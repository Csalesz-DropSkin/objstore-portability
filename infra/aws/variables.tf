variable "project" {
  type    = string
  default = "objstore-portability"
}

variable "region" {
  type    = string
  default = "eu-central-1"
}

variable "bucket_prefix" {
  type    = string
  default = "szakdolgozat-objstore-aws"
}

variable "enable_cluster" {
  type    = bool
  default = false
}

variable "cluster_version" {
  type    = string
  default = "1.35"
}

variable "node_instance_type" {
  type    = string
  default = "m7i-flex.large"
}

variable "node_count" {
  type    = number
  default = 1
}
