# Synthetic fixture for tests/test_gcp_slo_infra.py: one project with a Cloud Run service (api), a Cloud Run job
# (nightly) fed by a Pub/Sub subscription, and a Cloud SQL instance. No real project, account or address.
provider "google" {
  project = "example-project"
  region  = "us-east5"
  default_labels = {
    env           = "prod"
    namespace     = "example"
    owner         = "platform-team"
    "managed-by"  = "terraform"
    tenant        = "shared"
    "cost-center" = "platform"
  }
}

locals {
  sql_labels = {
    service       = "api"
    env           = "prod"
    namespace     = "example"
    owner         = "platform-team"
    "managed-by"  = "terraform"
    tenant        = "shared"
    "cost-center" = "platform"
  }
}

resource "google_cloud_run_v2_service" "api" {
  name     = "api"
  location = "us-east5"
  labels = {
    service = "api"
  }
  template {
    containers {
      image = "us-docker.pkg.dev/example-project/apps/api:1"
    }
  }
}

resource "google_cloud_run_v2_job" "nightly" {
  name     = "nightly"
  location = "us-east5"
  labels = {
    service = "nightly"
  }
  template {
    template {
      containers {
        image = "us-docker.pkg.dev/example-project/apps/nightly:1"
      }
    }
  }
}

resource "google_pubsub_subscription" "nightly_work" {
  name  = "nightly-work"
  topic = "projects/example-project/topics/nightly-work"
  labels = {
    service = "nightly"
  }
}

resource "google_sql_database_instance" "db" {
  name             = "example-pg"
  database_version = "POSTGRES_17"
  region           = "us-east5"
  settings {
    tier        = "db-custom-2-8192"
    user_labels = local.sql_labels
  }
}

resource "google_monitoring_notification_channel" "oncall" {
  display_name = "On-call (email)"
  type         = "email"
  labels = {
    email_address = "oncall@example.com"
  }
  user_labels = {
    service       = "api"
    env           = "prod"
    namespace     = "example"
    owner         = "platform-team"
    "managed-by"  = "terraform"
    tenant        = "shared"
    "cost-center" = "platform"
  }
}
