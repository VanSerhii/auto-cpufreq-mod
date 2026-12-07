import os, glob, re
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib

def get_hardware_pstates():
    # 1. Прямое чтение таблицы из драйвера cpufreq
    avail_p = "/sys/devices/system/cpu/cpu0/cpufreq/scaling_available_frequencies"
    freqs = []
    if os.path.exists(avail_p):
        try:
            raw = open(avail_p).read().strip().split()
            freqs = sorted({int(round(int(x) / 1000.0)) for x in raw if x.isdigit()})
        except Exception:
            pass

    # 2. Проверяем AMD Llano (Family 12h / 18 dec) — добавляем MSR-ступени разгона
    is_llano = False
    try:
        txt = open("/proc/cpuinfo", encoding="utf-8").read()
        if "AuthenticAMD" in txt and ("cpu family\t: 18" in txt or "cpu family : 18" in txt):
            is_llano = True
    except Exception:
        pass

    if is_llano:
        for f in (800, 1400, 2300):
            if f not in freqs:
                freqs.append(f)
        freqs.sort()
    elif not freqs:
        # Для современных intel_pstate / amd-pstate-epp строим сетку из аппаратных границ ядра
        def _rk(p, fb):
            try: return int(round(int(open(p).read().strip()) / 1000.0))
            except Exception: return fb
        fmin = _rk("/sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_min_freq", 800)
        fmax = _rk("/sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_max_freq", 3000)
        fbase = _rk("/sys/devices/system/cpu/cpu0/cpufreq/base_frequency", (fmin + fmax) // 2)
        freqs = sorted({fmin, (fmin + fbase) // 2, fbase, (fbase + fmax) // 2, fmax})

    return freqs

def get_cpu_passport():
    txt = ""
    try:
        txt = open("/proc/cpuinfo", encoding="utf-8").read()
    except Exception:
        pass

    logical = os.cpu_count() or 1
    phys_ids = set(re.findall(r"core id\s*:\s*(\d+)", txt))
    physical = len(phys_ids) if phys_ids else logical

    # Чтение кэша L1 / L2 / L3 из sysfs
    l1, l2, l3 = "—", "—", "—"
    for idx_dir in sorted(glob.glob("/sys/devices/system/cpu/cpu0/cache/index*")):
        try:
            lvl = open(os.path.join(idx_dir, "level")).read().strip()
            sz = open(os.path.join(idx_dir, "size")).read().strip()
            ctype = open(os.path.join(idx_dir, "type")).read().strip()
            if lvl == "1" and ctype in ("Data", "Unified"):
                l1 = sz
            elif lvl == "2":
                l2 = sz
            elif lvl == "3":
                l3 = sz
        except Exception:
            pass

    # Ключевые наборы инструкций
    flags_m = re.search(r"flags\s*:\s*(.+)", txt)
    flags = set(flags_m.group(1).split()) if flags_m else set()
    wanted = [
        ("sse4_2", "SSE4.2"), ("avx", "AVX"), ("avx2", "AVX2"),
        ("avx512f", "AVX-512"), ("aes", "AES-NI"), ("svm", "AMD-V"), ("vmx", "VT-x")
    ]
    ext_list = [label for key, label in wanted if key in flags]
    ext_str = ", ".join(ext_list) if ext_list else "x86-64"

    return {
        "cores_str": f"{physical}C / {logical}T",
        "cache_str": f"L1: {l1} · L2: {l2} · L3: {l3}",
        "ext_str": ext_str,
        "pstates_str": " · ".join(str(x) for x in get_hardware_pstates()) + " MHz"
    }

_passport_attached = False
_mult_lbl = None

def _attach_passport_ui():
    global _passport_attached, _mult_lbl
    if _passport_attached:
        return False
    import lang_ui
    tr = lang_ui._map_text
    info = get_cpu_passport()

    for win in Gtk.Window.list_toplevels():
        st = [win]
        while st:
            w = st.pop()
            if isinstance(w, Gtk.Frame):
                lbl = w.get_label() or ""
                # 1. В блок "Информация о системе" добавляем паспортные данные ЦП
                if any(k in lbl for k in ("Информация о системе", "System Information", "Інформація про систему", "Informacje o systemie", "Systeminformationen", "Informations système", "Información del sistema", "Informações do sistema", "Informazioni di sistema", "系统信息", "システム情報")):
                    box = w.get_child()
                    if isinstance(box, Gtk.Box) and not getattr(w, "_pass_ok", False):
                        w._pass_ok = True
                        grid = Gtk.Grid(column_spacing=16, row_spacing=4)
                        grid.set_margin_top(6)

                        rows = [
                            (tr("Cores / Threads"), info["cores_str"]),
                            (tr("Cache L1 / L2 / L3"), info["cache_str"]),
                            (tr("Extensions"), info["ext_str"]),
                        ]
                        for r_i, (k_t, v_t) in enumerate(rows):
                            kl = Gtk.Label(label=k_t); kl.set_halign(Gtk.Align.START); kl.set_xalign(0)
                            vl = Gtk.Label(label=v_t); vl.set_halign(Gtk.Align.START); vl.set_xalign(0)
                            grid.attach(kl, 0, r_i, 1, 1)
                            grid.attach(vl, 1, r_i, 1, 1)

                        km = Gtk.Label(label=tr("Multiplier (Live)")); km.set_halign(Gtk.Align.START); km.set_xalign(0)
                        _mult_lbl = Gtk.Label(label="—"); _mult_lbl.set_halign(Gtk.Align.START)
                        grid.attach(km, 0, len(rows), 1, 1)
                        grid.attach(_mult_lbl, 1, len(rows), 1, 1)

                        box.pack_start(grid, False, False, 0)
                        grid.show_all()

                # 2. В блок "Управление частотой процессора" добавляем реальную таблицу P-states
                if any(k in lbl for k in ("Управление частотой", "CPU Frequency", "Керування частотою", "Częstotliwość CPU", "CPU-Frequenz", "Fréquence CPU", "Frecuencia CPU", "Frequência CPU", "Frequenza CPU", "CPU 频率", "CPU周波数")):
                    box = w.get_child()
                    if isinstance(box, Gtk.Box) and not getattr(w, "_pstates_ok", False):
                        w._pstates_ok = True
                        ps_lbl = Gtk.Label()
                        ps_lbl.set_markup(f'<span size="small" foreground="#94a3b8">{tr("Hardware P-states:")} <b>{info["pstates_str"]}</b></span>')
                        ps_lbl.set_halign(Gtk.Align.START)
                        ps_lbl.set_margin_top(2)
                        box.pack_start(ps_lbl, False, False, 0)
                        ps_lbl.show()
                        _passport_attached = True
            if hasattr(w, "get_children"):
                st.extend(w.get_children())
    return not _passport_attached

def _update_multiplier():
    if _mult_lbl is not None:
        try:
            txt = open("/proc/cpuinfo").read()
            freqs = [float(x) for x in re.findall(r"cpu MHz\s*:\s*([0-9.]+)", txt)]
            if freqs:
                avg = sum(freqs) / len(freqs)
                ratio = avg / 100.0
                _mult_lbl.set_markup(f'<span foreground="#38bdf8" weight="bold">x{ratio:.1f}</span> <span size="small" foreground="#94a3b8">(100 MHz × {ratio:.1f})</span>')
        except Exception:
            pass
    return True

GLib.timeout_add(350, _attach_passport_ui)
GLib.timeout_add(1100, _update_multiplier)
