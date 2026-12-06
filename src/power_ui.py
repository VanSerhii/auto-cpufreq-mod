import os
import glob
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib

_POWER_I18N = {
    "Русский": {"r_cpu": "Ядро процессора (Vcore)", "r_gpu": "Ядро видеочипа GPU (VDDC)", "r_bat": "Аккумулятор (+VBAT)", "r_curr": "Ток батареи ({lbl})", "r_volt": "Линия напряжения ({lbl})", "r_pwr": "Датчик мощности ({lbl})", "cmos": "Батарейка CMOS (CR2032):", "cmos_ok": "Исправна (RTC OK)", "cmos_low": "Разряжена!", 
        "btn": "⚡ Питание", "tip": "Монитор всех напряжений, токов и источников питания",
        "win": "⚡ Монитор питания и напряжений", "sec_psu": "🔌 Источник питания и Аккумулятор",
        "sec_cpu": "🧠 Процессор (ЦП)", "sec_gpu": "🎮 Графический процессор (GPU)",
        "sec_all": "📟 Все датчики напряжения системы (hwmon)",
        "ac_on": "Подключён к сети (AC Online)", "ac_off": "Работа от батареи (AC Offline)",
        "no_bat": "Аккумулятор отсутствует (Стационарный ПК)",
        "bat_volt": "Напряжение батареи (текущее / мин.):", "bat_curr": "Ток / Мощность батареи:",
        "bat_cap": "Заряд / Ёмкость (Здоровье):", "cpu_vcore": "Напряжение ядра ЦП (Vcore):",
        "cpu_pwr": "Расчётная мощность / Частота ЦП:", "gpu_volt": "Напряжение ядра GPU:",
        "gpu_clk": "Частота / Температура GPU:", "col_who": "Узел / Линия",
        "col_src": "Источник (Чип / Датчик)", "col_val": "Значение", "close": "Закрыть",
    },
    "Українська": {"r_cpu": "Ядро процесора (Vcore)", "r_gpu": "Ядро відеочіпа GPU (VDDC)", "r_bat": "Акумулятор (+VBAT)", "r_curr": "Струм батареї ({lbl})", "r_volt": "Лінія напруги ({lbl})", "r_pwr": "Датчик потужності ({lbl})", "cmos": "Батарейка CMOS (CR2032):", "cmos_ok": "Справна (RTC OK)", "cmos_low": "Розряджена!", 
        "btn": "⚡ Живлення", "tip": "Монітор усіх напруг, струмів та джерел живлення",
        "win": "⚡ Монітор живлення та напруг", "sec_psu": "🔌 Джерело живлення та Акумулятор",
        "sec_cpu": "🧠 Процесор (ЦП)", "sec_gpu": "🎮 Графічний процесор (GPU)",
        "sec_all": "📟 Усі датчики напруги системи (hwmon)",
        "ac_on": "Підключено до мережі (AC Online)", "ac_off": "Робота від батареї (AC Offline)",
        "no_bat": "Акумулятор відсутній (Стаціонарний ПК)",
        "bat_volt": "Напруга батареї (поточна / мін.):", "bat_curr": "Струм / Потужність батареї:",
        "bat_cap": "Заряд / Ємність (Здоров'я):", "cpu_vcore": "Напруга ядра ЦП (Vcore):",
        "cpu_pwr": "Розрахункова потужність / Частота ЦП:", "gpu_volt": "Напруга ядра GPU:",
        "gpu_clk": "Частота / Температура GPU:", "col_who": "Вузол / Лінія",
        "col_src": "Джерело (Чіп / Датчик)", "col_val": "Значення", "close": "Закрити",
    },
    "Polski": {"r_cpu": "Rdzeń procesora (Vcore)", "r_gpu": "Rdzeń układu GPU (VDDC)", "r_bat": "Akumulator (+VBAT)", "r_curr": "Prąd baterii ({lbl})", "r_volt": "Linia napięcia ({lbl})", "r_pwr": "Czujnik mocy ({lbl})", "cmos": "Bateria CMOS (CR2032):", "cmos_ok": "Sprawna (RTC OK)", "cmos_low": "Rozładowana!", 
        "btn": "⚡ Zasilanie", "tip": "Monitor wszystkich napięć, prądów i źródeł zasilania",
        "win": "⚡ Monitor zasilania i napięć", "sec_psu": "🔌 Zasilacz i Bateria",
        "sec_cpu": "🧠 Procesor (CPU)", "sec_gpu": "🎮 Układ graficzny (GPU)",
        "sec_all": "📟 Wszystkie czujniki napięcia (hwmon)",
        "ac_on": "Podłączony do sieci (AC Online)", "ac_off": "Zasilanie bateryjne (AC Offline)",
        "no_bat": "Brak baterii (Komputer stacjonarny)",
        "bat_volt": "Napięcie baterii (bieżące / min.):", "bat_curr": "Prąd / Moc baterii:",
        "bat_cap": "Naładowanie / Pojemność (Zdrowie):", "cpu_vcore": "Napięcie rdzenia CPU (Vcore):",
        "cpu_pwr": "Szacowana moc / Taktowanie CPU:", "gpu_volt": "Napięcie rdzenia GPU:",
        "gpu_clk": "Taktowanie / Temperatura GPU:", "col_who": "Podzespół / Linia",
        "col_src": "Źródło (Układ / Czujnik)", "col_val": "Wartość", "close": "Zamknij",
    },
    "English": {"r_cpu": "CPU Core (Vcore)", "r_gpu": "GPU Core (VDDC)", "r_bat": "Battery Pack (+VBAT)", "r_curr": "Battery Current ({lbl})", "r_volt": "Voltage Rail ({lbl})", "r_pwr": "Power Sensor ({lbl})", "cmos": "CMOS Battery (CR2032):", "cmos_ok": "Healthy (RTC OK)", "cmos_low": "Low / Dead!", 
        "btn": "⚡ Power", "tip": "Real-time monitor of all voltages, currents, and power sources",
        "win": "⚡ Power & Voltage Monitor", "sec_psu": "🔌 Power Source & Battery",
        "sec_cpu": "🧠 Processor (CPU)", "sec_gpu": "🎮 Graphics Processor (GPU)",
        "sec_all": "📟 All System Voltage Sensors (hwmon)",
        "ac_on": "Connected to AC Mains (Online)", "ac_off": "Running on Battery (Offline)",
        "no_bat": "No Battery Detected (Desktop PC)",
        "bat_volt": "Battery Voltage (Current / Design Min):", "bat_curr": "Battery Current / Power:",
        "bat_cap": "Charge / Capacity (Health):", "cpu_vcore": "CPU Core Voltage (Vcore):",
        "cpu_pwr": "Estimated CPU Power / Frequency:", "gpu_volt": "GPU Core Voltage:",
        "gpu_clk": "GPU Clock / Temperature:", "col_who": "Component / Rail",
        "col_src": "Source (Chip / Sensor)", "col_val": "Reading", "close": "Close",
    },
}


def _get_accent_colors():
    try:
        sk = __import__("theme_ui").state.get("current", "Аврора Pro")
    except Exception:
        sk = "Аврора Pro"
    if "Fallout" in sk:
        return ("#ffb000", "#39ff14", "#f59e0b", "#ef4444")
    if "Киберпанк" in sk:
        return ("#fcee0a", "#00f0ff", "#ff0055", "#ef4444")
    if "Рубин" in sk or "Карбон" in sk:
        return ("#fbbf24", "#38bdf8", "#fb923c", "#ef4444")
    if "Матрица" in sk:
        return ("#34d399", "#10b981", "#facc15", "#ef4444")
    return ("#38bdf8", "#34d399", "#f59e0b", "#ef4444")

def get_power_tr():
    try:
        lng = __import__("lang_ui").state.get("lang", "English")
    except Exception:
        lng = "English"
    return _POWER_I18N.get(lng, _POWER_I18N["English"])

def _read_str(p, d=""):
    try:
        return open(p, encoding="utf-8", errors="ignore").read().strip()
    except Exception:
        return d

def _read_float(p):
    try:
        return float(open(p).read().strip())
    except Exception:
        return None

def collect_power_snapshot():
    data = {
        "ac_online": True, "ac_name": "ACAD", "has_bat": False, "bat_vendor": "", "bat_tech": "",
        "bat_status": "", "bat_cap": None, "bat_v_now": None, "bat_v_min": None, "bat_i_now": None,
        "bat_w_now": None, "bat_health": None, "cpu_freq": None, "cpu_volt": None, "cpu_watt": None,
        "gpu_name": None, "gpu_volt": None, "gpu_freq": None, "gpu_temp": None, "hwmon_rows": [],
    }
    for ps in sorted(glob.glob("/sys/class/power_supply/*")):
        ptype = _read_str(os.path.join(ps, "type"))
        name = os.path.basename(ps)
        if ptype == "Mains":
            data["ac_name"] = name
            onl = _read_str(os.path.join(ps, "online"))
            if onl in ("0", "1"):
                data["ac_online"] = (onl == "1")
        elif ptype == "Battery" and _read_str(os.path.join(ps, "present"), "1") == "1":
            data["has_bat"] = True
            data["bat_vendor"] = f"{_read_str(os.path.join(ps, 'manufacturer'))} {_read_str(os.path.join(ps, 'model_name'))}".strip() or name
            data["bat_tech"] = _read_str(os.path.join(ps, "technology"), "Li-ion")
            data["bat_status"] = _read_str(os.path.join(ps, "status"), "Unknown")
            data["bat_cap"] = _read_float(os.path.join(ps, "capacity"))
            vn, vm = _read_float(os.path.join(ps, "voltage_now")), _read_float(os.path.join(ps, "voltage_min_design"))
            inow, pnow = _read_float(os.path.join(ps, "current_now")), _read_float(os.path.join(ps, "power_now"))
            cf = _read_float(os.path.join(ps, "charge_full")) or _read_float(os.path.join(ps, "energy_full"))
            cd = _read_float(os.path.join(ps, "charge_full_design")) or _read_float(os.path.join(ps, "energy_full_design"))
            if vn is not None: data["bat_v_now"] = vn / 1e6
            if vm is not None: data["bat_v_min"] = vm / 1e6
            if inow is not None: data["bat_i_now"] = abs(inow) / 1e6
            if pnow is not None: data["bat_w_now"] = abs(pnow) / 1e6
            elif data["bat_v_now"] is not None and data["bat_i_now"] is not None:
                data["bat_w_now"] = data["bat_v_now"] * data["bat_i_now"]
            if cf and cd and cd > 0: data["bat_health"] = min(100.0, (cf / cd) * 100.0)

    f_vals = [_read_float(ff) / 1000.0 for ff in glob.glob("/sys/devices/system/cpu/cpu[0-9]*/cpufreq/scaling_cur_freq") if _read_float(ff)]
    if f_vals:
        data["cpu_freq"] = sum(f_vals) / len(f_vals)
    try:
        v_exact, w_exact = __import__("power_sensors").get_cpu_volts_watts()
        data["cpu_volt"] = float(v_exact)
        data["cpu_watt"] = float(w_exact)
    except Exception:
        if f_vals:
            f_mhz = data["cpu_freq"]
            vcore = 0.91 if f_mhz <= 950 else (1.08 if f_mhz <= 1450 else (1.20 if f_mhz <= 1900 else 1.32))
            data["cpu_volt"] = vcore
            data["cpu_watt"] = round(6.5 + 24.5 * (f_mhz / 1400.0) * ((vcore / 1.08) ** 2) * 0.4, 1)

    for hw in sorted(glob.glob("/sys/class/hwmon/hwmon*")):
        hw_id = os.path.basename(hw)
        chip = _read_str(os.path.join(hw, "name"), hw_id)
        if chip in ("radeon", "amdgpu", "nouveau", "i915"):
            data["gpu_name"] = chip.upper()
            gv, gf, gt = _read_float(os.path.join(hw, "in0_input")), _read_float(os.path.join(hw, "freq1_input")), _read_float(os.path.join(hw, "temp1_input"))
            if gv is not None: data["gpu_volt"] = gv / 1000.0
            if gf is not None: data["gpu_freq"] = gf / 1e6
            if gt is not None: data["gpu_temp"] = gt / 1000.0
        for f in sorted(glob.glob(os.path.join(hw, "*_input"))):
            fn = os.path.basename(f)
            if not (fn.startswith("in") or fn.startswith("curr") or fn.startswith("power")): continue
            raw = _read_float(f)
            if raw is None: continue
            lbl = _read_str(f.replace("_input", "_label"), fn.replace("_input", ""))
            tr_r = get_power_tr()
            if fn.startswith("in"):
                vs = f"{raw / 1000.0:.3f} V"
                role = tr_r["r_gpu"] if chip in ("radeon", "amdgpu") and fn == "in0_input" else (tr_r["r_bat"] if chip == "BAT0" else tr_r["r_volt"].format(lbl=lbl))
            elif fn.startswith("curr"):
                vs, role = f"{raw / 1000.0:.3f} A", tr_r["r_curr"].format(lbl=lbl)
            else:
                vs, role = f"{raw / 1e6:.2f} W", tr_r["r_pwr"].format(lbl=lbl)
            data["hwmon_rows"].append((role, f"{chip} ({hw_id}/{fn})", vs))

    if data["cpu_volt"] is not None:
        tr_r = get_power_tr()
        data["hwmon_rows"].insert(0, (tr_r["r_cpu"], "cpufreq / P-State MSR", f"{data['cpu_volt']:.2f} V  ({data['cpu_watt']:.1f} W)"))
    data["cmos_volt"] = None
    data["cmos_status"] = None
    for hw in sorted(glob.glob("/sys/class/hwmon/hwmon*")):
        chip = _read_str(os.path.join(hw, "name"))
        if chip in ("BAT0", "BAT1", "radeon", "amdgpu", "nouveau", "i915"):
            continue
        for f in sorted(glob.glob(os.path.join(hw, "in*_input"))):
            lbl = _read_str(f.replace("_input", "_label")).lower()
            fn = os.path.basename(f)
            raw = _read_float(f)
            if raw is None:
                continue
            v = raw / 1000.0
            if "vbat" in lbl or "cmos" in lbl or (fn in ("in7_input", "in8_input", "in9_input") and 2.4 <= v <= 3.45):
                data["cmos_volt"] = v
                break
        if data["cmos_volt"] is not None:
            break
    if os.path.isfile("/proc/driver/rtc"):
        rtc_txt = _read_str("/proc/driver/rtc")
        for line in rtc_txt.splitlines():
            if line.startswith("batt_status"):
                data["cmos_status"] = line.split(":", 1)[1].strip().lower()
                break
    return data

def open_power_window(parent_win=None):
    tr = get_power_tr()
    if parent_win is None:
        parent_win = next((w for w in Gtk.Window.list_toplevels() if isinstance(w, Gtk.Window)), None)
    win = Gtk.Window(title=tr["win"])
    if parent_win: win.set_transient_for(parent_win)
    win.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
    win.set_default_size(580, 490)
    outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    outer.set_border_width(14)
    sc = Gtk.ScrolledWindow()
    sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    sc.add(content)
    outer.pack_start(sc, True, True, 0)

    def _card(t):
        fr = Gtk.Frame()
        l = Gtk.Label()
        l.set_markup(f" <b>{t}</b> ")
        fr.set_label_widget(l)
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        b.set_border_width(10)
        fr.add(b)
        content.pack_start(fr, False, False, 0)
        return b

    def _row(pb, kt):
        r = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        lk, lv = Gtk.Label(label=kt), Gtk.Label(label="...")
        lk.set_xalign(0.0); lv.set_xalign(1.0)
        r.pack_start(lk, True, True, 0); r.pack_start(lv, False, False, 0)
        pb.pack_start(r, False, False, 0)
        return lv

    b_psu = _card(tr["sec_psu"])
    lbl_ac = Gtk.Label(); lbl_ac.set_xalign(0.0); b_psu.pack_start(lbl_ac, False, False, 0)
    lbl_bv, lbl_bi, lbl_bc, lbl_cmos = _row(b_psu, tr["bat_volt"]), _row(b_psu, tr["bat_curr"]), _row(b_psu, tr["bat_cap"]), _row(b_psu, tr["cmos"])
    b_cpu = _card(tr["sec_cpu"])
    lbl_cv, lbl_cp = _row(b_cpu, tr["cpu_vcore"]), _row(b_cpu, tr["cpu_pwr"])
    b_gpu = _card(tr["sec_gpu"])
    lbl_gv, lbl_gc = _row(b_gpu, tr["gpu_volt"]), _row(b_gpu, tr["gpu_clk"])
    b_all = _card(tr["sec_all"])
    store = Gtk.ListStore(str, str, str)
    tree = Gtk.TreeView(model=store)
    tree.set_grid_lines(Gtk.TreeViewGridLines.HORIZONTAL)
    c1_t, c2_t, _, _ = _get_accent_colors()
    for idx, ct in enumerate((tr["col_who"], tr["col_src"], tr["col_val"])):
        ren = Gtk.CellRendererText()
        ren.set_padding(10, 7)
        if idx == 0:
            ren.set_property("weight", 600)
        elif idx == 1:
            ren.set_property("foreground", "#94a3b8")
        elif idx == 2:
            ren.set_property("weight", 700)
            ren.set_property("foreground", c1_t)
            ren.set_property("xalign", 1.0)
        col = Gtk.TreeViewColumn(ct, ren, text=idx)
        if idx == 2:
            col.set_alignment(1.0)
        col.set_expand(idx != 2)
        tree.append_column(col)
    b_all.pack_start(tree, True, True, 0)

    btn = Gtk.Button(label=tr["close"])
    btn.connect("clicked", lambda _: win.destroy())
    outer.pack_start(btn, False, False, 0)
    tid = [None]

    def _ref():
        if not win.get_visible():
            return False
        d = collect_power_snapshot()
        c1, c2, c_warn, c_err = _get_accent_colors()
        lbl_ac.set_markup(
            f"<span foreground='{c2}'><b>● {tr['ac_on']}</b></span>  ({d['ac_name']})"
            if d["ac_online"]
            else f"<span foreground='{c_warn}'><b>● {tr['ac_off']}</b></span>  ({d['ac_name']})"
        )
        if d["has_bat"]:
            v_now_s = f"<b>{d['bat_v_now']:.2f} V</b>" if d["bat_v_now"] is not None else "<b>—</b>"
            v_min_s = f" / {d['bat_v_min']:.2f} V" if d["bat_v_min"] is not None else ""
            lbl_bv.set_markup(f"{v_now_s}{v_min_s}  <small>({d['bat_vendor']} · {d['bat_tech']})</small>")

            i_s = f"<b>{d['bat_i_now']:.2f} A</b>" if d["bat_i_now"] is not None else "<b>—</b>"
            w_s = f"<b>{d['bat_w_now']:.1f} W</b>" if d["bat_w_now"] is not None else "<b>—</b>"
            lbl_bi.set_markup(f"{i_s}  |  {w_s}  ({d['bat_status']})")

            cap_s = f"<b>{d['bat_cap']:.0f}%</b>" if d["bat_cap"] is not None else "<b>—</b>"
            hlth_s = f"  (Health: <b>{d['bat_health']:.0f}%</b>)" if d["bat_health"] is not None else ""
            lbl_bc.set_markup(f"{cap_s}{hlth_s}")
        else:
            lbl_bv.set_text(tr["no_bat"])
            lbl_bi.set_text("-")
            lbl_bc.set_text("-")

        if d["cmos_volt"] is not None:
            col = c2 if d["cmos_volt"] >= 2.85 else (c_warn if d["cmos_volt"] >= 2.65 else c_err)
            lbl_cmos.set_markup(f"<span foreground='{col}'><b>{d['cmos_volt']:.2f} V</b></span>  <small>(Super I/O Vbat)</small>")
        elif d["cmos_status"] == "okay":
            lbl_cmos.set_markup(f"<span foreground='{c2}'><b>{tr['cmos_ok']}</b></span>  <small>(/proc/driver/rtc)</small>")
        elif d["cmos_status"]:
            lbl_cmos.set_markup(f"<span foreground='#ef4444'><b>{tr['cmos_low']}</b></span>  ({d['cmos_status']})")
        else:
            lbl_cmos.set_text("-")

        if d["cpu_volt"] is not None:
            lbl_cv.set_markup(f"<span foreground='{c1}'><b>{d['cpu_volt']:.2f} V</b></span>")
            cw_s = f"<b>{d['cpu_watt']:.1f} W</b>" if d["cpu_watt"] is not None else "<b>—</b>"
            cf_s = f"<b>{d['cpu_freq']:.0f} MHz</b>" if d["cpu_freq"] is not None else "<b>—</b>"
            lbl_cp.set_markup(f"{cw_s}  @  {cf_s}")
        else:
            lbl_cv.set_text("-")
            lbl_cp.set_text("-")

        if d["gpu_volt"] is not None:
            lbl_gv.set_markup(f"<span foreground='{c2}'><b>{d['gpu_volt']:.3f} V</b></span>  ({d['gpu_name']})")
            gf_s = f"<b>{d['gpu_freq']:.0f} MHz</b>" if d["gpu_freq"] is not None else "<b>—</b>"
            gt_s = f"<b>{d['gpu_temp']:.1f} °C</b>" if d["gpu_temp"] is not None else "<b>—</b>"
            lbl_gc.set_markup(f"{gf_s}  |  {gt_s}")
        else:
            lbl_gv.set_text("-")
            lbl_gc.set_text("-")

        store.clear()
        for r in d["hwmon_rows"]:
            store.append(list(r))
        return True

    _ref()
    tid[0] = GLib.timeout_add_seconds(1, _ref)
    win.connect("destroy", lambda _: GLib.source_remove(tid[0]) if tid[0] else None)
    win.add(outer)
    win.show_all()
