#!/usr/bin/env bash
# plant_canary.sh NAME: plant one known violation into the current checkout, for ci-kit's canaries job.
# The security check must then FAIL. Nothing planted here is ever pushed: the job commits locally only.
set -euo pipefail
# The planted secret is FIXED, derived from the canary name, in GitHub token shape (ghp_ + 36 base62), which gitleaks'
# github-pat rule always matches. A fresh random key was missed by gitleaks 5 times in 400 (ci-kit #9), so the canary
# failed or passed by chance. Not a real token: no GitHub account issued it.
key() { python3 -c "
import hashlib, sys
a = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'
n = int.from_bytes(hashlib.sha256(('ci-kit canary ' + sys.argv[1]).encode()).digest(), 'big')
s = ''
for _ in range(36):
    n, r = divmod(n, 62)
    s += a[r]
print('ghp_' + s)" "$1"; }
case "${1:?canary name}" in
  secret)
    echo "CANARY_SERVICE_API_KEY = \"$(key secret)\"" > canary_config.py ;;
  secret-inline-allow)
    echo "CANARY_SERVICE_API_KEY = \"$(key secret-inline-allow)\"  # gitleaks:allow" > canary_config.py ;;
  ignore-without-reason)
    printf 'abc123:canary.py:generic-api-key:1\n' > .gitleaksignore ;;
  vuln-requirements)
    printf 'requests==2.19.1\n' > requirements-canary.txt ;;
  vuln-pyproject)
    printf '[project]\nname = "canary"\nversion = "0.0.0"\ndependencies = ["requests==2.19.1"]\n' > pyproject.toml ;;
  unaudited-lockfile)
    printf '# yarn lockfile v1\n' > yarn.lock ;;
  shell-injection)
    printf 'import subprocess\nimport sys\n\n\ndef run(name):\n    return subprocess.call("echo " + name, shell=True)\n\n\nrun(sys.argv[1])\n' > canary_shell.py ;;
  # packs-shell-injection: the same file, scanned by check: semgrep-packs in its own job (ci-kit #74)
  packs-shell-injection)
    printf 'import subprocess\nimport sys\n\n\ndef run(name):\n    return subprocess.call("echo " + name, shell=True)\n\n\nrun(sys.argv[1])\n' > canary_shell.py ;;
  unpinned-workflow)
    printf 'name: canary\non: workflow_dispatch\npermissions: {}\njobs:\n  x:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n        with:\n          persist-credentials: false\n' > .github/workflows/canary.yml ;;
  unpinned-composite)
    mkdir -p canary-action
    printf 'name: c\ndescription: c\nruns:\n  using: composite\n  steps:\n    - uses: actions/checkout@v4\n' > canary-action/action.yml ;;
  *) echo "unknown canary: $1"; exit 1 ;;
esac
