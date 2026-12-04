#!/usr/bin/env bash
# install_media_tools.sh: ffmpeg and ffprobe for media-gate, without sudo (Thor 2026-11-19).
#
# Our bw-gcp runners (#108) run jobs as a user whose sudo needs a password, so apt-get cannot install ffmpeg there
# (#112's first run on them: "sudo: a password is required"). Both binaries come from pinned packages instead:
#   ffmpeg 7.0.2 static: the imageio-ffmpeg 0.6.0 wheel (pip, hash-checked below)
#   ffprobe 4.0.2 static: ffprobe-static 3.1.0 (npm, pinned with its integrity hash in site_gate_js/package-lock.json)
# They are linked into one folder, which goes on PATH for the rest of the job (GITHUB_PATH) and is printed.
# A system ffmpeg and ffprobe, when both exist, are used as they are.
#
#     bash scripts/install_media_tools.sh            # from the ci-kit root (or KIT=<ci-kit path>)
set -euo pipefail
KIT="${KIT:-$(cd "$(dirname "$0")/.." && pwd)}"
if command -v ffmpeg >/dev/null && command -v ffprobe >/dev/null; then
  echo "media tools: system ffmpeg and ffprobe"; exit 0
fi
bin="${RUNNER_TEMP:-/tmp}/ci-kit-media-bin"
mkdir -p "$bin"
pip install -q --require-hashes -r /dev/stdin <<'REQ'
imageio-ffmpeg==0.6.0 --hash=sha256:c7e46fcec401dd990405049d2e2f475e2b397779df2519b544b8aab515195282
REQ
# The wheel's own static binary, not get_ffmpeg_exe(), which prefers any ffmpeg already on the machine.
ff="$(python -c 'import glob, os, imageio_ffmpeg; print(sorted(glob.glob(os.path.join(os.path.dirname(imageio_ffmpeg.__file__), "binaries", "ffmpeg-linux-x86_64-*")))[-1])')"
ln -sf "$ff" "$bin/ffmpeg"
[ -x "$KIT/scripts/site_gate_js/node_modules/ffprobe-static/bin/linux/x64/ffprobe" ] || \
  (cd "$KIT/scripts/site_gate_js" && npm ci --ignore-scripts --no-audit --no-fund --loglevel=error)
ln -sf "$KIT/scripts/site_gate_js/node_modules/ffprobe-static/bin/linux/x64/ffprobe" "$bin/ffprobe"
chmod +x "$bin/ffmpeg" "$bin/ffprobe" 2>/dev/null || true
"$bin/ffmpeg" -hide_banner -version | head -1
"$bin/ffprobe" -hide_banner -version | head -1
if [ -n "${GITHUB_PATH:-}" ]; then echo "$bin" >> "$GITHUB_PATH"; fi
echo "media tools: $bin"
