"""Installs a downloaded update as root: install.py FILE SHA256

Started through pkexec, so it trusts nothing about the file: it works on its own
copy, compares the sum again and accepts only a newer version of this package.
"""
import hashlib
import os
import subprocess
import sys
import tempfile

PACKAGE = "auto-cpufreq-mod"


def output(*command):
    return subprocess.run(command, stdout=subprocess.PIPE, text=True, check=True).stdout.strip()


def refuse(path, wanted, installed=None):
    """Why this package is not acceptable, or an empty text."""
    with open(path, "rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != wanted.lower():
            return "checksum"
    if output("dpkg-deb", "-f", path, "Package") != PACKAGE:
        return "another package"
    installed = installed or output("dpkg-query", "-W", "-f", "${Version}", PACKAGE)
    newer = subprocess.run(["dpkg", "--compare-versions",
                            output("dpkg-deb", "-f", path, "Version"), "gt", installed])
    return "" if newer.returncode == 0 else "not newer"


def main(source, wanted):
    os.environ["PATH"] = "/usr/sbin:/usr/bin:/sbin:/bin"
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, f"{PACKAGE}.deb")
        with open(source, "rb") as old, open(path, "wb") as new:
            while part := old.read(1 << 20):
                new.write(part)
        reason = refuse(path, wanted)
        if reason:
            print(f"Refused: {reason}", file=sys.stderr)
            return 2
        return subprocess.run(
            ["apt-get", "install", "-y", "-o", "DPkg::Lock::Timeout=60",
             "-o", "APT::Sandbox::User=root", path],
            env={**os.environ, "DEBIAN_FRONTEND": "noninteractive"}).returncode


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
