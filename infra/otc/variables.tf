variable "project" {
  type    = string
  default = "objstore-portability"
}

variable "region" {
  type    = string
  default = "eu-de"
}

variable "availability_zone" {
  type    = string
  default = "eu-de-01"
}

variable "bucket_prefix" {
  type    = string
  default = "szakdolgozat-objstore-otc"
}

variable "tags" {
  type = map(string)

  validation {
    condition     = alltrue([for k in ["Owner", "Purpose", "System", "ExpireDate"] : contains(keys(var.tags), k)])
    error_message = "The tags map must contain Owner, Purpose, System and ExpireDate."
  }

  validation {
    condition     = can(regex("^\\d{4}-\\d{2}-\\d{2}$", lookup(var.tags, "ExpireDate", "")))
    error_message = "ExpireDate must use the YYYY-MM-DD format."
  }

  validation {
    condition     = alltrue([for k, val in var.tags : length(k) <= 36 && length(val) <= 43])
    error_message = "Tag keys may be at most 36 and tag values at most 43 characters long."
  }

  validation {
    condition     = alltrue([for val in values(var.tags) : can(regex("^[A-Za-z0-9_.-]+$", val))])
    error_message = "Tag values may only contain letters, digits, hyphens, underscores and periods (no spaces): OBS and CCE reject anything else."
  }
}

variable "enable_cluster" {
  type    = bool
  default = false
}

variable "admin_cidr" {
  type    = string
  default = ""

  validation {
    condition     = var.admin_cidr == "" || can(cidrhost(var.admin_cidr, 0))
    error_message = "admin_cidr must be a CIDR block, for example 203.0.113.10/32."
  }
}

variable "vpc_cidr" {
  type    = string
  default = "10.50.0.0/16"
}

variable "container_cidr" {
  type    = string
  default = "172.16.0.0/16"
}

variable "cluster_flavor" {
  type    = string
  default = "cce.s1.small"
}

variable "cluster_version" {
  type    = string
  default = null
}

variable "node_flavor" {
  type    = string
  default = "s3.large.2"
}

variable "node_os" {
  type    = string
  default = "HCE OS 2.0"
}

variable "eip_bandwidth_mbit" {
  type    = number
  default = 10
}
