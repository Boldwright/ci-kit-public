# Fixture for ci-kit's run-page test: the run names match the real terraform test JUnit from
# boldwright-websites PR 7 (tests/fixtures/terraform-junit-websites-pr7.xml). Bodies are empty.

# Port 80 sends every request to HTTPS with a 301 and keeps the query string.
run "http_redirects_to_https" {}

# Each site hostname redirects to itself on HTTPS with no port in the Location.
run "http_redirect_names_each_host" {}

# Port 443 uses the HTTPS proxy, the certificate map and the shared IP.
run "https_listener_and_tls" {}

# Every hostname gets its own DNS authorization and certificate map entry.
run "certificates_per_host_and_site" {}

# A proxied site reaches its origin over HTTPS with the Host header rewritten.
run "proxied_site_goes_to_origin" {}

# A site without an origin is served from the placeholder bucket.
run "bucket_site_goes_to_placeholder" {}

# The placeholder bucket stays private and is cached by the CDN.
run "placeholder_is_private_and_cached" {}

# Only the load balancer cache-fill account may read the placeholder bucket.
run "placeholder_read_grant_when_allowed" {}

# An origin with a scheme or a path fails input validation.
run "rejects_origin_with_scheme" {}

# A site id with capitals or a dot fails input validation.
run "rejects_bad_site_id" {}
