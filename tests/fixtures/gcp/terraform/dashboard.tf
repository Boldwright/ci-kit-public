# The api dashboard: startup, request rate, latency distribution and 5xx errors.
resource "google_monitoring_dashboard" "api" {
  dashboard_json = file("${path.module}/dashboards/api.json")
}
