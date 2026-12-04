# The project's budget and its cost alerts as code: idle CPU (waste) and log ingestion (over-consumption).
resource "google_billing_budget" "example_project" {
  billing_account = "000000-000000-000000"
  display_name    = "example-project monthly"
  budget_filter {
    projects = ["projects/123456789012"]
  }
  amount {
    specified_amount {
      currency_code = "USD"
      units         = "200"
    }
  }
  threshold_rules {
    threshold_percent = 0.5
  }
  threshold_rules {
    threshold_percent = 0.9
  }
  threshold_rules {
    threshold_percent = 1.0
    spend_basis       = "FORECASTED_SPEND"
  }
  all_updates_rule {
    monitoring_notification_channels = [google_monitoring_notification_channel.oncall.id]
  }
}

locals {
  idle = {
    api = { metric = "run.googleapis.com/container/cpu/utilizations", resource = "cloud_run_revision", comparison = "COMPARISON_LT" }
    db  = { metric = "cloudsql.googleapis.com/database/cpu/utilization", resource = "cloudsql_database", comparison = "COMPARISON_LT" }
  }
}

resource "google_monitoring_alert_policy" "idle" {
  for_each     = local.idle
  display_name = "idle: ${each.key}"
  combiner     = "OR"
  conditions {
    display_name = "${each.key} CPU under 5% for 6 hours"
    condition_threshold {
      filter          = "metric.type = \"${each.value.metric}\" AND resource.type = \"${each.value.resource}\""
      comparison      = each.value.comparison
      threshold_value = 0.05
      duration        = "21600s"
    }
  }
  notification_channels = [google_monitoring_notification_channel.oncall.id]
  user_labels           = local.api_labels
}

resource "google_monitoring_alert_policy" "log_ingestion" {
  display_name = "example-project: log ingestion above 5 GiB a day"
  combiner     = "OR"
  conditions {
    display_name = "bytes ingested into Cloud Logging"
    condition_threshold {
      filter          = "metric.type = \"logging.googleapis.com/billing/bytes_ingested\" AND resource.type = \"global\""
      comparison      = "COMPARISON_GT"
      threshold_value = 5368709120
      duration        = "0s"
      aggregations {
        alignment_period   = "86400s"
        per_series_aligner = "ALIGN_SUM"
      }
    }
  }
  notification_channels = [google_monitoring_notification_channel.oncall.id]
  user_labels           = local.api_labels
}
