#!/usr/bin/env python3
"""install_browser_libs: the system libraries Playwright's Chromium needs, without root (Thor 2026-11-19).

Our bw-gcp runners (#108) run jobs as a user whose sudo needs a password, so `playwright install --with-deps` cannot
apt-get Chromium's libraries (#112 on 5d49fbf: "libnspr4.so: cannot open shared object file"). This script asks the
browser binaries which libraries they cannot find (ldd), maps each to its Ubuntu package with Playwright's own table
(lib2package in its driver), downloads those .deb files with `apt-get download` (no root needed; with a private
package index when the machine's is empty), unpacks them into one folder and puts it on LD_LIBRARY_PATH for the rest
of the job (GITHUB_ENV). It repeats until nothing is missing, so libraries the new ones need are fetched too. A library
Playwright's table does not name fails the script by name.

    python scripts/install_browser_libs.py          # after `python -m playwright install chromium`
"""
from __future__ import annotations

import glob
import os
import pathlib
import re
import shutil
import subprocess  # nosec B404 -- runs ldd, apt-get and dpkg-deb with fixed argv
import sys
import tempfile


def distro_key() -> str:
    info = dict(re.findall(r'^(\w+)="?([^"\n]*)"?$', pathlib.Path("/etc/os-release").read_text(), re.M))
    return f"{info.get('ID', 'ubuntu')}{info.get('VERSION_ID', '24.04')}-x64"


def lib2package(key: str) -> dict[str, str]:
    import playwright

    bundle = pathlib.Path(playwright.__file__).parent / "driver/package/lib/coreBundle.js"
    s = bundle.read_text(encoding="utf-8")
    i = s.find(f'"{key}"')
    if i < 0:
        raise SystemExit(f"install_browser_libs: Playwright has no library table for {key}")
    j = s.index("lib2package", i)
    block = s[j: s.index("}", j)]
    return dict(re.findall(r'"([^"]+)":\s*"([^"]+)"', block))


def debian_names(soname: str) -> list[str]:
    """Package names Debian policy gives a library: libfoo.so.3 -> libfoo3, libpixman-1.so.0 -> libpixman-1-0 (a
    hyphen when the name ends in a digit), each also with Ubuntu 24.04's t64 suffix. For libraries Playwright's table
    leaves out because another library pulls them in (libthai.so.0, libxcb-render.so.0, libavahi-client.so.3)."""
    m = re.match(r"^(.+)\.so\.(\d+)", soname)
    if not m:
        return []
    base, major = m.groups()
    name = f"{base}-{major}" if base[-1].isdigit() else f"{base}{major}"
    name = name.lower().replace("_", "-")
    return [name, name + "t64"]


def browser_binaries() -> list[str]:
    root = os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or os.path.expanduser("~/.cache/ms-playwright")
    pats = ["chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell", "chromium-*/chrome-linux64/chrome"]
    return [p for pat in pats for p in glob.glob(os.path.join(root, pat))]


def missing(binaries: list[str], libpath: str) -> set[str]:
    env = dict(os.environ, LD_LIBRARY_PATH=libpath + (":" + os.environ["LD_LIBRARY_PATH"] if os.environ.get("LD_LIBRARY_PATH") else ""))
    out = set()
    for b in binaries:
        r = subprocess.run(["ldd", b], capture_output=True, text=True, env=env)  # nosec B603 B607
        out |= set(re.findall(r"^\s*(\S+) => not found", r.stdout, re.M))
    return out


def download(packages: list[str], work: pathlib.Path) -> list[pathlib.Path]:
    """apt-get download, retried with a private package index when the machine's index cannot serve it."""
    debs = work / "debs"
    debs.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["apt-get", "download", *packages], cwd=debs, capture_output=True, text=True)  # nosec B603 B607
    if r.returncode:
        state = work / "apt"
        for d in ("lists/partial", "cache/archives/partial"):
            (state / d).mkdir(parents=True, exist_ok=True)
        opts = [f"-o=Dir::State::Lists={state / 'lists'}", f"-o=Dir::Cache={state / 'cache'}", "-o=Debug::NoLocking=1"]
        u = subprocess.run(["apt-get", *opts, "update", "-qq"], capture_output=True, text=True)  # nosec B603 B607
        r = subprocess.run(["apt-get", *opts, "download", *packages], cwd=debs, capture_output=True, text=True)  # nosec B603 B607
        if r.returncode:
            raise SystemExit("install_browser_libs: apt-get download failed: " + (r.stderr or u.stderr).strip()[-400:])
    return sorted(debs.glob("*.deb"))


def main() -> int:
    if not shutil.which("ldd"):
        print("install_browser_libs: no ldd here, nothing to check")
        return 0
    binaries = browser_binaries()
    if not binaries:
        print("install_browser_libs: no Playwright Chromium found: run `python -m playwright install chromium` first")
        return 1
    root = pathlib.Path(os.environ.get("RUNNER_TEMP", tempfile.gettempdir())) / "ci-kit-browser-libs"
    libdirs = [root / "usr/lib/x86_64-linux-gnu", root / "lib/x86_64-linux-gnu"]
    libpath = ":".join(map(str, libdirs))
    table, fetched = lib2package(distro_key()), set()
    for _ in range(5):
        need = missing(binaries, libpath)
        if not need:
            break
        guessed = {}
        for n in sorted(x for x in need if x not in table):
            names = debian_names(n)
            if not names:
                print(f"install_browser_libs: no package known for {n}")
                return 1
            guessed[n] = names
        packages = sorted({table[n] for n in need if n in table} - fetched)
        if not packages and not guessed:
            print("install_browser_libs: still missing after fetching their packages: " + ", ".join(sorted(need)))
            return 1
        with tempfile.TemporaryDirectory() as tmp:
            debs = download(packages, pathlib.Path(tmp)) if packages else []
            for n, names in guessed.items():
                for name in names:
                    if name in fetched:
                        break
                    try:
                        debs += download([name], pathlib.Path(tmp) / name)
                        packages.append(name)
                        break
                    except SystemExit:
                        continue
                else:
                    print(f"install_browser_libs: no package found for {n} (tried {', '.join(names)})")
                    return 1
            for deb in debs:
                subprocess.run(["dpkg-deb", "-x", str(deb), str(root)], check=True)  # nosec B603 B607
        fetched |= set(packages)
        print("install_browser_libs: fetched " + ", ".join(packages))
    left = missing(binaries, libpath)
    if left:
        print("install_browser_libs: still missing: " + ", ".join(sorted(left)))
        return 1
    if fetched and os.environ.get("GITHUB_ENV"):
        with open(os.environ["GITHUB_ENV"], "a", encoding="utf-8") as f:
            f.write(f"LD_LIBRARY_PATH={libpath}" + (f":{os.environ['LD_LIBRARY_PATH']}" if os.environ.get("LD_LIBRARY_PATH") else "") + "\n")
    print(f"install_browser_libs: Chromium finds every library ({len(fetched)} packages fetched into {root})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
