import os
import subprocess
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib

_added = False
_auto_added = False

def detect_cpu_specs():
    model = "CPU"
    is_llano = False
    try:
        txt = open("/proc/cpuinfo", encoding="utf-8").read()
        for line in txt.splitlines():
            if line.startswith("model name"):
                model = line.split(":", 1)[1].strip()
                break
        if "AuthenticAMD" in txt and "cpu family\t: 18" in txt:
            is_llano = True
    except Exception:
        pass

    def _read_khz(path, fallback):
        try:
            return int(open(path).read().strip())
        except Exception:
            return fallback

    min_khz = _read_khz("/sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_min_freq", 800000)
    max_khz = _read_khz("/sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_max_freq", 1400000)
    base_khz = _read_khz("/sys/devices/system/cpu/cpu0/cpufreq/base_frequency", max_khz)

    if is_llano:
        base_khz = 1400000
        max_khz = 2300000
    elif base_khz >= max_khz and max_khz > min_khz:
        base_khz = (min_khz + max_khz) // 2

    return model, int(round(min_khz / 1000.0)), int(round(base_khz / 1000.0)), int(round(max_khz / 1000.0)), is_llano

def attach_freq_controls(win):
    global _added
    if _added:
        return
    stack = [win]
    while stack:
        node = stack.pop()
        if isinstance(node, Gtk.Frame) and node.get_label() in ("Управление", "Controls", "Керування", "Sterowanie", "Steuerung", "Contrôles", "Controles", "Controlli", "控制", "コントロール"):
            parent_box = node.get_parent()
            if not isinstance(parent_box, Gtk.Box):
                return

            cpu_name, f_min, f_mid, f_max, is_llano = detect_cpu_specs()

            freq_frame = Gtk.Frame(label="Управление частотой процессора")
            freq_frame.set_margin_top(4)
            freq_frame.set_margin_bottom(4)

            outer_vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            outer_vbox.set_margin_top(5)
            outer_vbox.set_margin_bottom(5)
            outer_vbox.set_margin_start(8)
            outer_vbox.set_margin_end(8)

            # Строка автоопределения модели ЦП и его мин / сред / макс частот
            info_lbl = Gtk.Label()
            info_lbl.set_halign(Gtk.Align.START)
            info_lbl.set_markup(
                f'<span size="small"><b>{cpu_name}</b>  |  '
                f'Min: <span foreground="#40c4ff"><b>{f_min} MHz</b></span>  •  '
                f'Mid: <span foreground="#00e676"><b>{f_mid} MHz</b></span>  •  '
                f'Max: <span foreground="#00f0ff"><b>{f_max} MHz</b></span></span>'
            )
            outer_vbox.pack_start(info_lbl, False, False, 0)

            btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)

            cur_code = "turbo"
            if os.path.exists("/var/tmp/amd-freq-mode.txt"):
                try:
                    saved = open("/var/tmp/amd-freq-mode.txt").read().strip()
                    if saved in ("default", "eco", "std", "turbo"):
                        cur_code = saved
                    elif saved == "800": cur_code = "eco"
                    elif saved == "1400": cur_code = "std"
                    elif saved == "2300": cur_code = "turbo"
                except Exception:
                    pass

            def on_toggle(btn, mode_code):
                if btn.get_active():
                    subprocess.Popen(["sudo", "/usr/local/bin/set-amd-freq", mode_code])

            max_tag = "Разгон" if is_llano else "Турбо"
            f_min = max(800, int(round((f_mid * 0.75) / 100.0)) * 100)
            options = [
                ("default", "По дефолту"),
                ("eco", f"{f_min} МГц (Эко)"),
                ("std", f"{f_mid} МГц (Стандарт)"),
                ("turbo", f"{f_max} МГц ({max_tag})"),
            ]

            grp = None
            for code_val, label_txt in options:
                rb = Gtk.RadioButton.new_with_label_from_widget(grp, label_txt)
                rb._freq_code = code_val
                if grp is None:
                    grp = rb
                if code_val == cur_code:
                    rb.set_active(True)
                rb.connect("toggled", on_toggle, code_val)
                btn_box.pack_start(rb, False, False, 2)

            outer_vbox.pack_start(btn_box, False, False, 0)
            freq_frame.add(outer_vbox)
            parent_box.pack_start(freq_frame, False, False, 0)

            children = parent_box.get_children()
            if node in children:
                idx = children.index(node)
                parent_box.reorder_child(freq_frame, idx + 1)

            freq_frame.show_all()
            _added = True
            return
        if hasattr(node, "get_children"):
            stack.extend(node.get_children())

def attach_autostart_check(win):
    global _auto_added
    if _auto_added:
        return
    as_file = "/home/user/.config/autostart/auto-cpufreq-gtk.desktop"
    stack = [win]
    while stack:
        node = stack.pop()
        if isinstance(node, Gtk.Frame) and node.get_label() in ("Управление", "Controls", "Керування", "Sterowanie", "Steuerung", "Contrôles", "Controles", "Controlli", "控制", "コントロール"):
            inner = node.get_child()
            vbox = inner if isinstance(inner, Gtk.Box) else None
            if vbox is None and hasattr(inner, "get_children"):
                for ch in inner.get_children():
                    if isinstance(ch, Gtk.Box):
                        vbox = ch
                        break
            if isinstance(vbox, Gtk.Box):
                chk_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                chk_row.set_margin_top(4)
                chk = Gtk.CheckButton(label="Автозапуск при входе в систему")
                chk.set_active(os.path.exists(as_file))
                def on_as_toggled(b):
                    if b.get_active():
                        os.makedirs(os.path.dirname(as_file), exist_ok=True)
                        content = open("/usr/share/applications/auto-cpufreq-gtk.desktop", encoding="utf-8").read().replace("Exec=/opt/auto-cpufreq/current/venv/bin/auto-cpufreq-gtk", "Exec=/opt/auto-cpufreq/current/venv/bin/auto-cpufreq-gtk --minimized", 1)
                        open(as_file, "w", encoding="utf-8").write(content)
                        os.system(f"chown user:user {as_file}")
                    else:
                        if os.path.exists(as_file):
                            os.remove(as_file)
                chk.connect("toggled", on_as_toggled)
                chk_row.pack_start(chk, False, False, 0)
                vbox.pack_start(chk_row, False, False, 0)
                chk_row.show_all()
                _auto_added = True
                return
        if hasattr(node, "get_children"):
            stack.extend(node.get_children())

def _sync_freq_buttons():
    if os.path.exists("/var/tmp/amd-freq-mode.txt"):
        try:
            mode = open("/var/tmp/amd-freq-mode.txt").read().strip()
            alias = {"800": "eco", "1400": "std", "2300": "turbo"}.get(mode, mode)
            for win in Gtk.Window.list_toplevels():
                stack = [win]
                while stack:
                    w = stack.pop()
                    if isinstance(w, Gtk.RadioButton) and getattr(w, "_freq_code", None) == alias:
                        if not w.get_active():
                            w.set_active(True)
                    if hasattr(w, "get_children"):
                        stack.extend(w.get_children())
        except Exception:
            pass
    return True

GLib.timeout_add(1000, _sync_freq_buttons)

_vw_lbl_v = None
_vw_lbl_w = None
_vw_attached = False

def _attach_vw_rows():
    global _vw_lbl_v, _vw_lbl_w, _vw_attached
    if _vw_attached:
        return True
    import lang_ui
    for win in Gtk.Window.list_toplevels():
        st = [win]
        while st:
            w = st.pop()
            if isinstance(w, Gtk.Frame) and w.get_label() in ("Статистика процессора", "CPU Statistics", "Статистика процесора", "Statystyki procesora", "CPU-Statistiken", "Statistiques CPU", "Estadísticas de CPU", "Estatísticas da CPU", "Statistiche CPU", "处理器统计", "CPU統計"):
                box = w.get_child()
                if isinstance(box, Gtk.Box):
                    grid = Gtk.Grid(column_spacing=18, row_spacing=4)
                    grid.set_margin_top(4)
                    k_v = Gtk.Label(label=lang_ui._map_text("CPU Voltage"))
                    k_v.set_halign(Gtk.Align.START); k_v.set_xalign(0)
                    _vw_lbl_v = Gtk.Label(label="—")
                    _vw_lbl_v.set_halign(Gtk.Align.START)

                    k_w = Gtk.Label(label=lang_ui._map_text("CPU Power"))
                    k_w.set_halign(Gtk.Align.START); k_w.set_xalign(0)
                    _vw_lbl_w = Gtk.Label(label="—")
                    _vw_lbl_w.set_halign(Gtk.Align.START)

                    grid.attach(k_v, 0, 0, 1, 1); grid.attach(_vw_lbl_v, 1, 0, 1, 1)
                    grid.attach(k_w, 0, 1, 1, 1); grid.attach(_vw_lbl_w, 1, 1, 1, 1)
                    box.pack_start(grid, False, False, 0)
                    grid.show_all()
                    _vw_attached = True
                    return True
            if hasattr(w, "get_children"):
                st.extend(w.get_children())
    return True

def _update_vw_values():
    if not _vw_attached:
        _attach_vw_rows()
    if _vw_lbl_v and _vw_lbl_w:
        try:
            import power_sensors
            v, w = power_sensors.get_cpu_volts_watts()
            vc = "#40c4ff" if v < 1.0 else ("#00e676" if v < 1.18 else ("#ffab40" if v < 1.28 else "#ea80fc"))
            wc = "#00e676" if w < 15.0 else ("#00f0ff" if w < 26.0 else ("#ffab40" if w < 35.0 else "#ff5252"))
            _vw_lbl_v.set_markup(f'<span foreground="{vc}" weight="bold">{v:.2f} V</span>')
            _vw_lbl_w.set_markup(f'<span foreground="{wc}" weight="bold">{w:.1f} W</span>')
        except Exception:
            pass
    return True

GLib.timeout_add(1200, _update_vw_values)

_last_vw_cache = (1.08, 12.0)

def _reattach_vw_fast():
    global _vw_lbl_v, _vw_lbl_w, _vw_attached
    # Если метки открепились после пересоздания таблицы в report_view.py — сразу пересоздаём их
    if _vw_lbl_v is not None and _vw_lbl_v.get_parent() is None:
        _vw_attached = False
    if not _vw_attached:
        _attach_vw_rows()
        if _vw_lbl_v and _vw_lbl_w:
            v, w = _last_vw_cache
            vc = "#40c4ff" if v < 1.0 else ("#00e676" if v < 1.18 else ("#ffab40" if v < 1.28 else "#ea80fc"))
            wc = "#00e676" if w < 15.0 else ("#00f0ff" if w < 26.0 else ("#ffab40" if w < 35.0 else "#ff5252"))
            _vw_lbl_v.set_markup(f'<span foreground="{vc}" weight="bold">{v:.2f} V</span>')
            _vw_lbl_w.set_markup(f'<span foreground="{wc}" weight="bold">{w:.1f} W</span>')
    return True

_orig_upd_vw = _update_vw_values
def _update_vw_values():
    global _last_vw_cache
    _orig_upd_vw()
    try:
        import power_sensors
        _last_vw_cache = power_sensors.get_cpu_volts_watts()
    except Exception:
        pass
    return True

GLib.timeout_add(80, _reattach_vw_fast)

def _ensure_freq_box_attached():
    import lang_ui
    for win in Gtk.Window.list_toplevels():
        st = [win]
        while st:
            w = st.pop()
            if isinstance(w, Gtk.Frame):
                lbl = w.get_label() or ""
                if any(k in lbl for k in ("Управление", "Controls", "Керування", "Sterowanie", "Steuerung", "Contrôles", "Controles", "Controlos", "Controlli", "控制", "コントロール")) and "частотой" not in lbl.lower() and "frequency" not in lbl.lower():
                    parent_box = w.get_parent()
                    if isinstance(parent_box, Gtk.Box):
                        already = any(isinstance(c, Gtk.Frame) and getattr(c, "_is_freq_frame", False) for c in parent_box.get_children())
                        if not already:
                            fr = build_freq_frame() if "build_freq_frame" in globals() else None
                            if fr is not None:
                                fr._is_freq_frame = True
                                parent_box.pack_start(fr, False, False, 4)
                                parent_box.reorder_child(fr, 1)
                                fr.show_all()
            if hasattr(w, "get_children"):
                st.extend(w.get_children())
    return True

GLib.timeout_add(400, _ensure_freq_box_attached)

def _auto_attach_freq():
    if not _added:
        for win in Gtk.Window.list_toplevels():
            attach_freq_controls(win)
    return not _added

GLib.timeout_add(300, _auto_attach_freq)

def _highlight_turbo_status():
    for win in Gtk.Window.list_toplevels():
        st = [win]
        while st:
            w = st.pop()
            if isinstance(w, Gtk.Label):
                txt = (w.get_text() or "").strip()
                if txt in ("Yes", "Active", "Включено", "Включён", "Увімкнено", "Włączony", "Aktiviert", "Activé", "Activado", "Ativado", "Attivo", "已启用", "有効"):
                    w.set_markup(f'<span foreground="#00e676" weight="bold">⚡ {txt}</span>')
                elif txt in ("No", "Inactive", "Отключено", "Выключен", "Вимкнено", "Wyłączony", "Deaktiviert", "Désactivé", "Desactivado", "Desativado", "Disattivo", "已禁用", "無効"):
                    w.set_markup(f'<span foreground="#ffab40" weight="bold">⏸ {txt}</span>')
            if hasattr(w, "get_children"):
                st.extend(w.get_children())
    return True

GLib.timeout_add(900, _highlight_turbo_status)




def _sync_cpu_specs_card():
    try:
        if _vw_lbl_w is not None and _vw_lbl_w.get_parent() is not None:
            grid = _vw_lbl_w.get_parent()
            stats_box = grid.get_parent()
            if isinstance(stats_box, Gtk.Box):
                import cpu_specs_ui
                cpu_specs_ui.attach_or_update(stats_box)
    except Exception:
        pass
    return True

GLib.timeout_add(300, _sync_cpu_specs_card)

import sysinfo_ext_ui
