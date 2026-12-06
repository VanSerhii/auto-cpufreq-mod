import os
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib

SKIN_FILE = os.path.expanduser("~/.config/auto-cpufreq-full-skin.txt")
SKIN_ORDER = ["Аврора Pro", "Fallout (Pip-Boy)", "Модерн", "Неон", "Рубин", "Сапфир", "Карбон", "Киберпанк", "Матрица", "Стандарт"]

def _modern_css(bg_win, card_top, card_bot, border_col, accent_1, accent_2, text_main, menu_bg, hb1="#1e293b", hb2="#0f172a"):
    return f"""
    decoration {{ border-radius: 14px; background: transparent; box-shadow: 0 10px 28px rgba(0, 0, 0, 0.65); }}
    window, window.background {{ background-color: {bg_win}; color: {text_main}; border: none; font-family: "Ubuntu", "Inter", "Cantarell", sans-serif; }}
    dialog, dialog.background, messagedialog, messagedialog.background {{ background-color: #0b1120; opacity: 1.0; color: {text_main}; border-radius: 14px; border: 1px solid {border_col}; font-family: "Ubuntu", "Inter", "Cantarell", sans-serif; }}
    dialog.csd {{ background-color: transparent; border: none; }}
    dialog.csd > decoration {{ border-radius: 14px; background: transparent; }}
    dialog .dialog-vbox, aboutdialog .dialog-vbox {{ padding-bottom: 6px; }}
    dialog .dialog-action-area, aboutdialog .dialog-action-area, actionbar, actionbar > revealer > box {{ margin: 4px 12px 12px 12px; padding: 4px; background: transparent; border: none; }}
    dialog .dialog-action-area button, aboutdialog .dialog-action-area button {{ min-width: 96px; padding: 6px 18px; }}
    headerbar, .titlebar {{ background-image: linear-gradient(90deg, {hb1}, {hb2}); border-bottom: 1px solid {border_col}; color: {text_main}; }}
    dialog headerbar, dialog .titlebar {{ border-top-left-radius: 13px; border-top-right-radius: 13px; padding: 4px 10px; }}
    headerbar .title, .titlebar .title {{ color: {text_main}; font-weight: bold; }}
    frame > border {{ border: 1px solid {border_col}; border-top: 1px solid rgba(255,255,255,0.18); border-radius: 16px; background-image: linear-gradient(160deg, {card_top}, {card_bot}); box-shadow: 0 8px 22px rgba(0,0,0,0.5); padding: 6px; }}
    frame > label {{ color: #ffffff; font-weight: 700; font-size: 12px; background-image: linear-gradient(90deg, {accent_1}, {accent_2}); border: 1px solid {border_col}; border-radius: 999px; padding: 3px 12px; margin-left: 8px; }}
    button {{ border-radius: 12px; border: 1px solid {border_col}; background-image: linear-gradient(to bottom, {card_top}, {card_bot}); color: {text_main}; font-weight: 600; padding: 6px 14px; }}
    button:hover {{ background-image: linear-gradient(135deg, {accent_1}, {accent_2}); color: #ffffff; }}
    radiobutton {{ border-radius: 12px; border: 1px solid {border_col}; background-color: rgba(15,23,42,0.55); padding: 6px 14px; margin: 3px; color: {text_main}; font-weight: 500; }}
    radiobutton:checked {{ border: 1px solid rgba(255,255,255,0.5); background-image: linear-gradient(135deg, {accent_1}, {accent_2}); color: #ffffff; font-weight: 700; }}
    radiobutton radio {{ -gtk-icon-source: none; min-width: 0px; min-height: 0px; opacity: 0; margin: 0px; }}
    combobox button, entry, textview, textview text {{ border-radius: 12px; border: 1px solid {border_col}; background-color: {card_bot}; color: {text_main}; }}
    menu, .menu, .csd menu, popover, popover.background {{ background-color: {menu_bg}; border: 1px solid {border_col}; border-radius: 12px; padding: 6px; color: {text_main}; box-shadow: 0 8px 24px rgba(0, 0, 0, 0.65); }}
    menu menuitem, .menu menuitem {{ border-radius: 8px; padding: 5px 10px; }}
    menu menuitem:hover, popover modelbutton:hover {{ background-image: linear-gradient(135deg, {accent_1}, {accent_2}); color: #ffffff; }}
    treeview.view {{ background-color: {card_bot}; color: {text_main}; border: 1px solid {border_col}; border-radius: 10px; font-size: 13px; }}
    treeview.view:selected {{ background-image: linear-gradient(135deg, {accent_1}, {accent_2}); color: #ffffff; }}
    treeview.view header button {{ background-image: none; background-color: {card_top}; color: {text_main}; border: none; border-bottom: 1px solid {border_col}; border-radius: 0px; font-weight: bold; font-size: 13px; padding: 8px 10px; }}
    """.encode("utf-8")

THEMES = {
    "Аврора Pro": _modern_css("rgba(9, 13, 24, 1.0)", "rgba(22, 30, 52, 1.0)", "rgba(11, 16, 30, 1.0)", "rgba(56, 189, 248, 0.35)", "rgba(2, 132, 199, 1.0)", "rgba(124, 58, 237, 1.0)", "#f8fafc", "rgba(11, 16, 30, 1.0)", "#0f172a", "#1e1b4b"),
    "Модерн": _modern_css("rgba(15, 23, 42, 1.0)", "rgba(30, 41, 59, 1.0)", "rgba(15, 23, 42, 1.0)", "rgba(56, 189, 248, 0.25)", "rgba(2, 132, 199, 0.85)", "rgba(99, 102, 241, 0.85)", "#f8fafc", "rgba(15, 23, 42, 1.0)", "#1e293b", "#0f172a"),
    "Неон": _modern_css("rgba(11, 14, 28, 1.0)", "rgba(24, 31, 62, 1.0)", "rgba(13, 17, 36, 1.0)", "rgba(0, 240, 255, 0.35)", "rgba(0, 180, 216, 0.75)", "rgba(124, 58, 237, 0.75)", "#f0f9ff", "rgba(13, 17, 36, 1.0)", "#181f3e", "#0b0e1c"),
    "Рубин": _modern_css("rgba(18, 16, 20, 1.0)", "rgba(38, 26, 30, 1.0)", "rgba(22, 18, 21, 1.0)", "rgba(237, 28, 36, 0.42)", "rgba(220, 38, 38, 0.82)", "rgba(153, 27, 27, 0.82)", "#fef2f2", "rgba(22, 18, 21, 1.0)", "#2b1419", "#140a0d"),
    "Сапфир": _modern_css("rgba(10, 20, 38, 1.0)", "rgba(20, 42, 76, 1.0)", "rgba(12, 24, 46, 1.0)", "rgba(0, 113, 197, 0.45)", "rgba(0, 113, 197, 0.85)", "rgba(2, 132, 199, 0.85)", "#f0f9ff", "rgba(12, 24, 46, 1.0)", "#142a4c", "#0a1426"),
    "Карбон": _modern_css("rgba(15, 15, 21, 1.0)", "rgba(34, 24, 34, 1.0)", "rgba(19, 19, 27, 1.0)", "rgba(255, 23, 68, 0.45)", "rgba(225, 29, 72, 0.85)", "rgba(190, 18, 60, 0.85)", "#fff1f2", "rgba(19, 19, 27, 1.0)", "#221822", "#0f0f15"),
    "Матрица": _modern_css("rgba(8, 20, 16, 1.0)", "rgba(16, 40, 32, 1.0)", "rgba(10, 25, 20, 1.0)", "rgba(16, 185, 129, 0.38)", "rgba(5, 150, 105, 0.80)", "rgba(13, 148, 136, 0.80)", "#ecfdf5", "rgba(10, 25, 20, 1.0)", "#102820", "#081410"),
}

THEMES["Fallout (Pip-Boy)"] = b"""
decoration { border-radius: 6px; box-shadow: 0 8px 24px rgba(0, 0, 0, 0.75); }
window, window.background { background-color: rgba(7, 13, 9, 1.0); color: #39ff14; border: none; font-family: "Ubuntu Mono", "JetBrains Mono", monospace; }
dialog, dialog.background, messagedialog, messagedialog.background { background-color: #070d09; opacity: 1.0; color: #39ff14; border-radius: 6px; border: 1px solid #39ff14; font-family: "Ubuntu Mono", "JetBrains Mono", monospace; }
dialog .dialog-action-area, aboutdialog .dialog-action-area { margin: 4px 12px 12px 12px; padding: 4px; background: transparent; border: none; }
dialog .dialog-action-area button, aboutdialog .dialog-action-area button { min-width: 96px; padding: 6px 18px; }
headerbar, .titlebar { background-image: linear-gradient(90deg, #0a160d, #132618); border-bottom: 2px solid #39ff14; color: #ffb000; }
headerbar .title, .titlebar .title { color: #ffb000; font-weight: bold; font-size: 13px; }
frame > border { border: 1px solid #39ff14; border-left: 4px solid #ffb000; border-radius: 4px; background-color: rgba(11, 22, 14, 1.0); padding: 6px; }
frame > label { color: #070d09; font-weight: bold; background-color: #ffb000; border: 1px solid #39ff14; border-radius: 3px; padding: 2px 10px; margin-left: 6px; }
button { border-radius: 4px; border: 1px solid #39ff14; background-image: none; background-color: rgba(16, 34, 21, 1.0); color: #39ff14; font-weight: bold; padding: 5px 12px; }
button:hover { background-color: #39ff14; color: #050a06; }
radiobutton { border-radius: 4px; border: 1px solid rgba(57, 255, 20, 0.45); background-color: rgba(10, 20, 13, 0.9); padding: 5px 11px; margin: 2px; color: #39ff14; }
radiobutton:checked { border-color: #ffb000; background-color: #ffb000; color: #070d09; font-weight: bold; }
radiobutton radio { -gtk-icon-source: none; min-width: 0px; min-height: 0px; opacity: 0; margin: 0px; }
combobox button, entry, textview, textview text { border-radius: 4px; border: 1px solid #39ff14; background-color: #070d09; color: #39ff14; }
menu, .menu, popover { background-color: rgba(7, 13, 9, 1.0); border: 1px solid #39ff14; border-radius: 4px; color: #39ff14; }
menu menuitem:hover, popover modelbutton:hover { background-color: #39ff14; color: #070d09; }
treeview.view { background-color: rgba(7, 13, 9, 1.0); color: #39ff14; border: 1px solid #39ff14; }
treeview.view:selected { background-color: #39ff14; color: #070d09; }
treeview.view header button { background-image: none; background-color: #0d1c11; color: #ffb000; border: 1px solid #39ff14; font-weight: bold; padding: 5px 8px; }
"""

THEMES["Киберпанк"] = b"""
window, window.background { background-color: rgba(7, 8, 14, 1.0); color: #e2e8f0; font-family: "Ubuntu Mono", "JetBrains Mono", monospace; }
dialog .dialog-action-area, aboutdialog .dialog-action-area { margin: 4px 12px 12px 12px; padding: 4px; background: transparent; border: none; }
dialog .dialog-action-area button, aboutdialog .dialog-action-area button { min-width: 96px; padding: 6px 18px; }
headerbar, .titlebar { background-image: linear-gradient(90deg, #13182e, #07080e); border-bottom: 1px solid #ff0055; color: #fcee0a; }
headerbar .title, .titlebar .title { color: #fcee0a; font-weight: bold; }
frame > border { border: 1px solid #ff0055; border-radius: 0px; background-color: rgba(13, 15, 26, 1.0); }
frame > label { color: #fcee0a; font-weight: bold; background-color: rgba(255, 0, 85, 0.22); padding: 2px 8px; border-left: 3px solid #fcee0a; }
button { border-radius: 0px; border: 1px solid #00f0ff; background-image: linear-gradient(to bottom, #13182e, #0b0e1c); color: #00f0ff; font-weight: bold; padding: 5px 10px; }
button:hover { border-color: #fcee0a; color: #fcee0a; }
radiobutton { border-radius: 0px; border: 1px solid rgba(0, 240, 255, 0.45); background-color: rgba(15, 20, 38, 0.9); padding: 4px 10px; margin: 2px; color: #cbd5e1; }
radiobutton:checked { border-color: #fcee0a; background-color: #fcee0a; color: #07080d; font-weight: bold; }
radiobutton radio { -gtk-icon-source: none; min-width: 0px; min-height: 0px; opacity: 0; margin: 0px; }
combobox button, entry, textview, textview text { border-radius: 0px; border: 1px solid #00f0ff; background-color: #090b14; color: #fcee0a; }
menu, .menu, popover { background-color: rgba(7, 8, 14, 1.0); border: 1px solid #ff0055; border-radius: 0px; color: #e2e8f0; }
treeview.view { background-color: rgba(9, 11, 20, 1.0); color: #00f0ff; border: 1px solid #ff0055; }
treeview.view:selected { background-color: #ff0055; color: #fcee0a; }
treeview.view header button { background-image: none; background-color: #13182e; color: #fcee0a; border: 1px solid #ff0055; font-weight: bold; padding: 5px 8px; }
menu menuitem:hover, popover modelbutton:hover { background-color: #ff0055; color: #fcee0a; }
"""

def _read_skin():
    if os.path.exists(SKIN_FILE):
        try:
            s = open(SKIN_FILE, encoding="utf-8").read().strip()
            if s in SKIN_ORDER:
                return s
        except Exception:
            pass
    return "Аврора Pro"

state = {"current": _read_skin()}
_provider = Gtk.CssProvider()

def apply_theme(name, save=False):
    if name not in SKIN_ORDER:
        name = "Аврора Pro"
    state["current"] = name
    if save:
        try:
            os.makedirs(os.path.dirname(SKIN_FILE), exist_ok=True)
            with open(SKIN_FILE, "w", encoding="utf-8") as f:
                f.write(name)
        except Exception:
            pass
    scr = Gdk.Screen.get_default()
    if scr:
        Gtk.StyleContext.remove_provider_for_screen(scr, _provider)
        if name in THEMES:
            _provider.load_from_data(THEMES[name])
            Gtk.StyleContext.add_provider_for_screen(scr, _provider, Gtk.STYLE_PROVIDER_PRIORITY_USER + 60)
    try:
        __import__("update_ui").refresh_mod_banner_theme(name)
    except Exception:
        pass

def inject_skin_menu(menu):
    if getattr(menu, "_skin_ok", False):
        return
    texts = [i.get_label() or "" for i in menu.get_children() if hasattr(i, "get_label")]
    if not any(x in t for t in texts for x in ("Интервал", "Інтервал", "Refresh", "Interwał", "Aktualisierungs", "Intervalle", "Intervalo", "Intervallo", "刷新", "更新間隔", "программе", "програму", "About", "O programie", "Über", "À propos", "Acerca", "Sobre", "Informazioni", "关于", "について")):
        return
    menu._skin_ok = True
    import lang_ui
    cur = state["current"]
    mi = Gtk.MenuItem(label="🎨 " + lang_ui._map_text("Interface Skin"))
    sub = Gtk.Menu()
    grp = None
    for sk in SKIN_ORDER:
        it = Gtk.RadioMenuItem(label=lang_ui._map_text(sk), group=grp)
        if grp is None:
            grp = it
        it.set_active(sk == cur)
        it.connect("activate", lambda w, s=sk: apply_theme(s, save=True))
        sub.append(it)
    mi.set_submenu(sub)
    menu.insert(mi, 1)
    mi.show_all()

def _tick():
    import lang_ui, update_ui
    for win in Gtk.Window.list_toplevels():
        if not getattr(win, "_rgba_ok", False):
            scr = win.get_screen()
            if scr and scr.is_composited() and scr.get_rgba_visual():
                pass
            if win.__class__.__name__ == "ToolWindow": win.set_title(f"auto-cpufreq mod by VanSerhii (v{__import__('update_ui').MOD_VERSION})")
            try: win.set_icon_from_file("/usr/share/pixmaps/auto-cpufreq-full.png")
            except Exception: pass
            win._rgba_ok = True
            apply_theme(state["current"], save=False)
        st = [win]
        while st:
            w = st.pop()
            if isinstance(w, Gtk.MenuButton) and w.get_popup():
                pop = w.get_popup()
                inject_skin_menu(pop)
                lang_ui.inject_lang_menu(pop)
                update_ui.inject_update_menu(pop)
                lang_ui.decorate_main_menu(pop)
            elif isinstance(w, Gtk.Menu):
                inject_skin_menu(w)
                lang_ui.inject_lang_menu(w)
                update_ui.inject_update_menu(w)
                lang_ui.decorate_main_menu(w)
            if hasattr(w, "get_children"):
                st.extend(w.get_children())
    return True

apply_theme(state["current"], save=False)
GLib.timeout_add(300, _tick)

def _reapply_saved_after_app_init():
    sk = _read_skin()
    state["current"] = sk
    apply_theme(sk, save=False)
    return False

GLib.timeout_add(650, _reapply_saved_after_app_init)

def apply_theme(name, save=False):
    if name not in SKIN_ORDER:
        name = "Аврора Pro"
    state["current"] = name
    if save:
        try:
            os.makedirs(os.path.dirname(SKIN_FILE), exist_ok=True)
            with open(SKIN_FILE, "w", encoding="utf-8") as f:
                f.write(name)
        except Exception:
            pass
    scr = Gdk.Screen.get_default()
    if scr:
        global _provider
        try:
            Gtk.StyleContext.remove_provider_for_screen(scr, _provider)
        except Exception:
            pass
        if name in THEMES:
            _provider = Gtk.CssProvider()
            _provider.load_from_data(THEMES[name])
            Gtk.StyleContext.add_provider_for_screen(scr, _provider, Gtk.STYLE_PROVIDER_PRIORITY_USER + 100)
    try:
        __import__("update_ui").refresh_mod_banner_theme(name)
    except Exception:
        pass

GLib.timeout_add(750, lambda: (apply_theme(_read_skin(), save=False), False)[1])

def _enforce_saved_skin_on_window():
    sk = _read_skin()
    state["current"] = sk
    for w in Gtk.Window.list_toplevels():
        if isinstance(w, Gtk.Window) and getattr(w, "_applied_init_skin", "") != sk:
            w._applied_init_skin = sk
            apply_theme(sk, save=False)
            if sk in THEMES:
                p_win = Gtk.CssProvider()
                p_win.load_from_data(THEMES[sk])
                w.get_style_context().add_provider(p_win, Gtk.STYLE_PROVIDER_PRIORITY_USER + 200)
    return True

GLib.timeout_add(400, _enforce_saved_skin_on_window)

def _refresh_skin_checks(sub):
    cur = state["current"]
    import lang_ui
    for child in sub.get_children():
        sk = getattr(child, "_sk_id", None)
        if sk:
            mark = "✓ " if sk == cur else "    "
            child.set_label(mark + lang_ui._map_text(sk))
            lbl_w = child.get_child()
            if lbl_w:
                lbl_w.set_markup(f"<span foreground='#f8fafc'>{mark}{lang_ui._map_text(sk)}</span>")

def inject_skin_menu(menu):
    if getattr(menu, "_skin_ok_v5", False):
        return
    texts = [i.get_label() or "" for i in menu.get_children() if hasattr(i, "get_label")]
    if not any(x in t for t in texts for x in ("Интервал", "Інтервал", "Refresh", "Interwał", "Aktualisierungs", "Intervalle", "Intervalo", "Intervallo", "刷新", "更新間隔", "программе", "програму", "About", "O programie", "Über", "À propos", "Acerca", "Sobre", "Informazioni", "关于", "について")):
        return
    for old_it in list(menu.get_children()):
        if hasattr(old_it, "get_label") and (old_it.get_label() or "").startswith("🎨 "):
            menu.remove(old_it)
    menu._skin_ok_v5 = True

    import lang_ui
    mi = Gtk.MenuItem(label="🎨 " + lang_ui._map_text("Interface Skin"))
    sub = Gtk.Menu()
    for sk in SKIN_ORDER:
        it = Gtk.MenuItem(label="")
        it._sk_id = sk
        it.connect("activate", lambda w, s=sk, sb=sub: (apply_theme(s, save=True), _refresh_skin_checks(sb)))
        sub.append(it)
    _refresh_skin_checks(sub)
    sub.connect('show', lambda sb: (sb.show_all(), _refresh_skin_checks(sb)))
    mi.set_submenu(sub)
    menu.insert(mi, 1)
    mi.show_all()

_EXTRA_SKIN_CSS = {
    "Fallout (Pip-Boy)": b"""
        messagedialog, messagedialog .background, dialog, dialog .background { background-color: #070d09; color: #39ff14; border: 2px solid #39ff14; }
        notebook, notebook stack { background-color: rgba(10, 20, 13, 1.0); border: 1px solid #39ff14; border-radius: 4px; color: #39ff14; }
        notebook header { background-color: #070d09; border-bottom: 1px solid #39ff14; }
        notebook tab { background-color: #0c1910; color: #39ff14; border: 1px solid rgba(57,255,20,0.4); border-radius: 4px 4px 0 0; padding: 5px 10px; margin-right: 2px; }
        notebook tab:checked { background-color: #ffb000; color: #070d09; font-weight: bold; border-color: #ffb000; }
    """,
    "Киберпанк": b"""
        messagedialog, messagedialog .background, dialog, dialog .background { background-color: #07080e; color: #e2e8f0; border: 2px solid #ff0055; }
        notebook, notebook stack { background-color: rgba(13, 15, 26, 1.0); border: 1px solid #ff0055; border-radius: 0px; color: #e2e8f0; }
        notebook header { background-color: #07080e; border-bottom: 1px solid #ff0055; }
        notebook tab { background-color: #13182e; color: #00f0ff; border: 1px solid #00f0ff; border-radius: 0px; padding: 5px 10px; margin-right: 2px; }
        notebook tab:checked { background-color: #fcee0a; color: #07080e; font-weight: bold; border-color: #fcee0a; }
    """,
    "Рубин": b"""
        messagedialog, messagedialog .background, dialog, dialog .background { background-color: #161013; color: #fef2f2; border: 1px solid #ef4444; }
        notebook, notebook stack { background-color: rgba(26, 18, 22, 1.0); border: 1px solid rgba(239,68,68,0.45); border-radius: 12px; color: #fef2f2; }
        notebook header { background-color: #140a0d; border-bottom: 1px solid rgba(239,68,68,0.35); }
        notebook tab { background-color: #26161b; color: #fca5a5; border-radius: 8px 8px 0 0; padding: 5px 10px; margin-right: 2px; }
        notebook tab:checked { background-image: linear-gradient(135deg, #dc2626, #991b1b); color: #ffffff; font-weight: bold; }
    """,
    "Матрица": b"""
        messagedialog, messagedialog .background, dialog, dialog .background { background-color: #081410; color: #ecfdf5; border: 1px solid #10b981; }
        notebook, notebook stack { background-color: rgba(10, 25, 20, 1.0); border: 1px solid rgba(16,185,129,0.45); border-radius: 12px; color: #ecfdf5; }
        notebook header { background-color: #06100c; border-bottom: 1px solid rgba(16,185,129,0.35); }
        notebook tab { background-color: #102820; color: #6ee7b7; border-radius: 8px 8px 0 0; padding: 5px 10px; margin-right: 2px; }
        notebook tab:checked { background-image: linear-gradient(135deg, #059669, #0d9488); color: #ffffff; font-weight: bold; }
    """,
    "_DEFAULT": b"""
        messagedialog, messagedialog .background, dialog, dialog .background { background-color: #0f172a; color: #f8fafc; border: 1px solid rgba(56,189,248,0.45); }
        notebook, notebook stack { background-color: rgba(15, 23, 42, 1.0); border: 1px solid rgba(56,189,248,0.35); border-radius: 12px; color: #f8fafc; }
        notebook header { background-color: #0b1120; border-bottom: 1px solid rgba(56,189,248,0.28); }
        notebook tab { background-color: #1e293b; color: #cbd5e1; border-radius: 8px 8px 0 0; padding: 5px 10px; margin-right: 2px; }
        notebook tab:checked { background-image: linear-gradient(135deg, #0284c7, #7c3aed); color: #ffffff; font-weight: bold; }
    """
}

for _sk_name in list(THEMES.keys()):
    THEMES[_sk_name] += _EXTRA_SKIN_CSS.get(_sk_name, _EXTRA_SKIN_CSS["_DEFAULT"])

apply_theme(state["current"], save=False)

import hidpi_ui



_ACCENT_BY_SKIN = {
    "Fallout (Pip-Boy)": ("#39ff14", "#070d09"),
    "Матрица":           ("#059669", "#ffffff"),
    "Киберпанк":         ("#ff0055", "#ffffff"),
    "Рубин":             ("#dc2626", "#ffffff"),
    "Карбон":            ("#e11d48", "#ffffff"),
    "Неон":              ("#00d2ff", "#070d1a"),
    "Сапфир":            ("#0284c7", "#ffffff"),
    "Модерн":            ("#0284c7", "#ffffff"),
    "Аврора Pro":        ("#0284c7", "#ffffff"),
    "Стандарт":          ("#2563eb", "#ffffff"),
}

for _sn in list(THEMES.keys()):
    _ac, _fg = _ACCENT_BY_SKIN.get(_sn, ("#0284c7", "#ffffff"))
    THEMES[_sn] = (
        f"@define-color theme_selected_bg_color {_ac};\n"
        f"@define-color theme_unfocused_selected_bg_color {_ac};\n"
        f"@define-color accent_bg_color {_ac};\n"
        f"@define-color accent_color {_ac};\n"
    ).encode("utf-8") + THEMES[_sn] + f"""
        menu *, .menu *, menuitem * {{ transition-duration: 0ms; }}
        menu menuitem:hover, .menu menuitem:hover,
        menu > menuitem:hover, .menu > menuitem:hover,
        menuitem:hover, menuitem:selected {{
            background-color: {_ac};
            background-image: none;
            color: {_fg};
        }}
        menu menuitem:hover label, .menu menuitem:hover label,
        menuitem:hover label, menuitem:selected label {{
            color: {_fg};
        }}
    """.encode("utf-8")

apply_theme(state["current"], save=False)


for _sn in list(THEMES.keys()):
    THEMES[_sn] += b"""
        menu, .menu, menu menu, .menu .menu {
            background-color: #111827;
            color: #f8fafc;
            border: 1px solid rgba(148, 163, 184, 0.35);
        }
        menu menuitem, .menu menuitem,
        menu menu menuitem, .menu .menu menuitem {
            color: #f8fafc;
        }
        menu menuitem label, .menu menuitem label,
        menu menu menuitem label, .menu .menu menuitem label {
            color: #f8fafc;
        }
    """
apply_theme(state["current"], save=False)


def _force_bright_submenus():
    try:
        from gi.repository import Gdk
        rgba_fg = Gdk.RGBA(0.97, 0.98, 1.0, 1.0)
        _sk_bg = {
            "Fallout (Pip-Boy)": (0.03, 0.07, 0.04, 0.98),
            "Матрица":           (0.03, 0.09, 0.07, 0.98),
            "Киберпанк":         (0.05, 0.06, 0.11, 0.98),
            "Рубин":             (0.10, 0.05, 0.07, 0.98),
            "Карбон":            (0.09, 0.06, 0.08, 0.98),
            "Неон":              (0.05, 0.07, 0.14, 0.98),
            "Сапфир":            (0.05, 0.09, 0.18, 0.98),
            "Модерн":            (0.06, 0.09, 0.16, 0.98),
            "Аврора Pro":        (0.04, 0.06, 0.12, 0.98),
            "Стандарт":          (0.11, 0.13, 0.17, 0.98),
        }.get(state.get("current", "Аврора Pro"), (0.06, 0.09, 0.16, 0.98))
        rgba_bg = Gdk.RGBA(*_sk_bg)
        for win in Gtk.Window.list_toplevels():
            st = [win]
            while st:
                w = st.pop()
                if isinstance(w, Gtk.Menu):
                    w.override_background_color(Gtk.StateFlags.NORMAL, rgba_bg)
                    for item in w.get_children():
                        item.override_color(Gtk.StateFlags.NORMAL, rgba_fg)
                        sub = item.get_submenu() if hasattr(item, "get_submenu") else None
                        if isinstance(sub, Gtk.Menu):
                            sub.override_background_color(Gtk.StateFlags.NORMAL, rgba_bg)
                            for sub_it in sub.get_children():
                                sub_it.override_color(Gtk.StateFlags.NORMAL, rgba_fg)
                                st2 = [sub_it]
                                while st2:
                                    c = st2.pop()
                                    if isinstance(c, Gtk.Label):
                                        c.override_color(Gtk.StateFlags.NORMAL, rgba_fg)
                                        raw = c.get_text() or ""
                                        if raw.strip():
                                            c.set_markup(f"<span foreground='#f8fafc'>{GLib.markup_escape_text(raw)}</span>")
                                    if hasattr(c, "get_children"):
                                        st2.extend(c.get_children())
                if hasattr(w, "get_children"):
                    st.extend(w.get_children())
    except Exception:
        pass
    return True

GLib.timeout_add(250, _force_bright_submenus)


_seam_fix_prov = Gtk.CssProvider()
_seam_fix_prov.load_from_data(b"""
    window, window.background, window.csd, dialog, dialog.background {
        background-color: #0b0f17;
        border-radius: 0px;
    }
    headerbar, .titlebar {
        margin: 0px;
        border-bottom-width: 0px;
        box-shadow: none;
    }
    window > box, dialog > box, .dialog-vbox {
        margin-top: 0px;
        padding-top: 0px;
        background-color: transparent;
    }
""")
try:
    _scr = Gdk.Screen.get_default()
    if _scr:
        Gtk.StyleContext.add_provider_for_screen(_scr, _seam_fix_prov, Gtk.STYLE_PROVIDER_PRIORITY_USER + 600)
except Exception:
    pass
