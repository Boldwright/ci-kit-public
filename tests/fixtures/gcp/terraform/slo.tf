# The api SLO and its two multi-window burn-rate alerts (SRE Workbook: 14.4x over 1h and 5m, 6x over 6h and 30m).
resource "google_monitoring_custom_service" "api" {
  service_id   = "api"
  display_name = "api"
}

resource "google_monitoring_slo" "api_availability" {
  service             = google_monitoring_custom_service.api.service_id
  slo_id              = "api-availability"
  display_name        = "api: 99.5% of requests succeed over 28 days"
  goal                = 0.995
  rolling_period_days = 28
  request_based_sli {
    good_total_ratio {
      good_service_filter  = "metric.type=\"run.googleapis.com/request_count\" resource.type=\"cloud_run_revision\" resource.label.\"service_name\"=\"api\" metric.label.\"response_code_class\"=\"2xx\""
      total_service_filter = "metric.type=\"run.googleapis.com/request_count\" resource.type=\"cloud_run_revision\" resource.label.\"service_name\"=\"api\""
    }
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

resource "google_monitoring_alert_policy" "api_fast_burn" {
  display_name = "api: fast error budget burn"
  combiner     = "AND"
  conditions {
    display_name = "burn rate over 1h above 14.4"
    condition_threshold {
      filter          = "select_slo_burn_rate(\"${google_monitoring_slo.api_availability.name}\", \"3600s\")"
      comparison      = "COMPARISON_GT"
      threshold_value = 14.4
      duration        = "0s"
    }
  }
  conditions {
    display_name = "burn rate over 5m above 14.4"
    condition_threshold {
      filter          = "select_slo_burn_rate(\"${google_monitoring_slo.api_availability.name}\", \"300s\")"
      comparison      = "COMPARISON_GT"
      threshold_value = 14.4
      duration        = "0s"
    }
  }
  notification_channels = [google_monitoring_notification_channel.oncall.id]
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

resource "google_monitoring_alert_policy" "api_slow_burn" {
  display_name = "api: slow error budget burn"
  combiner     = "AND"
  conditions {
    display_name = "burn rate over 6h above 6"
    condition_threshold {
      filter          = "select_slo_burn_rate(\"${google_monitoring_slo.api_availability.name}\", \"21600s\")"
      comparison      = "COMPARISON_GT"
      threshold_value = 6
      duration        = "0s"
    }
  }
  conditions {
    display_name = "burn rate over 30m above 6"
    condition_threshold {
      filter          = "select_slo_burn_rate(\"${google_monitoring_slo.api_availability.name}\", \"1800s\")"
      comparison      = "COMPARISON_GT"
      threshold_value = 6
      duration        = "0s"
    }
  }
  notification_channels = [google_monitoring_notification_channel.oncall.id]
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

# The nightly job's SLO reads a metric its own code emits: runs, split by outcome.
resource "google_monitoring_custom_service" "nightly" {
  service_id   = "nightly"
  display_name = "nightly"
}

resource "google_monitoring_slo" "nightly_success" {
  service             = google_monitoring_custom_service.nightly.service_id
  slo_id              = "nightly-success"
  display_name        = "nightly: 99% of runs succeed over 28 days"
  goal                = 0.99
  rolling_period_days = 28
  request_based_sli {
    good_total_ratio {
      good_service_filter  = "metric.type=\"workload.googleapis.com/nightly.runs\" metric.label.\"outcome\"=\"ok\""
      total_service_filter = "metric.type=\"workload.googleapis.com/nightly.runs\""
    }
  }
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

resource "google_monitoring_alert_policy" "nightly_fast_burn" {
  display_name = "nightly: fast error budget burn"
  combiner     = "AND"
  conditions {
    display_name = "burn rate over 1h above 14.4"
    condition_threshold {
      filter          = "select_slo_burn_rate(\"${google_monitoring_slo.nightly_success.name}\", \"60m\")"
      comparison      = "COMPARISON_GT"
      threshold_value = 14.4
      duration        = "0s"
    }
  }
  conditions {
    display_name = "burn rate over 5m above 14.4"
    condition_threshold {
      filter          = "select_slo_burn_rate(\"${google_monitoring_slo.nightly_success.name}\", \"5m\")"
      comparison      = "COMPARISON_GT"
      threshold_value = 14.4
      duration        = "0s"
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

resource "google_monitoring_alert_policy" "nightly_slow_burn" {
  display_name = "nightly: slow error budget burn"
  combiner     = "AND"
  conditions {
    display_name = "burn rate over 6h above 6"
    condition_threshold {
      filter          = "select_slo_burn_rate(\"${google_monitoring_slo.nightly_success.name}\", \"6h\")"
      comparison      = "COMPARISON_GT"
      threshold_value = 6
      duration        = "0s"
    }
  }
  conditions {
    display_name = "burn rate over 30m above 6"
    condition_threshold {
      filter          = "select_slo_burn_rate(\"${google_monitoring_slo.nightly_success.name}\", \"30m\")"
      comparison      = "COMPARISON_GT"
      threshold_value = 6
      duration        = "0s"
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
