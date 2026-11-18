resource "random_id" "suffix" {
  byte_length = 3
}

resource "opentelekomcloud_obs_bucket" "this" {
  bucket        = "${var.bucket_prefix}-${random_id.suffix.hex}"
  acl           = "private"
  versioning    = true
  force_destroy = true
  tags          = var.tags

  lifecycle_rule {
    name    = "cleanup"
    enabled = true

    noncurrent_version_expiration {
      days = 1
    }

    abort_incomplete_multipart_upload {
      days = 1
    }
  }
}
