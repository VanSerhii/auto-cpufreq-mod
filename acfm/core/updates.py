"""New versions from the GitHub releases of this program. No GTK in here.

It asks only GitHub and sends nothing about the user. A package is accepted only
with the SHA-256 that GitHub itself states for the file; the root helper checks
the same sum again on its own copy, so a file cannot be swapped in between.
"""
import hashlib
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

from .. import VERSION

REPO = "VanSerhii/auto-cpufreq-mod"
PACKAGE = "auto-cpufreq-mod"
API = f"https://api.github.com/repos/{REPO}/releases?per_page=20"
HOSTS = {"github.com", "api.github.com", "objects.githubusercontent.com",
         "release-assets.githubusercontent.com"}
STAGES = {"alpha": 0, "beta": 1, "rc": 2, None: 3}
LARGEST = 50 * 2**20
# The numbers started again at 1.0. This one belongs to the old program.
RETIRED = {"v3.2.0-11"}


@dataclass
class Release:
    version: str
    notes: str
    page: str
    url: str = ""
    sha256: str = ""


def version_key(text):
    """'v4.0.0-beta7' and '4.0.0~beta7' -> a value that sorts; None for others."""
    match = re.fullmatch(
        r"v?(\d+)\.(\d+)(?:\.(\d+))?(?:[~-](alpha|beta|rc)\.?(\d+)|-(\d+))?", text or "")
    if not match:
        return None
    major, minor, patch, stage, number, revision = match.groups()
    return (int(major), int(minor), int(patch or 0), STAGES[stage],
            int(number or revision or 0))


def is_trial(version):
    return bool(re.search("alpha|beta|rc", version))


def safe(url):
    parts = urllib.parse.urlparse(url)
    return parts.scheme == "https" and parts.hostname in HOSTS


def plain(text, limit=1500):
    """Release notes without Markdown."""
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", (text or "").replace("\r", ""))
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"(?m)^\s*#+\s*|\*\*|`", "", text)
    text = re.sub(r"(?m)^\s*[-*]\s+", "• ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text if len(text) <= limit else text[:limit].rsplit("\n", 1)[0] + "\n…"


def newest(releases, current=VERSION):
    """The newest release above the current one, or None. Trial versions are
    offered only to those who use a trial version already."""
    best, best_key = None, version_key(current)
    for data in releases:
        tag = str(data.get("tag_name") or "")
        key = version_key(tag)
        if key is None or key <= best_key or data.get("draft") or tag in RETIRED:
            continue
        if not is_trial(current) and (data.get("prerelease") or is_trial(tag)):
            continue
        release = Release(tag.lstrip("v"), plain(data.get("body")),
                          str(data.get("html_url") or ""))
        for asset in data.get("assets") or []:
            name, url = str(asset.get("name")), str(asset.get("browser_download_url"))
            digest = str(asset.get("digest") or "").lower()
            if (re.fullmatch(PACKAGE + r"_[\w.~+-]+_all\.deb", name) and safe(url)
                    and re.fullmatch(r"sha256:[0-9a-f]{64}", digest)):
                release.url, release.sha256 = url, digest[7:]
        best, best_key = release, key
    return best


class _SafeRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, stream, code, message, headers, url):
        if not safe(url):
            raise urllib.error.URLError("unexpected address")
        return super().redirect_request(request, stream, code, message, headers, url)


def _open(url):
    request = urllib.request.Request(url, headers={"User-Agent": f"{PACKAGE}/{VERSION}"})
    return urllib.request.build_opener(_SafeRedirects).open(request, timeout=20)


def check(opener=_open):
    """Raises OSError or ValueError when GitHub cannot be asked."""
    with opener(API) as stream:
        return newest(json.loads(stream.read(LARGEST)))


def download(release, folder, progress, opener=_open):
    """The path of the checked package. Raises ValueError for a wrong sum."""
    os.makedirs(folder, mode=0o700, exist_ok=True)
    path = os.path.join(folder, f"{PACKAGE}.deb")
    digest, done = hashlib.sha256(), 0
    with opener(release.url) as stream, open(path, "wb") as file:
        size = int(stream.headers.get("Content-Length") or 0)
        while part := stream.read(65536):
            done += len(part)
            if done > LARGEST:
                raise ValueError("too large")
            digest.update(part)
            file.write(part)
            progress(done / size if size else 0)
    if digest.hexdigest() != release.sha256:
        os.unlink(path)
        raise ValueError("checksum")
    return path
