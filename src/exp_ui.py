import os, json, subprocess
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib

CFG_EXP = "/var/tmp/auto-cpufreq-exp-cfg.json"
exp_cfg = {"freq_control": False}

if os.path.exists(CFG_EXP):
    try:
        exp_cfg.update(json.loads(open(CFG_EXP, encoding="utf-8").read()))
    except Exception:
        pass

def _save_exp():
    try:
        open(CFG_EXP, "w", encoding="utf-8").write(json.dumps(exp_cfg))
        os.chmod(CFG_EXP, 0o666)
    except Exception:
        pass

def _apply_freq_visibility():
    show = bool(exp_cfg.get("freq_control", False))
    freq_titles = (
        "Управление частотой", "CPU Frequency", "Керування частотою",
        "Sterowanie częstotliwością", "CPU-Frequenzsteuerung", "Contrôle fréquence",
        "Control de frecuencia", "Controlo de frequência", "Controllo frequenza",
        "处理器频率", "CPU周波数"
    )
    for win in Gtk.Window.list_toplevels():
        st = [win]
        while st:
            w = st.pop()
            if isinstance(w, Gtk.Frame) and any(k in (w.get_label() or "") for k in freq_titles):
                if show:
                    w.show_all()
                else:
                    w.hide()
            if hasattr(w, "get_children"):
                st.extend(w.get_children())

_guard_reentry = False

def _on_toggle_freq_control(chk):
    global _guard_reentry
    if _guard_reentry:
        return
    active = chk.get_active()
    if active:
        import lang_ui
        tr = lang_ui._map_text
        parent_win = next((w for w in Gtk.Window.list_toplevels() if isinstance(w, Gtk.Window)), None)
        dlg = Gtk.MessageDialog(
            transient_for=parent_win,
            flags=Gtk.DialogFlags.MODAL,
            message_type=Gtk.MessageType.WARNING,
            buttons=Gtk.ButtonsType.NONE,
            text=tr("Experimental Warning Title")
        )
        dlg.format_secondary_text(tr("Experimental Warning Body"))
        dlg.add_button(tr("Cancel"), Gtk.ResponseType.CANCEL)
        btn_ok = dlg.add_button(tr("Accept Risk"), Gtk.ResponseType.OK)
        btn_ok.get_style_context().add_class("suggested-action")
        resp = dlg.run()
        dlg.destroy()

        if resp != Gtk.ResponseType.OK:
            _guard_reentry = True
            chk.set_active(False)
            _guard_reentry = False
            return

    exp_cfg["freq_control"] = active
    _save_exp()
    _apply_freq_visibility()
    if not active:
        try:
            subprocess.Popen(["sudo", "/usr/local/bin/set-amd-freq", "default"])
        except Exception:
            pass

def _inject_exp_menu():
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
                if getattr(m, "_exp_menu_ok", False):
                    continue
                texts = [i.get_label() or "" for i in m.get_children() if hasattr(i, "get_label")]
                if not any(x in t for t in texts for x in ("Интервал", "Інтервал", "Refresh", "Interwał", "Aktualisierungs", "Intervalle", "Intervalo", "Intervallo", "刷新", "更新間隔", "программе", "програму", "About", "O programie", "Über", "À propos", "Acerca", "Sobre", "Informazioni", "关于", "について")):
                    continue
                m._exp_menu_ok = True
                mi = Gtk.MenuItem(label="🧪 " + tr("Experimental Settings"))
                sub = Gtk.Menu()
                chk = Gtk.CheckMenuItem(label=tr("CPU Frequency Control"))
                chk.set_active(bool(exp_cfg.get("freq_control", False)))
                chk.connect("toggled", _on_toggle_freq_control)
                sub.append(chk)
                mi.set_submenu(sub)
                m.insert(mi, 4)
                mi.show_all()
            if hasattr(w, "get_children"):
                st.extend(w.get_children())
    _apply_freq_visibility()
    return True

GLib.timeout_add(450, _inject_exp_menu)
