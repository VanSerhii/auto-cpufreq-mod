"""The built-in disks: what kind each one is, and which sensor belongs to it."""
import re


def disks(fs):
    """[{"name", "kind": "nvme" | "ssd" | "hdd", "model", "bytes"}], no sticks and no
    disks on a USB cable."""
    found = []
    for path in fs.glob("/sys/block/*"):
        name = path.rsplit("/", 1)[1]
        nvme = re.fullmatch(r"(nvme\d+)n\d+", name)
        if not nvme and not re.fullmatch(r"sd[a-z]+", name):
            continue
        if fs.read(f"{path}/removable") == "1" or "/usb" in str(fs.path(path).resolve()):
            continue
        size = (fs.read_int(f"{path}/size") or 0) * 512
        if not size:
            continue  # A card reader without a card
        model = fs.read(f"/sys/class/nvme/{nvme[1]}/model" if nvme
                        else f"{path}/device/model") or ""
        found.append({
            "name": name, "bytes": size, "model": " ".join(model.split()).rstrip("-"),
            "kind": "nvme" if nvme else
            "hdd" if fs.read(f"{path}/queue/rotational") == "1" else "ssd"})
    return found


def chips(fs, found):
    """{"hwmon3": "nvme0n1"}"""
    result = {}
    for disk in found:
        name = disk["name"]
        home = (f"/sys/class/nvme/{re.match(r'nvme[0-9]+', name)[0]}"
                if disk["kind"] == "nvme" else f"/sys/block/{name}/device")
        for path in fs.glob(f"{home}/hwmon[0-9]*") + fs.glob(f"{home}/hwmon/hwmon[0-9]*"):
            result.setdefault(path.rsplit("/", 1)[1], name)
    return result
