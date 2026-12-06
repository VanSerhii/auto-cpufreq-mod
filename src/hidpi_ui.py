import os
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib

CFG_SCALE = os.path.expanduser("~/.config/auto-cpufreq-ui-scale.txt")
_css_prov = Gtk.CssProvider()
_applied = False

def get_ui_scale():
    try:
        if os.path.exists(CFG_SCALE):
            v = open(CFG_SCALE, encoding="utf-8").read().strip()
            if v != "auto":
                f = float(v)
                if 0.85 <= f <= 2.0:
                    return f
    except Exception:
        pass
    try:
        disp = Gdk.Display.get_default()
        if disp:
            mon = disp.get_primary_monitor() or disp.get_monitor(0)
            if mon:
                geo = mon.get_geometry()
                sf = max(1, mon.get_scale_factor())
                # Логическое разрешение (если GNOME уже включил 200% fractional/integer scaling, sf=2)
                eff_w = geo.width
                eff_h = geo.height
                if eff_w >= 3400 or eff_h >= 2000:
                    return 1.55
                if eff_w >= 2400 or eff_h >= 1350:
                    return 1.32
                if eff_w >= 2000:
                    return 1.22
    except Exception:
        pass
    return 1.15

def apply_dynamic_scale():
    global _applied
    s = get_ui_scale()
    base_pt = int(round(13 * s))
    badge_pt = int(round(12 * s))
    tbl_pt = int(round(13 * s))
    pad_v = int(round(6 * s))
    pad_h = int(round(14 * s))

    # Настоящее масштабирование DPI для всего Pango и GTK3 (включая <span size='small'> и диалоги)
    try:
        st = Gtk.Settings.get_default()
        if st:
            st.set_property("gtk-xft-dpi", int(round(96.0 * 1024.0 * s)))
    except Exception:
        pass

    css = f"""
    window, window.background, dialog, dialog.background, label {{
        font-size: {base_pt}px;
    }}
    headerbar .title, .titlebar .title {{
        font-size: {int(round(14 * s))}px;
    }}
    frame > label {{
        font-size: {badge_pt}px;
        padding: {int(round(3 * s))}px {int(round(12 * s))}px;
    }}
    button, radiobutton, checkbutton, combobox button, entry {{
        font-size: {base_pt}px;
        padding: {pad_v}px {pad_h}px;
    }}
    treeview.view, treeview.view header button {{
        font-size: {tbl_pt}px;
    }}
    menu menuitem, .menu menuitem {{
        font-size: {base_pt}px;
        padding: {int(round(5 * s))}px {int(round(10 * s))}px;
    }}
    """.encode("utf-8")

    try:
        _css_prov.load_from_data(css)
        scr = Gdk.Screen.get_default()
        if scr and not _applied:
            Gtk.StyleContext.add_provider_for_screen(scr, _css_prov, Gtk.STYLE_PROVIDER_PRIORITY_USER + 100)
            _applied = True
    except Exception:
        pass

    try:
        disp = Gdk.Display.get_default()
        mon = (disp.get_primary_monitor() or disp.get_monitor(0)) if disp else None
        mw = mon.get_geometry().width if mon else 1920
        mh = mon.get_geometry().height if mon else 1080

        for win in Gtk.Window.list_toplevels():
            if not isinstance(win, Gtk.Window) or not win.get_visible():
                continue
            if getattr(win, "_hidpi_sized", False):
                continue
            win._hidpi_sized = True
            title = (win.get_title() or "").lower()
            if "auto-cpufreq" in title and "power" not in title and "питание" not in title and "справка" not in title and "guide" not in title:
                tw = min(int(mw * 0.92), max(1160, int(1180 * s)))
                th = min(int(mh * 0.88), max(650, int(660 * s)))
                win.set_default_size(tw, th)
                win.maximize()
            else:
                cw, ch = win.get_size()
                if cw > 100 and ch > 100 and s > 1.02:
                    win.resize(min(int(mw * 0.90), int(cw * s)), min(int(mh * 0.88), int(ch * s)))
    except Exception:
        pass
    return True

GLib.timeout_add(300, apply_dynamic_scale)

def _set_manual_scale(val):
    try:
        os.makedirs(os.path.dirname(CFG_SCALE), exist_ok=True)
        open(CFG_SCALE, "w", encoding="utf-8").write(str(val))
    except Exception:
        pass
    for win in Gtk.Window.list_toplevels():
        if isinstance(win, Gtk.Window):
            win._hidpi_sized = False
    apply_dynamic_scale()

def _inject_scale_menu():
    for win in Gtk.Window.list_toplevels():
        st = [win]
        while st:
            w = st.pop()
            menus = [w.get_popup()] if (isinstance(w, Gtk.MenuButton) and w.get_popup()) else ([w] if isinstance(w, Gtk.Menu) else [])
            for m in menus:
                if getattr(m, "_scale_menu_ok", False):
                    continue
                texts = [i.get_label() or "" for i in m.get_children() if hasattr(i, "get_label")]
                if not any(x in t for t in texts for x in ("Интервал", "Інтервал", "Refresh", "Interwał", "Aktualisierungs", "Intervalle", "Intervalo", "Intervallo", "刷新", "更新間隔")):
                    continue
                m._scale_menu_ok = True
                mi = Gtk.MenuItem(label="🔍 Масштаб / UI Scale")
                sub = Gtk.Menu()
                grp = None
                cur_cfg = open(CFG_SCALE).read().strip() if os.path.exists(CFG_SCALE) else "auto"
                opts = [("auto", "Авто (Auto)"), ("1.0", "100% (Компакт)"), ("1.15", "115% (Full HD+)"), ("1.25", "125%"), ("1.35", "135% (2K)"), ("1.55", "155% (4K)")]
                for code, lbl in opts:
                    rit = Gtk.RadioMenuItem(label=lbl, group=grp)
                    if grp is None: grp = rit
                    if cur_cfg == code: rit.set_active(True)
                    rit.connect("toggled", lambda x, c=code: _set_manual_scale(c) if x.get_active() else None)
                    sub.append(rit)
                mi.set_submenu(sub)
                m.insert(mi, 3)
                mi.show_all()
            if hasattr(w, "get_children"):
                st.extend(w.get_children())
    return True

GLib.timeout_add(700, _inject_scale_menu)
