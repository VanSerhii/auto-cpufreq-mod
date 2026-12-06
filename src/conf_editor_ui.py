import os, configparser, subprocess
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib

CONF_PATH = "/etc/auto-cpufreq.conf"

_GOV_LABELS = {
    "powersave":   {"Русский": "Энергосбережение (powersave)", "Українська": "Енергозбереження (powersave)", "English": "Powersave (powersave)"},
    "ondemand":    {"Русский": "По требованию (ondemand)", "Українська": "На вимогу (ondemand)", "English": "On-Demand (ondemand)"},
    "schedutil":   {"Русский": "Умный планировщик (schedutil)", "Українська": "Розумний планувальник (schedutil)", "English": "Schedutil (schedutil)"},
    "performance": {"Русский": "Производительность (performance)", "Українська": "Продуктивність (performance)", "English": "Performance (performance)"},
}

_TRB_LABELS = {
    "auto":   {"Русский": "Авто (auto)", "Українська": "Авто (auto)", "English": "Auto (auto)"},
    "always": {"Русский": "Всегда включён (always)", "Українська": "Завжди увімкнено (always)", "English": "Always (always)"},
    "never":  {"Русский": "Никогда (never)", "Українська": "Ніколи (never)", "English": "Never (never)"},
}

def _read_conf():
    cp = configparser.ConfigParser()
    if os.path.exists(CONF_PATH):
        try:
            cp.read(CONF_PATH, encoding="utf-8")
        except Exception:
            pass
    for sec, def_gov, def_trb in (("charger", "performance", "auto"), ("battery", "powersave", "auto")):
        if not cp.has_section(sec):
            cp.add_section(sec)
        if not cp.has_option(sec, "governor"):
            cp.set(sec, "governor", def_gov)
        if not cp.has_option(sec, "turbo"):
            cp.set(sec, "turbo", def_trb)
    return cp

def open_conf_editor():
    import lang_ui
    tr = lang_ui._map_text
    cur_lang = lang_ui.state.get("lang", "English")
    cp = _read_conf()

    parent_win = next((w for w in Gtk.Window.list_toplevels() if isinstance(w, Gtk.Window)), None)
    win = Gtk.Window(title=tr("Power Profiles Config"))
    if parent_win:
        win.set_transient_for(parent_win)
    win.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
    win.set_default_size(470, 330)

    root_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    root_box.set_margin_top(14); root_box.set_margin_bottom(14); root_box.set_margin_start(16); root_box.set_margin_end(16)

    gov_keys = ["powersave", "ondemand", "schedutil", "performance"]
    trb_keys = ["auto", "always", "never"]
    widgets = {}

    for sec, title_key in (("charger", "Charger Section"), ("battery", "Battery Section")):
        fr = Gtk.Frame(label=tr(title_key))
        grid = Gtk.Grid(column_spacing=12, row_spacing=10)
        grid.set_margin_top(10); grid.set_margin_bottom(10); grid.set_margin_start(12); grid.set_margin_end(12)

        cb_gov = Gtk.ComboBoxText()
        cur_g = cp.get(sec, "governor", fallback="powersave").strip()
        if cur_g not in gov_keys:
            gov_keys.append(cur_g)
        for g in gov_keys:
            lbl_g = _GOV_LABELS.get(g, {}).get(cur_lang, _GOV_LABELS.get(g, {}).get("English", g))
            cb_gov.append(g, lbl_g)
        cb_gov.set_active_id(cur_g)

        cb_trb = Gtk.ComboBoxText()
        cur_t = cp.get(sec, "turbo", fallback="auto").strip()
        if cur_t not in trb_keys:
            trb_keys.append(cur_t)
        for t in trb_keys:
            lbl_t = _TRB_LABELS.get(t, {}).get(cur_lang, _TRB_LABELS.get(t, {}).get("English", t))
            cb_trb.append(t, lbl_t)
        cb_trb.set_active_id(cur_t)

        grid.attach(Gtk.Label(label=tr("Governor Label"), xalign=0.0), 0, 0, 1, 1)
        grid.attach(cb_gov, 1, 0, 1, 1)
        grid.attach(Gtk.Label(label=tr("Turbo Label"), xalign=0.0), 0, 1, 1, 1)
        grid.attach(cb_trb, 1, 1, 1, 1)

        fr.add(grid)
        root_box.pack_start(fr, False, False, 0)
        widgets[sec] = (cb_gov, cb_trb)

    btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    btn_cancel = Gtk.Button(label=tr("Cancel"))
    btn_cancel.connect("clicked", lambda _: win.destroy())
    btn_save = Gtk.Button(label=tr("Save & Apply"))
    btn_save.get_style_context().add_class("suggested-action")

    def _on_save(_):
        for sec, (cb_g, cb_t) in widgets.items():
            cp.set(sec, "governor", cb_g.get_active_id() or "powersave")
            cp.set(sec, "turbo", cb_t.get_active_id() or "auto")
        tmp_f = "/tmp/auto-cpufreq-new.conf"
        with open(tmp_f, "w", encoding="utf-8") as f:
            cp.write(f)
        subprocess.Popen(["sudo", "/usr/local/bin/save-cpufreq-conf", tmp_f])
        try:
            __import__("pro_tools_ui")._notify("auto-cpufreq mod by VanSerhii", "✅ /etc/auto-cpufreq.conf updated & applied")
        except Exception:
            pass
        win.destroy()

    btn_save.connect("clicked", _on_save)
    btn_row.pack_end(btn_save, False, False, 0)
    btn_row.pack_end(btn_cancel, False, False, 0)
    root_box.pack_end(btn_row, False, False, 0)

    win.add(root_box)
    win.show_all()

def _inject_conf_menu():
    import lang_ui
    tr = lang_ui._map_text
    for win in Gtk.Window.list_toplevels():
        st = [win]
        while st:
            w = st.pop()
            menus = [w.get_popup()] if (isinstance(w, Gtk.MenuButton) and w.get_popup()) else ([w] if isinstance(w, Gtk.Menu) else [])
            for m in menus:
                if getattr(m, "_conf_ed_ok", False):
                    continue
                texts = [i.get_label() or "" for i in m.get_children() if hasattr(i, "get_label")]
                if not any(x in t for t in texts for x in ("Интервал", "Інтервал", "Refresh", "Interwał", "Aktualisierungs", "Intervalle", "Intervalo", "Intervallo", "刷新", "更新間隔", "программе", "програму", "About")):
                    continue
                m._conf_ed_ok = True
                mi = Gtk.MenuItem(label=tr("Power Profiles Config"))
                mi.connect("activate", lambda _: open_conf_editor())
                m.insert(mi, 5)
                mi.show_all()
            if hasattr(w, "get_children"):
                st.extend(w.get_children())
    return True

GLib.timeout_add(750, _inject_conf_menu)
