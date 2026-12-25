import hashlib
import io
import json
import subprocess
import urllib.parse

import pytest

from acfm import install
from acfm.core import report, updates

SUM = "a" * 64


def release(tag, **changes):
    name = f"auto-cpufreq-mod_{tag.lstrip('v')}_all.deb"
    return {"tag_name": tag, "body": "## New\n- **One** [link](http://x)", "html_url": "page",
            "prerelease": "beta" in tag, "assets": [{
                "name": name, "digest": f"sha256:{SUM}",
                "browser_download_url": f"https://github.com/{updates.REPO}/{name}"}], **changes}


def test_versions_sort():
    order = ["v3.2.0-11", "4.0.0~alpha3", "v4.0.0-beta2", "4.0.0~beta10", "4.0.0-rc1",
             "v4.0.0", "4.0.0-1", "4.0.1", "v4.1"]
    keys = [updates.version_key(v) for v in order]
    assert None not in keys and keys == sorted(keys) and len(set(keys)) == len(keys)
    assert updates.version_key("dev") is None


def test_newest():
    found = [release(t) for t in ("v3.1.0-11", "v4.0.0-beta9", "v4.0.0-beta12", "nightly")]
    assert updates.newest(found, "4.0.0~beta7").version == "4.0.0-beta12"
    assert updates.newest(found, "4.0.0~beta12") is None
    assert updates.newest(found, "4.0.0") is None
    assert updates.newest([*found, release("v4.1.0-beta1")], "4.0.0") is None
    assert updates.newest([*found, release("v4.0.0")], "4.0.0~beta7").version == "4.0.0"
    assert updates.newest([release("v5.0.0", draft=True)], "4.0.0") is None
    assert updates.newest([release("v3.2.0-11")], "1.0") is None  # The old program
    assert updates.newest([release("v3.2.0-11"), release("v1.1")], "1.0").version == "1.1"
    assert updates.newest([release("v1.10"), release("v1.9")], "1.0").version == "1.10"
    assert updates.newest(found, "4.0.0~beta7").notes == "New\n• One link"


@pytest.mark.parametrize("asset", [
    {"digest": None}, {"digest": "md5:1"}, {"name": "other_1_all.deb"},
    {"browser_download_url": "http://github.com/a_all.deb"},
    {"browser_download_url": "https://github.com.evil.example/a_all.deb"}])
def test_a_doubtful_file_is_not_offered(asset):
    data = release("v5.0.0")
    data["assets"][0].update(asset)
    assert updates.newest([data], "4.0.0").url == ""


class Reply(io.BytesIO):
    headers = {"Content-Length": "4"}


def test_download_checks_the_sum(tmp_path):
    good = updates.Release("5", "", "", "https://github.com/x", hashlib.sha256(b"data").hexdigest())
    seen = []
    path = updates.download(good, tmp_path / "a", seen.append, lambda _url: Reply(b"data"))
    assert open(path, "rb").read() == b"data" and seen == [1.0]
    with pytest.raises(ValueError):
        updates.download(good, tmp_path / "b", seen.append, lambda _url: Reply(b"evil"))
    assert list((tmp_path / "b").iterdir()) == []


def test_check_reads_the_list():
    assert updates.check(lambda url: Reply(json.dumps([release("v99.0.0")]).encode())
                         ).version == "99.0.0"


def package(folder, name, version):
    root = folder / f"{name}{version}"
    (root / "DEBIAN").mkdir(parents=True)
    (root / "DEBIAN/control").write_text(
        f"Package: {name}\nVersion: {version}\nArchitecture: all\n"
        "Maintainer: a <a@b.c>\nDescription: test\n")
    subprocess.run(["dpkg-deb", "--root-owner-group", "-b", root, f"{root}.deb"], check=True,
                   stdout=subprocess.DEVNULL)
    return f"{root}.deb"


def test_root_helper_refuses(tmp_path):
    digest = lambda path: hashlib.sha256(open(path, "rb").read()).hexdigest()
    new = package(tmp_path, "auto-cpufreq-mod", "4.0.0~beta9")
    other = package(tmp_path, "evil", "9")
    assert install.refuse(new, digest(new), "4.0.0~beta7") == ""
    assert install.refuse(new, SUM, "4.0.0~beta7") == "checksum"
    assert install.refuse(new, digest(new), "4.0.0") == "not newer"
    first = package(tmp_path, "auto-cpufreq-mod", "1:1.0")  # Numbers start again.
    assert install.refuse(first, digest(first), "4.0.0~beta20") == ""
    assert install.refuse(first, digest(first), "1:1.0") == "not newer"
    assert install.refuse(other, digest(other), "4.0.0~beta7") == "another package"


def test_report_holds_nothing_personal():
    about = ("/home/serhii", ["Serhii Van", "Serhii", "Van", "serhii", "optiplex"])
    text = ("File /home/serhii/Documents/taxes 2026.pdf on optiplex, mail me@mail.com, "
            "10.0.0.5 aa:bb:cc:dd:ee:ff token=abc123 /media/serhii/USB/x\n"
            "/usr/lib/auto-cpufreq-mod/acfm/app.py line 5 https://site.com/private?a=1")
    result = report.clean(text, about)
    for secret in ("serhii", "taxes", "optiplex", "me@", "10.0.0.5", "aa:bb", "abc123",
                   "USB", "private"):
        assert secret.lower() not in result.lower(), result
    assert "/usr/lib/auto-cpufreq-mod/acfm/app.py line 5" in result


def test_issue_address_fits():
    url, cut = report.issue_url("short", "что случилось")
    assert not cut and urllib.parse.parse_qs(url.split("?")[1])["body"][0].startswith("что")
    url, cut = report.issue_url("ошибка\n" * 3000)
    assert cut and len(url) <= report.LONGEST_URL
