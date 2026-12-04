# Saturation alerts for api and its database, and the nightly job's failure, duration and queue alerts.
locals {
  api_saturation = {
    cpu       = { metric = "container/cpu/utilizations", threshold = 0.8 }
    memory    = { metric = "container/memory/utilizations", threshold = 0.85 }
    instances = { metric = "container/instance_count", threshold = 40 }
  }
  sql_saturation = {
    cpu         = { metric = "database/cpu/utilization", threshold = 0.8 }
    memory      = { metric = "database/memory/utilization", threshold = 0.9 }
    connections = { metric = "database/postgresql/num_backends", threshold = 80 }
    up          = { metric = "database/up", threshold = 1 }
  }
  api_labels = {
    service       = "api"
    env           = "prod"
    namespace     = "example"
    owner         = "platform-team"
    "managed-by"  = "terraform"
    tenant        = "shared"
    "cost-center" = "platform"
  }
}

resource "google_monitoring_alert_policy" "api_saturation" {
  for_each     = local.api_saturation
  display_name = "api: ${each.key}"
  combiner     = "OR"
  conditions {
    display_name = "${each.value.metric} above ${each.value.threshold}"
    condition_threshold {
      filter          = "metric.type = \"run.googleapis.com/${each.value.metric}\" AND resource.type = \"cloud_run_revision\""
      comparison      = "COMPARISON_GT"
      threshold_value = each.value.threshold
      duration        = "300s"
    }
  }
  notification_channels = [google_monitoring_notification_channel.oncall.id]
  user_labels           = local.api_labels
}

resource "google_monitoring_alert_policy" "sql_saturation" {
  for_each     = local.sql_saturation
  display_name = "example-pg: ${each.key}"
  combiner     = "OR"
  conditions {
    display_name = "${each.value.metric} past ${each.value.threshold}"
    condition_threshold {
      filter          = "metric.type = \"cloudsql.googleapis.com/${each.value.metric}\" AND resource.type = \"cloudsql_database\""
      comparison      = "COMPARISON_GT"
      threshold_value = each.value.threshold
      duration        = "600s"
    }
  }
  notification_channels = [google_monitoring_notification_channel.oncall.id]
  user_labels           = merge(local.api_labels, { purpose = "database" })
}

resource "google_monitoring_alert_policy" "nightly" {
  display_name = "nightly: failed, slow, stuck or starved"
  combiner     = "OR"
  conditions {
    display_name = "an execution failed"
    condition_threshold {
      filter          = "metric.type = \"run.googleapis.com/job/completed_execution_count\" AND resource.type = \"cloud_run_job\" AND metric.labels.result = \"failed\""
      comparison      = "COMPARISON_GT"
      threshold_value = 0
      duration        = "0s"
    }
  }
  conditions {
    display_name = "a run took over an hour"
    condition_threshold {
      filter          = "metric.type = \"workload.googleapis.com/nightly.run.duration\" AND resource.type = \"generic_task\""
      comparison      = "COMPARISON_GT"
      threshold_value = 3600
      duration        = "0s"
    }
  }
  conditions {
    display_name = "cpu, memory and running attempts"
    condition_threshold {
      filter          = "metric.type = \"run.googleapis.com/container/cpu/allocation_time\" OR metric.type = \"run.googleapis.com/container/memory/allocation_time\" OR metric.type = \"run.googleapis.com/job/running_task_attempts\""
      comparison      = "COMPARISON_GT"
      threshold_value = 10000
      duration        = "3600s"
    }
  }
  conditions {
    display_name = "work is piling up"
    condition_threshold {
      filter          = "metric.type = \"pubsub.googleapis.com/subscription/num_undelivered_messages\" AND resource.type = \"pubsub_subscription\""
      comparison      = "COMPARISON_GT"
      threshold_value = 1000
      duration        = "900s"
    }
  }
  notification_channels = [google_monitoring_notification_channel.oncall.id]
  user_labels = {
    service       = "nightly"
    env           = "prod"
    namespace     = "example"
    owner         = "platform-team"
    "managed-by"  = "terraform"
    tenant        = "shared"
    "cost-center" = "platform"
  }
}
