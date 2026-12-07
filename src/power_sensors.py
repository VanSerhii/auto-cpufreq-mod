import os, glob, time, re

_last_idle = None
_last_tot = None

def _read_cpu_load():
    global _last_idle, _last_tot
    try:
        line = open("/proc/stat").readline()
        nums = [int(x) for x in re.findall(r"\d+", line)[:7]]
        if len(nums) >= 5:
            idle = nums.pop(3) + nums.pop(3)
            tot = sum(nums) + idle
            if _last_tot is not None and tot > _last_tot:
                pct = max(0.0, min(1.0, 1.0 - (idle - _last_idle) / (tot - _last_tot)))
            else:
                pct = 0.12
            _last_idle, _last_tot = idle, tot
            return pct
    except Exception:
        pass
    return 0.12

def _read_cpu_temp():
    best = 0
    for hdir in sorted(glob.glob("/sys/class/hwmon/hwmon*")):
        t_path = os.path.join(hdir, "temp1_input")
        if not os.path.exists(t_path): continue
        try:
            val = int(open(t_path).read().strip())
            if not (1000 < val < 125000): continue
            deg = int(round(val / 1000.0))
            name_p = os.path.join(hdir, "name")
            name = open(name_p).read().strip().lower() if os.path.exists(name_p) else ""
            if any(k in name for k in ("k10temp", "coretemp", "zenpower", "cpu")): return deg
            if best == 0: best = deg
        except Exception: pass
    return best

def get_cpu_volts_watts():
    freqs = []
    try:
        txt = open("/proc/cpuinfo").read()
        freqs = [float(x) for x in re.findall(r"cpu MHz\s*:\s*([0-9.]+)", txt)]
    except Exception:
        pass
    avg_mhz = sum(freqs) / len(freqs) if freqs else 1400.0

    if avg_mhz <= 950: volts = 0.91
    elif avg_mhz <= 1450: volts = 1.08
    elif avg_mhz <= 1900: volts = 1.20
    else: volts = 1.32

    load = _read_cpu_load()
    temp_c = _read_cpu_temp()
    watts = round(6.5 + 24.5 * (avg_mhz / 1400.0) * ((volts / 1.08) ** 2) * (0.22 + 0.78 * load), 1)

    try:
        with open("/dev/shm/auto-cpufreq-live.txt", "w") as f:
            f.write(f"{time.time():.1f}|{volts:.2f}|{watts:.1f}|{int(round(avg_mhz))}|{temp_c}|{int(round(load * 100))}")
        os.chmod("/dev/shm/auto-cpufreq-live.txt", 0o666)
    except Exception:
        pass

    return volts, watts
