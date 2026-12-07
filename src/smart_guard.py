import os, glob, json, subprocess
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib

CFG_GUARD = "/var/tmp/auto-cpufreq-full-guard.json"
GAME_PROCS = ("steam", "lutris", "wine", "proton", "blender", "obs", "ffmpeg", "handbrake", "retroarch")

cfg = {
    "thermal_on": True,
    "thermal_limit": 80,
    "power_auto": False,
    "game_boost": False,
}

if os.path.exists(CFG_GUARD):
    try:
        cfg.update(json.loads(open(CFG_GUARD, encoding="utf-8").read()))
    except Exception:
        pass

def save_cfg():
    try:
        open(CFG_GUARD, "w", encoding="utf-8").write(json.dumps(cfg))
        os.chmod(CFG_GUARD, 0o666)
    except Exception:
        pass

def _get_temp_c():
    best = 0
    for hdir in sorted(glob.glob("/sys/class/hwmon/hwmon*")):
        tp = os.path.join(hdir, "temp1_input")
        if not os.path.exists(tp): continue
        try:
            v = int(open(tp).read().strip())
            if 1000 < v < 125000:
                deg = int(round(v / 1000.0))
                np = os.path.join(hdir, "name")
                nm = open(np).read().strip().lower() if os.path.exists(np) else ""
                if any(k in nm for k in ("k10temp", "coretemp", "zenpower", "cpu")):
                    return deg
                if best == 0:
                    best = deg
        except Exception:
            pass
    return best

def _is_on_ac():
    for ps in glob.glob("/sys/class/power_supply/*"):
        tp = os.path.join(ps, "type")
        onl = os.path.join(ps, "online")
        if os.path.exists(tp) and os.path.exists(onl):
            try:
                if open(tp).read().strip() == "Mains":
                    return open(onl).read().strip() == "1"
            except Exception:
                pass
    return True

def _is_game_running():
    try:
        out = subprocess.check_output(["ps", "-eo", "comm"], text=True).lower()
        return any(g in out for g in GAME_PROCS)
    except Exception:
        return False

def _apply_safe_mode(mode):
    try:
        cur = open("/var/tmp/amd-freq-mode.txt").read().strip() if os.path.exists("/var/tmp/amd-freq-mode.txt") else "default"
        if cur != mode:
            subprocess.Popen(["sudo", "/usr/local/bin/set-amd-freq", mode])
    except Exception:
        pass

_guard_attached = False
_status_lbl = None
_throttled = False
_prev_mode_before_guard = "default"
_last_ac_state = None
_game_active = False

def _attach_guard_ui():
    global _guard_attached, _status_lbl
    if _guard_attached:
        return False
    import lang_ui
    tr = lang_ui._map_text

    for win in Gtk.Window.list_toplevels():
        st = [win]
        while st:
            w = st.pop()
            if isinstance(w, Gtk.Frame) and any(k in (w.get_label() or "") for k in ("Управление частотой", "Частота процессора", "CPU Frequency", "Частота процесора", "Częstotliwość CPU", "CPU-Frequenz", "Fréquence CPU", "Frecuencia CPU", "Frequência da CPU", "Frequenza CPU", "处理器频率", "CPU周波数")):
                parent_box = w.get_parent()
                if isinstance(parent_box, Gtk.Box):
                    fr = Gtk.Frame(label="🛡️ " + tr("Smart Guard"))
                    fr.set_margin_top(4)
                    fr.set_margin_bottom(4)

                    vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
                    vb.set_margin_top(8); vb.set_margin_bottom(8)
                    vb.set_margin_start(10); vb.set_margin_end(10)

                    # 1. Строка термозащиты + выбор порога
                    t_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
                    chk_t = Gtk.CheckButton(label=tr("Thermal Guard"))
                    chk_t.set_active(cfg["thermal_on"])
                    cmb_t = Gtk.ComboBoxText()
                    for deg in (75, 80, 85, 90):
                        cmb_t.append(str(deg), f"{deg} °C")
                    cmb_t.set_active_id(str(cfg["thermal_limit"]))

                    chk_t.connect("toggled", lambda b: (cfg.update({"thermal_on": b.get_active()}), save_cfg()))
                    cmb_t.connect("changed", lambda c: (cfg.update({"thermal_limit": int(c.get_active_id() or 80)}), save_cfg()))
                    t_row.pack_start(chk_t, True, True, 0)
                    t_row.pack_start(cmb_t, False, False, 0)
                    vb.pack_start(t_row, False, False, 0)

                    # 2. Авто-профиль Сеть / Батарея
                    chk_p = Gtk.CheckButton(label=tr("AC / Battery Auto-Switch"))
                    chk_p.set_active(cfg["power_auto"])
                    chk_p.connect("toggled", lambda b: (cfg.update({"power_auto": b.get_active()}), save_cfg()))
                    vb.pack_start(chk_p, False, False, 0)

                    # 3. Игровой триггер
                    chk_g = Gtk.CheckButton(label=tr("Game / Heavy Load Boost"))
                    chk_g.set_active(cfg["game_boost"])
                    chk_g.connect("toggled", lambda b: (cfg.update({"game_boost": b.get_active()}), save_cfg()))
                    vb.pack_start(chk_g, False, False, 0)

                    # 4. Статус Smart Guard
                    _status_lbl = Gtk.Label()
                    _status_lbl.set_markup(f'<span size="small" foreground="#38bdf8">{tr("Status: Standby")}</span>')
                    _status_lbl.set_halign(Gtk.Align.START)
                    vb.pack_start(_status_lbl, False, False, 2)

                    fr.add(vb)
                    parent_box.pack_start(fr, False, False, 4)
                    parent_box.reorder_child(fr, 2)
                    fr.show_all()
                    _guard_attached = True
                    return False
            if hasattr(w, "get_children"):
                st.extend(w.get_children())
    return True

def _guard_loop():
    global _throttled, _prev_mode_before_guard, _last_ac_state, _game_active
    import lang_ui
    tr = lang_ui._map_text

    temp = _get_temp_c()
    lim = int(cfg.get("thermal_limit", 80))

    # 1. Приоритет №1: Термозащита
    if cfg.get("thermal_on") and temp >= lim:
        if not _throttled:
            _prev_mode_before_guard = open("/var/tmp/amd-freq-mode.txt").read().strip() if os.path.exists("/var/tmp/amd-freq-mode.txt") else "default"
            _throttled = True
            _apply_safe_mode("std")
        if _status_lbl:
            _status_lbl.set_markup(f'<span size="small" foreground="#ff5252" weight="bold">{tr("Status: Thermal Throttling!")} ({temp}°C)</span>')
        return True
    elif _throttled and temp <= (lim - 12):
        _throttled = False
        _apply_safe_mode(_prev_mode_before_guard)

    # 2. Авто-профиль Сеть / Батарея
    if cfg.get("power_auto"):
        ac = _is_on_ac()
        if ac != _last_ac_state:
            _last_ac_state = ac
            _apply_safe_mode("default" if ac else "eco")
        if not ac:
            if _status_lbl:
                _status_lbl.set_markup(f'<span size="small" foreground="#fbbf24">{tr("Status: Battery Eco Active")}</span>')
            return True

    # 3. Игровой режим
    if cfg.get("game_boost"):
        g_run = _is_game_running()
        if g_run and not _game_active:
            _game_active = True
            _apply_safe_mode("turbo")
        elif not g_run and _game_active:
            _game_active = False
            _apply_safe_mode("default")
        if _game_active:
            if _status_lbl:
                _status_lbl.set_markup(f'<span size="small" foreground="#34d399" weight="bold">{tr("Status: Game Boost Active")}</span>')
            return True

    if _status_lbl:
        _status_lbl.set_markup(f'<span size="small" foreground="#38bdf8">{tr("Status: Standby")}</span>')
    return True

GLib.timeout_add(400, _attach_guard_ui)
GLib.timeout_add_seconds(2, _guard_loop)
