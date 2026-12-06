import os, time, json, multiprocessing, subprocess, datetime
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib

CFG_PRO = os.path.expanduser("~/.config/auto-cpufreq-pro-tools.json")
pro_cfg = {"app_rules": False, "alerts": True}
if os.path.exists(CFG_PRO):
    try: pro_cfg.update(json.loads(open(CFG_PRO, encoding="utf-8").read()))
    except Exception: pass

def _save_pro():
    try:
        os.makedirs(os.path.dirname(CFG_PRO), exist_ok=True)
        open(CFG_PRO, "w", encoding="utf-8").write(json.dumps(pro_cfg))
    except Exception: pass

def _notify(title, body):
    if not pro_cfg.get("alerts", True): return
    try: subprocess.Popen(["notify-send", "-a", "auto-cpufreq mod by VanSerhii", "-i", "/usr/share/pixmaps/auto-cpufreq-full.png", title, body])
    except Exception: pass

def _ask_confirm(title_key, body_key):
    import lang_ui
    tr = lang_ui._map_text
    parent_win = next((w for w in Gtk.Window.list_toplevels() if isinstance(w, Gtk.Window)), None)
    dlg = Gtk.MessageDialog(transient_for=parent_win, flags=Gtk.DialogFlags.MODAL, message_type=Gtk.MessageType.WARNING, buttons=Gtk.ButtonsType.NONE, text=tr(title_key))
    dlg.format_secondary_text(tr(body_key))
    dlg.add_button(tr("Cancel"), Gtk.ResponseType.CANCEL)
    btn_ok = dlg.add_button(tr("Confirm Enable"), Gtk.ResponseType.OK)
    btn_ok.get_style_context().add_class("suggested-action")
    resp = dlg.run()
    dlg.destroy()
    return resp == Gtk.ResponseType.OK

_stress_procs = []
_stress_state = {"running": False, "left": 0, "limit": 88, "btn": None, "hud": None, "lbl_big": None, "lbl_sub": None}

def _stop_stress_test(reason=""):
    global _stress_procs
    for proc in _stress_procs:
        try:
            proc.terminate()
            proc.kill()
        except Exception:
            pass
    _stress_procs = []
    _stress_state["running"] = False
    _stress_state["left"] = 0
    if _stress_state["hud"] is not None:
        try:
            _stress_state["hud"].destroy()
        except Exception:
            pass
        _stress_state["hud"] = None
    if reason:
        _notify("auto-cpufreq mod by VanSerhii", reason)

def _ask_stress_params():
    import lang_ui
    tr = lang_ui._map_text
    cur_lang = lang_ui.state.get("lang", "English")

    lbl_t_map = {
        "Русский": "Порог авто-остановки (°C):",
        "Українська": "Поріг автозупинки (°C):",
        "Polski": "Próg auto-stop (°C):",
        "Deutsch": "Auto-Stopp-Limit (°C):",
    }
    lbl_d_map = {
        "Русский": "Длительность теста:",
        "Українська": "Тривалість тесту:",
        "Polski": "Czas trwania testu:",
        "Deutsch": "Testdauer:",
    }
    dur_opts = {
        "Русский": [("30", "30 секунд (Быстрый)"), ("60", "1 минута (Стандарт)"), ("180", "3 минуты (Охлаждение)"), ("300", "5 минут (Полный)")],
        "Українська": [("30", "30 секунд (Швидкий)"), ("60", "1 хвилина (Стандарт)"), ("180", "3 хвилини (Охолодження)"), ("300", "5 хвилин (Повний)")],
    }.get(cur_lang, [("30", "30 sec (Quick)"), ("60", "1 min (Standard)"), ("180", "3 min (Thermal)"), ("300", "5 min (Full Load)")])

    parent_win = next((w for w in Gtk.Window.list_toplevels() if isinstance(w, Gtk.Window)), None)
    dlg = Gtk.MessageDialog(
        transient_for=parent_win,
        flags=Gtk.DialogFlags.MODAL,
        message_type=Gtk.MessageType.WARNING,
        buttons=Gtk.ButtonsType.NONE,
        text=tr("CPU Stress Test (30s)")
    )
    dlg.format_secondary_text(tr("Stress Test Body"))

    box = dlg.get_content_area()
    grid = Gtk.Grid(column_spacing=12, row_spacing=8)
    grid.set_margin_start(18); grid.set_margin_end(18); grid.set_margin_top(6); grid.set_margin_bottom(6)

    # 1. Выбор длительности
    cb_dur = Gtk.ComboBoxText()
    saved_dur = str(int(pro_cfg.get("stress_dur", 60)))
    for val, text in dur_opts:
        cb_dur.append(val, text)
    cb_dur.set_active_id(saved_dur if saved_dur in ("30", "60", "180", "300") else "60")

    # 2. Выбор температуры
    cb_temp = Gtk.ComboBoxText()
    saved_lim = str(int(pro_cfg.get("stress_limit", 88)))
    for val, text in [("80", "80 °C (Safe)"), ("88", "88 °C (Standard)"), ("95", "95 °C (Alder Lake / Ryzen)"), ("100", "100 °C (Max / TjMax)")]:
        cb_temp.append(val, text)
    cb_temp.set_active_id(saved_lim if saved_lim in ("80", "88", "95", "100") else "88")

    grid.attach(Gtk.Label(label=lbl_d_map.get(cur_lang, "Test Duration:"), xalign=0.0), 0, 0, 1, 1)
    grid.attach(cb_dur, 1, 0, 1, 1)
    grid.attach(Gtk.Label(label=lbl_t_map.get(cur_lang, "Auto-Stop Limit (°C):"), xalign=0.0), 0, 1, 1, 1)
    grid.attach(cb_temp, 1, 1, 1, 1)
    box.pack_end(grid, False, False, 0)

    hint_map = {
        "Русский": "💡 Пояснение: для систем с базовым охлаждением выбирайте 80–88 °C и 1 мин. Для современных производительных ПК и ноутбуков (Intel Core Alder/Raptor Lake, AMD Ryzen) нормальная температура под нагрузкой — 90–95 °C (тест 3–5 мин).",
        "Українська": "💡 Пояснення: для систем із базовим охолодженням обирайте 80–88 °C та 1 хв. Для сучасних продуктивних ПК та ноутбуків (Intel Core Alder/Raptor Lake, AMD Ryzen) нормальна температура — 90–95 °C (тест 3–5 хв).",
    }
    hint_lbl = Gtk.Label()
    hint_lbl.set_markup(f"<span size='small' foreground='#94a3b8'>{hint_map.get(cur_lang, '💡 Tip: Choose 80–88 °C &amp; 1 min for standard cooling systems, or 95 °C &amp; 3–5 min for modern desktop &amp; laptop CPUs (Intel Alder/Raptor Lake, AMD Ryzen).')}</span>")
    hint_lbl.set_line_wrap(True)
    hint_lbl.set_max_width_chars(50)
    hint_lbl.set_xalign(0.0)
    hint_lbl.set_margin_start(18); hint_lbl.set_margin_end(18); hint_lbl.set_margin_bottom(6)
    box.pack_end(hint_lbl, False, False, 0)
    grid.show_all()
    hint_lbl.show_all()

    dlg.add_button(tr("Cancel"), Gtk.ResponseType.CANCEL)
    btn_ok = dlg.add_button(tr("Confirm Enable"), Gtk.ResponseType.OK)
    btn_ok.get_style_context().add_class("suggested-action")
    resp = dlg.run()
    chosen_dur = int(cb_dur.get_active_id() or 60)
    chosen_lim = int(cb_temp.get_active_id() or 88)
    dlg.destroy()
    if resp == Gtk.ResponseType.OK:
        pro_cfg["stress_dur"] = chosen_dur
        pro_cfg["stress_limit"] = chosen_lim
        _save_pro()
        return chosen_dur, chosen_lim
    return None, None

def _fmt_sec(sec):
    return f"{sec // 60}:{sec % 60:02d}" if sec >= 60 else f"{sec} s"

def _show_stress_hud(cores, dur, lim):
    import lang_ui
    tr = lang_ui._map_text
    parent_win = next((w for w in Gtk.Window.list_toplevels() if isinstance(w, Gtk.Window)), None)
    hud = Gtk.Window(title=tr("CPU Stress Test (30s)"))
    if parent_win:
        hud.set_transient_for(parent_win)
    hud.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
    hud.set_default_size(350, 195)
    hud.set_resizable(False)
    hud.set_keep_above(True)

    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    box.set_margin_top(16); box.set_margin_bottom(16); box.set_margin_start(20); box.set_margin_end(20)

    lbl_top = Gtk.Label()
    lbl_top.set_markup(f"<span size='large' weight='bold' foreground='#fb923c'>{tr('CPU Stress Test (30s)')}</span>")
    box.pack_start(lbl_top, False, False, 0)

    lbl_big = Gtk.Label()
    lbl_big.set_markup(f"<span size='38000' weight='bold' foreground='#38bdf8'>{_fmt_sec(dur)}</span>")
    box.pack_start(lbl_big, True, True, 0)

    lbl_sub = Gtk.Label()
    lbl_sub.set_markup(f"<span foreground='#94a3b8'>{cores} threads · Auto-stop ≥ {lim} °C</span>")
    box.pack_start(lbl_sub, False, False, 0)

    btn_stop = Gtk.Button(label=tr("Stop Stress Test"))
    btn_stop.connect("clicked", lambda _: _stop_stress_test("⏹ Тест нагрузки ЦП остановлен"))
    box.pack_start(btn_stop, False, False, 0)

    hud.connect("delete-event", lambda *a: (_stop_stress_test("⏹ Тест нагрузки ЦП остановлен"), False)[1])
    hud.add(box)
    hud.show_all()
    _stress_state["hud"] = hud
    _stress_state["lbl_big"] = lbl_big
    _stress_state["lbl_sub"] = lbl_sub

def _start_stress_test():
    global _stress_procs
    if _stress_state["running"]:
        _stop_stress_test("⏹ Тест нагрузки ЦП остановлен")
        return
    dur, lim = _ask_stress_params()
    if dur is None:
        return

    cores = max(1, multiprocessing.cpu_count())
    _stress_procs = []
    worker_code = "import os; os.nice(10); x=1.0001\nwhile True: x=(x*1.000001)%997.0"
    for _ in range(cores):
        proc = subprocess.Popen(["/usr/bin/python3", "-c", worker_code], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        _stress_procs.append(proc)

    _stress_state["running"] = True
    _stress_state["left"] = dur
    _stress_state["limit"] = lim
    _show_stress_hud(cores, dur, lim)
    _notify("auto-cpufreq mod by VanSerhii", f"🔥 CPU Stress Test ({cores} threads, {_fmt_sec(dur)}, limit {lim}°C)")

    def _countdown():
        if not _stress_state["running"]:
            return False
        temp_now, mhz_now = 0, 0
        lim_now = _stress_state["limit"]
        try:
            if os.path.exists("/dev/shm/auto-cpufreq-live.txt"):
                parts = open("/dev/shm/auto-cpufreq-live.txt").read().strip().split("|")
                if len(parts) >= 5:
                    mhz_now = int(float(parts[3]))
                    temp_now = int(float(parts[4]))
                    if temp_now >= lim_now:
                        _stop_stress_test(f"⚠️ Auto-Stop: CPU reached {temp_now}°C (limit {lim_now}°C)!")
                        return False
        except Exception:
            pass

        _stress_state["left"] -= 1
        left = _stress_state["left"]
        if _stress_state["lbl_big"]:
            _sk_hud = __import__("theme_ui").state.get("current", "")
            _base_c = "#39ff14" if "Fallout" in _sk_hud else ("#ef4444" if "Рубин" in _sk_hud else ("#fcee0a" if "Киберпанк" in _sk_hud else "#38bdf8"))
            col = "#f87171" if left <= 5 else ("#fbbf24" if left <= 15 else _base_c)
            _stress_state["lbl_big"].set_markup(f"<span size='38000' weight='bold' foreground='{col}'>{_fmt_sec(left)}</span>")
        if _stress_state["lbl_sub"] and temp_now > 0:
            _stress_state["lbl_sub"].set_markup(f"<span foreground='#e2e8f0' weight='bold'>{mhz_now} MHz  ·  {temp_now}°C / {lim_now}°C</span>")

        if left <= 0:
            _stop_stress_test("✅ CPU Stress Test completed safely")
            return False
        return True

    GLib.timeout_add_seconds(1, _countdown)

_RICH_REPORT_TR = {
    "Русский": {"title": "ОТЧЁТ О СОСТОЯНИИ И ТЕЛЕМЕТРИИ ПРОЦЕССОРА (auto-cpufreq mod by VanSerhii)", "s1": "[ 1. ОБЩАЯ ИНФОРМАЦИЯ ]", "ts": "Дата и время создания:", "mode": "Активный профиль ЦП:", "skin": "Активный скин:", "s2": "[ 2. ПАСПОРТ ПРОЦЕССОРА ]", "cpu": "Модель процессора:", "cores": "Количество ядер / потоков:", "limits": "Диапазон частот (Мин / Макс):", "cache": "Кэш-память:", "s3": "[ 3. ТЕКУЩИЕ ПОКАЗАТЕЛИ ДАТЧИКОВ ]", "cur_f": "Текущая частота:", "volt": "Напряжение ядра:", "watt": "Энергопотребление:", "temp": "Температура ЦП:", "turbo": "Состояние Turbo Boost:", "on": "Включён", "off": "Отключён", "la": "Средняя загрузка системы:", "s4": "[ 4. СТАТИСТИКА ЗА ВРЕМЯ НАБЛЮДЕНИЯ (МИН / СРЕДН / МАКС) ]", "st_f": "Частота (МГц):", "st_t": "Температура (°C):", "st_w": "Мощность (Вт):", "samples": "Количество замеров:"},
    "English": {"title": "CPU HARDWARE & TELEMETRY REPORT (auto-cpufreq mod by VanSerhii)", "s1": "[ 1. GENERAL SUMMARY ]", "ts": "Generated at:", "mode": "Active CPU Profile:", "skin": "Active Skin:", "s2": "[ 2. PROCESSOR SPECIFICATIONS ]", "cpu": "Processor Model:", "cores": "Logical Threads:", "limits": "Frequency Range (Min / Max):", "cache": "Cache Size:", "s3": "[ 3. LIVE SENSOR READINGS ]", "cur_f": "Current Frequency:", "volt": "Core Voltage:", "watt": "Package Power:", "temp": "CPU Temperature:", "turbo": "Turbo Boost Status:", "on": "Enabled", "off": "Disabled", "la": "System Load Average:", "s4": "[ 4. SESSION TELEMETRY SUMMARY (MIN / AVG / MAX) ]", "st_f": "Frequency (MHz):", "st_t": "Temperature (°C):", "st_w": "Power Draw (W):", "samples": "Samples Recorded:"}
}

def _export_report():
    import lang_ui
    tr = lang_ui._map_text
    rd = _RICH_REPORT_TR.get(lang_ui.state.get("lang", "English"), _RICH_REPORT_TR["English"])
    desk = ""
    try: desk = subprocess.check_output(["xdg-user-dir", "DOCUMENTS"], text=True).strip()
    except Exception: pass
    if not desk or desk == os.path.expanduser("~"):
        for cand in ("~/Документы", "~/Documents"):
            cp = os.path.expanduser(cand)
            if os.path.isdir(cp): desk = cp; break
    if not desk: desk = os.path.expanduser("~/Documents")
    os.makedirs(desk, exist_ok=True)
    out_path = os.path.join(desk, f"auto-cpufreq-report_{datetime.datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.txt")

    cpu_model, cur_mhz, cache_sz = "Unknown CPU", 0.0, "N/A"
    try:
        for line in open("/proc/cpuinfo", encoding="utf-8", errors="ignore"):
            if line.startswith("model name") and cpu_model == "Unknown CPU": cpu_model = line.split(":", 1)[1].strip()
            elif line.startswith("cpu MHz") and cur_mhz == 0.0: cur_mhz = float(line.split(":", 1)[1].strip())
            elif line.startswith("cache size") and cache_sz == "N/A": cache_sz = line.split(":", 1)[1].strip()
    except Exception: pass

    min_f, max_f = 800, 2300
    try:
        min_f = int(open("/sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_min_freq").read().strip()) // 1000
        max_f = int(open("/sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_max_freq").read().strip()) // 1000
    except Exception: pass

    turbo_on = False
    try:
        if os.path.exists("/sys/devices/system/cpu/cpufreq/boost"): turbo_on = open("/sys/devices/system/cpu/cpufreq/boost").read().strip() == "1"
        elif os.path.exists("/sys/devices/system/cpu/intel_pstate/no_turbo"): turbo_on = open("/sys/devices/system/cpu/intel_pstate/no_turbo").read().strip() == "0"
    except Exception: pass

    mode_str = open("/var/tmp/amd-freq-mode.txt").read().strip() if os.path.exists("/var/tmp/amd-freq-mode.txt") else "default"
    skin_str = __import__("theme_ui").state.get("current", "Аврора Pro")
    la_str = open("/proc/loadavg").read().split()[:3] if os.path.exists("/proc/loadavg") else ["0.00"]

    v_now, w_now, t_now = 1.08, 12.0, 45
    try:
        if os.path.exists("/dev/shm/auto-cpufreq-live.txt"):
            parts = open("/dev/shm/auto-cpufreq-live.txt").read().strip().split("|")
            if len(parts) >= 5: v_now, w_now, t_now = float(parts[1]), float(parts[2]), int(float(parts[4]))
    except Exception: pass

    lc = __import__("live_chart_ui")
    f_list, t_list, w_list = list(lc.hist_mhz) or [cur_mhz], list(lc.hist_temp) or [float(t_now)], list(lc.hist_watts) or [w_now]
    _stats = lambda a: f"{min(a):.1f}  /  {sum(a)/len(a):.1f}  /  {max(a):.1f}"
    sep = "=" * 68
    lines = [
        sep, f"  {rd['title']}", sep, "", rd["s1"],
        f"  • {rd['ts']:<28} {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"  • {rd['mode']:<28} {mode_str}", f"  • {rd['skin']:<28} {skin_str}", "", rd["s2"],
        f"  • {rd['cpu']:<28} {cpu_model}", f"  • {rd['cores']:<28} {multiprocessing.cpu_count()}",
        f"  • {rd['limits']:<28} {min_f} MHz — {max_f} MHz", f"  • {rd['cache']:<28} {cache_sz}", "", rd["s3"],
        f"  • {rd['cur_f']:<28} {cur_mhz:.0f} MHz ({cur_mhz/1000.0:.2f} GHz)",
        f"  • {rd['volt']:<28} {v_now:.2f} V", f"  • {rd['watt']:<28} {w_now:.1f} W", f"  • {rd['temp']:<28} {t_now} °C",
        f"  • {rd['turbo']:<28} {rd['on'] if turbo_on else rd['off']}", f"  • {rd['la']:<28} {' '.join(la_str)}", "", rd["s4"],
        f"  • {rd['samples']:<28} {len(f_list)}", f"  • {rd['st_f']:<28} {_stats(f_list)}",
        f"  • {rd['st_t']:<28} {_stats(t_list)}", f"  • {rd['st_w']:<28} {_stats(w_list)}", sep
    ]
    open(out_path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    _notify("auto-cpufreq mod by VanSerhii", f"{tr('Report Saved')} {out_path}")

_TARGET_APPS = ("steam", "gamescope", "lutris", "heroic", "wine", "blender", "obs", "ffmpeg", "handbrake", "kdenlive")
_app_boost_active = False
_last_alert_ts = 0

def _bg_pro_monitor():
    global _app_boost_active, _last_alert_ts
    try:
        if os.path.exists("/dev/shm/auto-cpufreq-live.txt"):
            parts = open("/dev/shm/auto-cpufreq-live.txt").read().strip().split("|")
            if len(parts) >= 5 and float(parts[4]) >= 82.0 and (time.time() - _last_alert_ts) > 60:
                _last_alert_ts = time.time()
                _notify("⚠️ Thermal Guard Alert", f"CPU Temperature: {int(float(parts[4]))}°C")
    except Exception: pass

    if pro_cfg.get("app_rules", False):
        found = False
        try:
            for pid in os.listdir("/proc"):
                if pid.isdigit() and os.path.exists(f"/proc/{pid}/comm"):
                    nm = open(f"/proc/{pid}/comm", errors="ignore").read().strip().lower()
                    if any(t in nm for t in _TARGET_APPS): found = True; break
        except Exception: pass
        if found and not _app_boost_active:
            _app_boost_active = True
            subprocess.Popen(["sudo", "/usr/local/bin/set-amd-freq", "performance"])
            _notify("🎮 App Rules Auto-Turbo", "Game / Render detected -> Performance mode ON")
        elif not found and _app_boost_active:
            _app_boost_active = False
            subprocess.Popen(["sudo", "/usr/local/bin/set-amd-freq", "default"])
    return True

_app_reentry = False
def _on_toggle_app_rules(chk):
    global _app_reentry
    if _app_reentry: return
    act = chk.get_active()
    if act and not _ask_confirm("App Rules Title", "App Rules Body"):
        _app_reentry = True; chk.set_active(False); _app_reentry = False
        return
    pro_cfg["app_rules"] = act
    _save_pro()

def _inject_pro_items():
    import lang_ui
    tr = lang_ui._map_text
    for win in Gtk.Window.list_toplevels():
        st = [win]
        while st:
            w = st.pop()
            menus = [w.get_popup()] if (isinstance(w, Gtk.MenuButton) and w.get_popup()) else ([w] if isinstance(w, Gtk.Menu) else [])
            for m in menus:
                texts = [i.get_label() or "" for i in m.get_children() if hasattr(i, "get_label")]
                if not any(x in t for t in texts for x in ("Интервал", "Інтервал", "Refresh", "Interwał", "Aktualisierungs", "Intervalle", "Intervalo", "Intervallo", "刷新", "更新間隔", "программе", "програму", "About", "O programie", "Über", "À propos", "Acerca", "Sobre", "Informazioni", "关于", "について")): continue
                if not getattr(m, "_export_ok", False):
                    m._export_ok = True
                    mi_exp = Gtk.MenuItem(label=tr("Export Telemetry Report"))
                    mi_exp.connect("activate", lambda _: _export_report())
                    m.insert(mi_exp, 5); mi_exp.show_all()

                for item in m.get_children():
                    lbl = item.get_label() or ""
                    if lbl.startswith("🧪 ") and item.get_submenu():
                        sub = item.get_submenu()
                        if not getattr(sub, "_pro_sub_ok", False):
                            sub._pro_sub_ok = True
                            sub.append(Gtk.SeparatorMenuItem())
                            chk_app = Gtk.CheckMenuItem(label=tr("App Rules Auto-Turbo"))
                            chk_app.set_active(bool(pro_cfg.get("app_rules", False)))
                            chk_app.connect("toggled", _on_toggle_app_rules)
                            sub.append(chk_app)
                            chk_al = Gtk.CheckMenuItem(label=tr("Thermal Desktop Alerts"))
                            chk_al.set_active(bool(pro_cfg.get("alerts", True)))
                            chk_al.connect("toggled", lambda b: (pro_cfg.update({"alerts": b.get_active()}), _save_pro()))
                            sub.append(chk_al)
                            sub.append(Gtk.SeparatorMenuItem())
                            mi_st = Gtk.MenuItem(label=tr("CPU Stress Test (30s)"))
                            mi_st.connect("activate", lambda _: _start_stress_test())
                            _stress_state["btn"] = mi_st
                            sub.append(mi_st); sub.show_all()

                        if _stress_state["btn"]:
                            _stress_state["btn"].set_label(f"{tr('Stop Stress Test')} ({_stress_state['left']}s)" if _stress_state["running"] else tr("CPU Stress Test (30s)"))
            if hasattr(w, "get_children"): st.extend(w.get_children())
    return True

GLib.timeout_add(600, _inject_pro_items)
GLib.timeout_add_seconds(3, _bg_pro_monitor)

_DEFAULT_APPS_LIST = ["steam", "gamescope", "lutris", "heroic", "wine", "blender", "obs", "ffmpeg", "handbrake", "kdenlive"]
if "custom_apps" not in pro_cfg:
    pro_cfg["custom_apps"] = list(_DEFAULT_APPS_LIST)

def _open_apps_editor():
    import lang_ui
    tr = lang_ui._map_text
    cur_lang = lang_ui.state.get("lang", "English")
    hint_txt = _EDIT_HINTS.get(cur_lang, _EDIT_HINTS["English"])

    parent_win = next((w for w in Gtk.Window.list_toplevels() if isinstance(w, Gtk.Window)), None)
    win = Gtk.Window(title=tr("Edit App Rules List"))
    if parent_win:
        win.set_transient_for(parent_win)
    win.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
    win.set_default_size(460, 230)

    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    box.set_margin_top(14); box.set_margin_bottom(14); box.set_margin_start(16); box.set_margin_end(16)

    lbl = Gtk.Label(label=hint_txt)
    lbl.set_line_wrap(True)
    lbl.set_xalign(0.0)
    box.pack_start(lbl, False, False, 0)

    entry = Gtk.Entry()
    entry.set_text(", ".join(pro_cfg.get("custom_apps", _DEFAULT_APPS_LIST)))
    box.pack_start(entry, False, False, 4)

    btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    btn_cancel = Gtk.Button(label=tr("Cancel"))
    btn_cancel.connect("clicked", lambda _: win.destroy())
    btn_save = Gtk.Button(label=tr("Save List"))
    btn_save.get_style_context().add_class("suggested-action")

    def _on_save(_):
        raw = [x.strip().lower() for x in entry.get_text().split(",") if x.strip()]
        pro_cfg["custom_apps"] = raw if raw else list(_DEFAULT_APPS_LIST)
        _save_pro()
        win.destroy()

    btn_save.connect("clicked", _on_save)
    btn_row.pack_end(btn_save, False, False, 0)
    btn_row.pack_end(btn_cancel, False, False, 0)
    box.pack_end(btn_row, False, False, 0)

    win.add(box)
    win.show_all()

_EDIT_HINTS = {
    "Русский": "Укажите имена процессов через запятую (например: steam, blender, obs, rpcs3).\nПри запуске любой из этих программ процессор автоматически перейдёт в режим Производительность, а после её закрытия — вернётся в обычный режим.",
    "Українська": "Вкажіть імена процесів через кому (наприклад: steam, blender, obs, rpcs3).\nПід час запуску будь-якої з цих програм процесор автоматично перейде в режим Продуктивність, а після закриття — повернеться у звичайний режим.",
    "English": "Enter process names separated by commas (e.g. steam, blender, obs, rpcs3).\nWhen any of these apps runs, the CPU automatically switches to Performance mode and restores normal mode upon exit."
}

def _reset_all_ui_settings():
    import lang_ui
    tr = lang_ui._map_text
    cur_lang = lang_ui.state.get("lang", "English")
    body = _RESET_BODIES.get(cur_lang, _RESET_BODIES["English"])

    parent_win = next((w for w in Gtk.Window.list_toplevels() if isinstance(w, Gtk.Window)), None)
    dlg = Gtk.MessageDialog(transient_for=parent_win, flags=Gtk.DialogFlags.MODAL, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE, text=tr("Reset UI Settings"))
    dlg.format_secondary_text(body)
    dlg.add_button(tr("Cancel"), Gtk.ResponseType.CANCEL)
    btn_ok = dlg.add_button(tr("Confirm Enable"), Gtk.ResponseType.OK)
    resp = dlg.run()
    dlg.destroy()
    if resp != Gtk.ResponseType.OK:
        return

    for f in (
        os.path.expanduser("~/.config/auto-cpufreq-full-skin.txt"),
        os.path.expanduser("~/.config/auto-cpufreq-panel-items.json"),
        os.path.expanduser("~/.config/auto-cpufreq-pro-tools.json"),
        "/var/tmp/auto-cpufreq-exp-cfg.json",
    ):
        try:
            if os.path.exists(f):
                os.remove(f)
        except Exception:
            pass

    try:
        subprocess.Popen(["sudo", "/usr/local/bin/set-amd-freq", "default"])
    except Exception:
        pass
    try:
        __import__("theme_ui").apply_theme("Аврора Pro", save=True)
    except Exception:
        pass
    _notify("auto-cpufreq mod by VanSerhii", "✅ Настройки интерфейса сброшены / Interface settings reset")

_RESET_BODIES = {
    "Русский": "Будут восстановлены заводские настройки оформления и виджета:\n• Скин: Аврора Pro\n• Верхний виджет: включён (GHz + °C + мини-графики, по центру)\n• Экспериментальные функции: отключены (безопасный режим)\n\nПродолжить сброс?",
    "Українська": "Будуть відновлені заводські налаштування оформлення та віджета:\n• Скін: Аврора Pro\n• Верхній віджет: увімкнено (GHz + °C + міні-графіки, по центру)\n• Експериментальні функції: вимкнено (безпечний режим)\n\nПродовжити скидання?",
    "English": "Default appearance and widget settings will be restored:\n• Skin: Aurora Pro\n• Top Bar Widget: Enabled (GHz + °C + mini-charts, centered)\n• Experimental features: Disabled (safe mode)\n\nProceed with reset?"
}

# Обновляем фоновый монитор App Rules, чтобы использовал пользовательский список custom_apps
def _bg_pro_monitor():
    global _app_boost_active, _last_alert_ts
    try:
        if os.path.exists("/dev/shm/auto-cpufreq-live.txt"):
            parts = open("/dev/shm/auto-cpufreq-live.txt").read().strip().split("|")
            if len(parts) >= 5 and float(parts[4]) >= 82.0 and (time.time() - _last_alert_ts) > 60:
                _last_alert_ts = time.time()
                _notify("⚠️ Thermal Guard Alert", f"CPU Temperature: {int(float(parts[4]))}°C")
    except Exception:
        pass

    if pro_cfg.get("app_rules", False):
        targets = tuple(pro_cfg.get("custom_apps", _DEFAULT_APPS_LIST))
        found = False
        try:
            for pid in os.listdir("/proc"):
                if pid.isdigit() and os.path.exists(f"/proc/{pid}/comm"):
                    nm = open(f"/proc/{pid}/comm", errors="ignore").read().strip().lower()
                    if any(t in nm for t in targets):
                        found = True
                        break
        except Exception:
            pass
        if found and not _app_boost_active:
            _app_boost_active = True
            subprocess.Popen(["sudo", "/usr/local/bin/set-amd-freq", "performance"])
            _notify("🎮 App Rules Auto-Turbo", "Target app detected -> Performance mode ON")
        elif not found and _app_boost_active:
            _app_boost_active = False
            subprocess.Popen(["sudo", "/usr/local/bin/set-amd-freq", "default"])
    return True

# Добавляем кнопку редактора списка в подменю Экспериментальных настроек и кнопку Сброса в главное меню ☰
_prev_inject_pro = _inject_pro_items
def _inject_pro_items():
    _prev_inject_pro()
    import lang_ui
    tr = lang_ui._map_text
    for win in Gtk.Window.list_toplevels():
        st = [win]
        while st:
            w = st.pop()
            menus = [w.get_popup()] if (isinstance(w, Gtk.MenuButton) and w.get_popup()) else ([w] if isinstance(w, Gtk.Menu) else [])
            for m in menus:
                texts = [i.get_label() or "" for i in m.get_children() if hasattr(i, "get_label")]
                if not any(x in t for t in texts for x in ("Интервал", "Інтервал", "Refresh", "программе", "програму", "About")):
                    continue
                if not getattr(m, "_reset_btn_ok", False):
                    m._reset_btn_ok = True
                    mi_rst = Gtk.MenuItem(label=tr("Reset UI Settings"))
                    mi_rst.connect("activate", lambda _: _reset_all_ui_settings())
                    m.insert(mi_rst, max(0, len(m.get_children()) - 1))
                    mi_rst.show_all()

                for item in m.get_children():
                    lbl = item.get_label() or ""
                    if lbl.startswith("🧪 ") and item.get_submenu():
                        sub = item.get_submenu()
                        if not getattr(sub, "_edit_apps_ok", False):
                            sub._edit_apps_ok = True
                            mi_ed = Gtk.MenuItem(label=tr("Edit App Rules List"))
                            mi_ed.connect("activate", lambda _: _open_apps_editor())
                            sub.insert(mi_ed, 3)
                            mi_ed.show_all()
            if hasattr(w, "get_children"):
                st.extend(w.get_children())
    return True

def _inject_edit_and_reset_only():
    import lang_ui
    tr = lang_ui._map_text
    for win in Gtk.Window.list_toplevels():
        st = [win]
        while st:
            w = st.pop()
            menus = [w.get_popup()] if (isinstance(w, Gtk.MenuButton) and w.get_popup()) else ([w] if isinstance(w, Gtk.Menu) else [])
            for m in menus:
                texts = [i.get_label() or "" for i in m.get_children() if hasattr(i, "get_label")]
                if not any(x in t for t in texts for x in ("Интервал", "Інтервал", "Refresh", "Interwał", "Aktualisierungs", "Intervalle", "Intervalo", "Intervallo", "刷新", "更新間隔", "программе", "програму", "About")):
                    continue
                if not getattr(m, "_reset_btn_v2", False):
                    m._reset_btn_v2 = True
                    mi_rst = Gtk.MenuItem(label=tr("Reset UI Settings"))
                    mi_rst.connect("activate", lambda _: _reset_all_ui_settings())
                    m.insert(mi_rst, max(0, len(m.get_children()) - 1))
                    mi_rst.show_all()

                for item in m.get_children():
                    lbl = item.get_label() or ""
                    if lbl.startswith("🧪 ") and item.get_submenu():
                        sub = item.get_submenu()
                        if not getattr(sub, "_edit_apps_v2", False):
                            sub._edit_apps_v2 = True
                            mi_ed = Gtk.MenuItem(label=tr("Edit App Rules List"))
                            mi_ed.connect("activate", lambda _: _open_apps_editor())
                            sub.insert(mi_ed, 3)
                            mi_ed.show_all()
            if hasattr(w, "get_children"):
                st.extend(w.get_children())
    return True

GLib.timeout_add(700, _inject_edit_and_reset_only)

def _fmt_sec(sec):
    if sec >= 3600:
        return f"{sec // 3600}:{(sec % 3600) // 60:02d}:{sec % 60:02d}"
    return f"{sec // 60}:{sec % 60:02d}" if sec >= 60 else f"{sec} s"

def _fmt_mins_label(m, cur_lang):
    hh_mm = f"{m // 60}:{m % 60:02d}"
    if cur_lang == "Русский": return f"{m} мин ({hh_mm})"
    if cur_lang == "Українська": return f"{m} хв ({hh_mm})"
    return f"{m} min ({hh_mm})"

def _ask_stress_params():
    import lang_ui
    tr, cur_lang = lang_ui._map_text, lang_ui.state.get("lang", "English")
    lbl_t = {"Русский": "Порог авто-остановки (°C):", "Українська": "Поріг автозупинки (°C):"}.get(cur_lang, "Auto-Stop Limit (°C):")
    lbl_d = {"Русский": "Режим длительности:", "Українська": "Режим тривалості:"}.get(cur_lang, "Duration Mode:")
    lbl_s = {"Русский": "Вручную (1 мин – 2:00):", "Українська": "Вручну (1 хв – 2:00):"}.get(cur_lang, "Custom (1 min – 2:00):")
    dur_opts = {
        "Русский": [("30", "30 секунд (Быстрый)"), ("60", "1 минута (Стандарт)"), ("180", "3 минуты (Охлаждение)"), ("300", "5 минут (Углублённый)"), ("custom", "🎛️ Вручную (ползунок до 2:00)")],
        "Українська": [("30", "30 секунд (Швидкий)"), ("60", "1 хвилина (Стандарт)"), ("180", "3 хвилини (Охолодження)"), ("300", "5 хвилин (Поглиблений)"), ("custom", "🎛️ Вручну (повзунок до 2:00)")],
    }.get(cur_lang, [("30", "30 sec (Quick)"), ("60", "1 min (Standard)"), ("180", "3 min (Thermal)"), ("300", "5 min (Extended)"), ("custom", "🎛️ Custom (slider up to 2:00)")])

    parent_win = next((w for w in Gtk.Window.list_toplevels() if isinstance(w, Gtk.Window)), None)
    dlg = Gtk.MessageDialog(transient_for=parent_win, flags=Gtk.DialogFlags.MODAL, message_type=Gtk.MessageType.WARNING, buttons=Gtk.ButtonsType.NONE, text=tr("CPU Stress Test (30s)"))
    dlg.format_secondary_text(tr("Stress Test Body"))
    box = dlg.get_content_area()
    grid = Gtk.Grid(column_spacing=12, row_spacing=8)
    grid.set_margin_start(18); grid.set_margin_end(18); grid.set_margin_top(6); grid.set_margin_bottom(6)

    cb_dur = Gtk.ComboBoxText()
    for val, text in dur_opts: cb_dur.append(val, text)
    saved_mode = str(pro_cfg.get("stress_mode", "60"))
    cb_dur.set_active_id(saved_mode if saved_mode in ("30", "60", "180", "300", "custom") else "60")

    saved_mins = max(1, min(120, int(pro_cfg.get("stress_custom_mins", 15))))
    scale = Gtk.Scale(orientation=Gtk.Orientation.HORIZONTAL, adjustment=Gtk.Adjustment(value=saved_mins, lower=1, upper=120, step_increment=1, page_increment=5, page_size=0))
    scale.set_digits(0); scale.set_draw_value(False); scale.set_hexpand(True)
    lbl_val = Gtk.Label(label=_fmt_mins_label(saved_mins, cur_lang), width_chars=14, xalign=1.0)
    s_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    s_box.pack_start(scale, True, True, 0); s_box.pack_end(lbl_val, False, False, 0)
    lbl_st = Gtk.Label(label=lbl_s, xalign=0.0)

    def _sync(*_):
        lbl_val.set_text(_fmt_mins_label(int(scale.get_value()), cur_lang))
        is_c = (cb_dur.get_active_id() == "custom")
        scale.set_sensitive(is_c); lbl_val.set_sensitive(is_c); lbl_st.set_sensitive(is_c)

    scale.connect("value-changed", _sync); cb_dur.connect("changed", _sync); _sync()

    cb_temp = Gtk.ComboBoxText()
    for val, text in [("80", "80 °C (Safe)"), ("88", "88 °C (Standard)"), ("95", "95 °C (Alder Lake / Ryzen)"), ("100", "100 °C (Max / TjMax)")]: cb_temp.append(val, text)
    saved_lim = str(int(pro_cfg.get("stress_limit", 88)))
    cb_temp.set_active_id(saved_lim if saved_lim in ("80", "88", "95", "100") else "88")

    grid.attach(Gtk.Label(label=lbl_d, xalign=0.0), 0, 0, 1, 1); grid.attach(cb_dur, 1, 0, 1, 1)
    grid.attach(lbl_st, 0, 1, 1, 1); grid.attach(s_box, 1, 1, 1, 1)
    grid.attach(Gtk.Label(label=lbl_t, xalign=0.0), 0, 2, 1, 1); grid.attach(cb_temp, 1, 2, 1, 1)
    box.pack_end(grid, False, False, 0)

    hint = {
        "Русский": "💡 Пояснение: для базового охлаждения выбирайте 80–88 °C и 1 мин. Для современных ПК и ноутбуков (Intel Alder/Raptor Lake, AMD Ryzen) нормальная температура — 90–95 °C, а ползунок до 2:00 проверит длительную стабильность.",
        "Українська": "💡 Пояснення: для базового охолодження обирайте 80–88 °C та 1 хв. Для сучасних ПК та ноутбуків (Intel Alder/Raptor Lake, AMD Ryzen) нормальна температура — 90–95 °C, а повзунок до 2:00 перевірить тривалу стабільність.",
    }.get(cur_lang, "💡 Tip: Choose 80–88 °C &amp; 1 min for standard cooling, or 95 °C &amp; custom slider (up to 2:00) for modern desktop &amp; laptop CPUs.")
    h_lbl = Gtk.Label(); h_lbl.set_line_wrap(True); h_lbl.set_max_width_chars(50); h_lbl.set_xalign(0.0)
    h_lbl.set_markup(f"<span size='small' foreground='#94a3b8'>{hint}</span>")
    h_lbl.set_margin_start(18); h_lbl.set_margin_end(18); h_lbl.set_margin_bottom(6)
    box.pack_end(h_lbl, False, False, 0); grid.show_all(); h_lbl.show_all()

    dlg.add_button(tr("Cancel"), Gtk.ResponseType.CANCEL)
    dlg.add_button(tr("Confirm Enable"), Gtk.ResponseType.OK).get_style_context().add_class("suggested-action")
    resp = dlg.run()
    m_sel, mins_sel, c_lim = cb_dur.get_active_id() or "60", int(scale.get_value()), int(cb_temp.get_active_id() or 88)
    dlg.destroy()
    if resp == Gtk.ResponseType.OK:
        pro_cfg.update({"stress_mode": m_sel, "stress_custom_mins": mins_sel, "stress_limit": c_lim})
        _save_pro()
        return (mins_sel * 60 if m_sel == "custom" else int(m_sel)), c_lim
    return None, None

def _show_stress_hud(cores, dur, lim):
    import lang_ui
    tr = lang_ui._map_text
    parent_win = next((w for w in Gtk.Window.list_toplevels() if isinstance(w, Gtk.Window)), None)
    hud = Gtk.Window(title=tr("CPU Stress Test (30s)")); hud.set_default_size(350, 195); hud.set_resizable(False)
    if parent_win: hud.set_transient_for(parent_win)
    hud.set_position(Gtk.WindowPosition.CENTER_ON_PARENT); hud.set_keep_above(True)

    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    box.set_margin_top(16); box.set_margin_bottom(16); box.set_margin_start(20); box.set_margin_end(20)
    lbl_top = Gtk.Label(); lbl_top.set_markup(f"<span size='large' weight='bold' foreground='#fb923c'>{tr('CPU Stress Test (30s)')}</span>")
    lbl_big = Gtk.Label(); lbl_big.set_markup(f"<span size='38000' weight='bold' foreground='#38bdf8'>{_fmt_sec(dur)}</span>")
    lbl_sub = Gtk.Label(); lbl_sub.set_markup(f"<span foreground='#94a3b8'>{cores} threads · Auto-stop ≥ {lim} °C</span>")
    btn_stop = Gtk.Button(label=tr("Stop Stress Test"))
    btn_stop.connect("clicked", lambda _: _stop_stress_test("⏹ Тест нагрузки ЦП остановлен"))

    for w in (lbl_top, lbl_big, lbl_sub, btn_stop): box.pack_start(w, w is lbl_big, w is lbl_big, 0)
    hud.connect("delete-event", lambda *a: (_stop_stress_test("⏹ Тест нагрузки ЦП остановлен"), False)[1])
    hud.add(box); hud.show_all()
    _stress_state.update({"hud": hud, "lbl_big": lbl_big, "lbl_sub": lbl_sub})
