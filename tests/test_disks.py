"""Each disk by itself, with its kind and its own sensor."""
from acfm.hw.disks import chips, disks
from acfm.hw.sysfs import Sysfs
from machines import put


def disk(root, name, model, size=1_000_000, rotational=0, removable=0):
    home = f"sys/block/{name}"
    put(root, f"{home}/size", size)
    put(root, f"{home}/queue/rotational", rotational)
    put(root, f"{home}/removable", removable)
    put(root, f"{home}/device/model", model)


def computer(root):
    disk(root, "nvme0n1", "")
    put(root, "sys/class/nvme/nvme0/model", "KINGSTON  SNV2S500G ")
    put(root, "sys/class/nvme/nvme0/hwmon5/name", "nvme")
    disk(root, "sda", "Samsung SSD 860")
    disk(root, "sdb", "WDC WD20EZBX", rotational=1)
    put(root, "sys/block/sdb/device/hwmon/hwmon7/name", "drivetemp")
    disk(root, "sdc", "Stick", removable=1)
    disk(root, "sdd", "Card reader", size=0)
    for name in ("loop0", "zram0", "dm-0", "nvme0c0n1", "sda1"):
        disk(root, name, "no disk")
    usb = root / "sys/devices/pci0/usb2/block/sde"
    disk(root, "../devices/pci0/usb2/block/sde", "On a cable")
    (root / "sys/block/sde").symlink_to(usb)
    return Sysfs(root)


def test_kinds_and_sensors(tmp_path):
    fs = computer(tmp_path)
    found = disks(fs)
    assert [(d["name"], d["kind"], d["model"]) for d in found] == [
        ("nvme0n1", "nvme", "KINGSTON SNV2S500G"), ("sda", "ssd", "Samsung SSD 860"),
        ("sdb", "hdd", "WDC WD20EZBX")]
    assert found[0]["bytes"] == 512_000_000
    assert chips(fs, found) == {"hwmon5": "nvme0n1", "hwmon7": "sdb"}


def reading(chip, kind, value, label="", disk="", meaning=""):
    return {"chip": chip, "kind": kind, "value": value, "label": label, "disk": disk,
            "meaning": meaning, "critical": None, "main": False}


def test_a_disk_without_a_sensor_is_shown_all_the_same():
    from acfm.ui.sensor_art import main_first, split_parts
    from acfm.ui.sensors import prepared, with_disks
    both = [{"name": "nvme0n1", "kind": "nvme", "model": "", "bytes": 1},
            {"name": "sda", "kind": "ssd", "model": "", "bytes": 1}]
    sensors = [reading("nvme", "temp", 44, "Composite", "nvme0n1"),
               reading("acpitz", "temp", 28), reading("acpitz", "temp", 30),
               reading("dell_smm", "temp", 47, "CPU"), reading("dell_smm", "fan", 2000),
               reading("coretemp", "temp", 42, "Package id 0")]
    parts = split_parts(prepared(sensors)[0], both)
    assert list(parts) == ["cpu", "fan", "disk:nvme0n1", "disk:sda", "board"]
    assert main_first(parts["cpu"])[0]["value"] == 42  # Not what the BIOS says
    assert parts["disk:sda"][0]["kind"] == "none"
    assert [s["title"] for s in parts["board"]] == [
        "Zone of the BIOS 1", "Zone of the BIOS 2"]
    more = with_disks(sensors, both, {"sda": 31.0, "nvme0n1": 99.0})
    parts = split_parts(prepared(more)[0], both)
    assert [s["value"] for s in parts["disk:sda"]] == [31.0]
    assert [s["value"] for s in parts["disk:nvme0n1"]] == [44]


def test_temperatures_from_udisks():
    from acfm.ui.sensors import DiskHeat
    name, home = "org.freedesktop.UDisks2", "/org/freedesktop/UDisks2"
    block = lambda drive: {f"{name}.Block": {"Drive": f"{home}/drives/{drive}"}}
    drive = lambda kelvin: {f"{name}.Drive": {}, f"{name}.Drive.Ata": {
        "SmartTemperature": kelvin}}
    assert DiskHeat().read({
        f"{home}/block_devices/sda": block("a"), f"{home}/drives/a": drive(304.15),
        f"{home}/block_devices/sdb": block("b"), f"{home}/drives/b": drive(0.0),
        f"{home}/block_devices/loop0": {f"{name}.Block": {"Drive": "/"}},
        f"{home}/Manager": {}}) == {"sda": 31.0}


def test_names_and_doubts_on_a_laptop():
    from acfm.ui.sensor_art import main_first, part_name, split_parts
    from acfm.ui.sensors import prepared
    drive = [{"name": "nvme0n1", "kind": "nvme", "model": "", "bytes": 1}]
    parts = split_parts(prepared([
        reading("nvme", "temp", 31, "Sensor 2", "nvme0n1"),
        reading("nvme", "temp", 29, "Composite", "nvme0n1"),
        reading("acpitz", "temp", 28), reading("acpitz", "temp", 10),
        reading("iwlwifi_1", "temp", 36), reading("BAT1", "power", 10.4)])[0], drive)
    assert part_name("net", drive, parts["net"]) == "Wi-Fi"
    assert part_name("power", drive, parts["power"]) == "Battery"
    assert main_first(parts["disk:nvme0n1"])[0]["value"] == 29  # The whole drive
    assert [s["doubtful"] for s in parts["board"]] == [False, True]


def test_two_drives_are_not_numbered():
    from acfm.ui.sensors import prepared
    titles = [s["title"] for s in prepared([
        reading("drivetemp", "temp", 31, disk="sda"),
        reading("drivetemp", "temp", 36, disk="sdb")])[0]]
    assert titles == ["Temperature", "Temperature"]
