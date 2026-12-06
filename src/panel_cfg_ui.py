import os, json
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib

CFG_PANEL = os.path.expanduser("~/.config/auto-cpufreq-panel-items.json")
p_cfg = {"enabled": True, "freq": True, "temp": True, "watts": False, "load": False, "charts": True, "pos": "center"}

if os.path.exists(CFG_PANEL):
    try:
        p_cfg.update(json.loads(open(CFG_PANEL, encoding="utf-8").read()))
    except Exception:
        pass

def _save():
    try:
        open(CFG_PANEL, "w", encoding="utf-8").write(json.dumps(p_cfg))
        os.chmod(CFG_PANEL, 0o666)
    except Exception:
        pass

def _inject_panel_submenu():
    import lang_ui
    tr = lang_ui._map_text
    for win in Gtk.Window.list_toplevels():
        st = [win]
        while st:
            w = st.pop()
            menus = []
            if isinstance(w, Gtk.MenuButton) and w.get_popup():
                menus.append(w.get_popup())
            elif isinstance(w, Gtk.Menu):
                menus.append(w)
            for m in menus:
                if getattr(m, "_panel_cfg_ok", False):
                    continue
                texts = [i.get_label() or "" for i in m.get_children() if hasattr(i, "get_label")]
                if not any(x in t for t in texts for x in ("Интервал", "Інтервал", "Refresh", "Interwał", "Aktualisierungs", "Intervalle", "Intervalo", "Intervallo", "刷新", "更新間隔", "программе", "програму", "About", "O programie", "Über", "À propos", "Acerca", "Sobre", "Informazioni", "关于", "について")):
                    continue
                m._panel_cfg_ok = True
                mi = Gtk.MenuItem(label="📊 " + tr("Top Bar Indicator"))
                sub = Gtk.Menu()

                # Главный выключатель самого виджета на верхней панели
                chk_main = Gtk.CheckMenuItem(label=tr("Show Top Bar Widget"))
                chk_main.set_active(bool(p_cfg.get("enabled", True)))
                chk_main.connect("toggled", lambda b: (p_cfg.update({"enabled": b.get_active()}), _save()))
                sub.append(chk_main)
                sub.append(Gtk.SeparatorMenuItem())

                items = [
                    ("freq", "Show Frequency (GHz)", True),
                    ("temp", "Show Temperature (°C)", True),
                    ("watts", "Show Power (W)", False),
                    ("load", "Show Load (%)", False),
                    ("charts", "Show Mini Charts", True),
                ]
                for key, label_en, default_v in items:
                    chk = Gtk.CheckMenuItem(label=tr(label_en))
                    chk.set_active(bool(p_cfg.get(key, default_v)))
                    chk.connect("toggled", lambda b, k=key: (p_cfg.update({k: b.get_active()}), _save()))
                    sub.append(chk)

                sub.append(Gtk.SeparatorMenuItem())
                grp = None
                for pos_id, pos_en in (("left", "Position: Left"), ("center", "Position: Center"), ("right", "Position: Right")):
                    r = Gtk.RadioMenuItem(label=tr(pos_en), group=grp)
                    if grp is None:
                        grp = r
                    if p_cfg.get("pos", "center") == pos_id:
                        r.set_active(True)
                    r.connect("toggled", lambda b, pid=pos_id: (p_cfg.update({"pos": pid}), _save()) if b.get_active() else None)
                    sub.append(r)

                mi.set_submenu(sub)
                m.insert(mi, 3)
                mi.show_all()
            if hasattr(w, "get_children"):
                st.extend(w.get_children())
    return True

GLib.timeout_add(450, _inject_panel_submenu)
