import subprocess
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib

_compact_css = Gtk.CssProvider()
_compact_css.load_from_data(b"""
    window { font-size: 11px; }
    frame > border { padding: 2px 4px; margin: 1px; }
    frame > label { font-size: 12px; padding: 0 4px; }
    button { padding: 2px 6px; min-height: 22px; }
    radiobutton, checkbutton { padding: 1px 2px; min-height: 20px; }
    treeview.view { font-size: 11px; }
    treeview.view header button { padding: 2px 4px; min-height: 20px; }
""")

_done = {"css": False, "resized": False}

def _make_compact():
    scr = Gdk.Screen.get_default()
    if not _done["css"] and scr:
        Gtk.StyleContext.add_provider_for_screen(scr, _compact_css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 120)
        _done["css"] = True

    for win in Gtk.Window.list_toplevels():
        if isinstance(win, Gtk.Window) and not isinstance(win, Gtk.Menu):
            t = win.get_title() or ""
            if "auto-cpufreq" in t.lower() and not isinstance(win, Gtk.AboutDialog):
                if not _done["resized"]:
                    win.set_default_size(1010, 560)
                    win.resize(1010, 560)
                    _done["resized"] = True
                stack = [win]
                while stack:
                    w = stack.pop()
                    if isinstance(w, Gtk.Box):
                        if w.get_spacing() > 6:
                            w.set_spacing(4)
                        if w.get_margin_top() > 4:
                            w.set_margin_top(2)
                        if w.get_margin_bottom() > 4:
                            w.set_margin_bottom(2)
                    elif isinstance(w, Gtk.Grid):
                        if w.get_row_spacing() > 4:
                            w.set_row_spacing(3)
                        if w.get_column_spacing() > 8:
                            w.set_column_spacing(6)
                    if hasattr(w, "get_children"):
                        stack.extend(w.get_children())
    return not (_done["css"] and _done["resized"])

def _open_repo_url(*args):
    subprocess.Popen(["xdg-open", "https://github.com/AdnanHodzic/auto-cpufreq"])
    return True

def _rename_app():
    URL = "https://github.com/AdnanHodzic/auto-cpufreq"
    for win in Gtk.Window.list_toplevels():
        if isinstance(win, Gtk.Window) and not isinstance(win, Gtk.Menu):
            t = win.get_title() or ""
            if t == "auto-cpufreq":
                win.set_title("auto-cpufreq mod by VanSerhii")
            if isinstance(win, Gtk.AboutDialog):
                if win.get_program_name() == "auto-cpufreq":
                    win.set_program_name("auto-cpufreq mod by VanSerhii")
                _orig_notes = {
                    "Статистика процессора": "Оригинальный проект автора находится здесь:",
                    "Статистика процесора": "Оригінальний проєкт автора знаходиться тут:",
                    "Statystyki procesora": "Oryginalny projekt autora znajduje się tutaj:",
                    "CPU-Statistiken": "Das Originalprojekt des Autors befindet sich hier:",
                    "Statistiques CPU": "Le projet original de l'auteur se trouve ici :",
                    "Estadísticas de CPU": "El proyecto original del autor se encuentra aquí:",
                    "Estatísticas da CPU": "O projeto original do autor está localizado aqui:",
                    "Statistiche CPU": "Il progetto originale dell'autore si trova qui:",
                    "处理器统计": "原作者项目地址：",
                    "CPU統計": "オリジナル作者のプロジェクトはこちら:",
                }
                try:
                    _pr = __import__("lang_ui")._map_text("CPU Statistics")
                    _note = _orig_notes.get(_pr, "Original author's project is located here:")
                except Exception:
                    _note = "Original author's project is located here:"
                if win.get_comments() != _note:
                    win.set_comments(_note)
                win.set_website(URL)
                win.set_website_label(URL)
                if not getattr(win, "_url_hooked", False):
                    win._url_hooked = True
                    win.connect("activate-link", _open_repo_url)

        stack = [win]
        while stack:
            w = stack.pop()
            if isinstance(w, Gtk.Label):
                txt = w.get_text()
                if txt == "auto-cpufreq":
                    w.set_text("auto-cpufreq mod by VanSerhii")

                elif "github.com" in txt and not getattr(w, "_link_hooked", False):
                    w._link_hooked = True
                    w.set_use_markup(True)
                    _orig_notes = {
                        "Статистика процессора": "Оригинальный проект автора находится здесь:",
                        "Статистика процесора": "Оригінальний проєкт автора знаходиться тут:",
                        "Statystyki procesora": "Oryginalny projekt autora znajduje się tutaj:",
                        "CPU-Statistiken": "Das Originalprojekt des Autors befindet sich hier:",
                        "Statistiques CPU": "Le projet original de l'auteur se trouve ici :",
                        "Estadísticas de CPU": "El proyecto original del autor se encuentra aquí:",
                        "Estatísticas da CPU": "O projeto original do autor está localizado aqui:",
                        "Statistiche CPU": "Il progetto originale dell'autore si trova qui:",
                        "处理器统计": "原作者项目地址：",
                        "CPU統計": "オリジナル作者のプロジェクトはこちら:",
                    }
                    try:
                        _pr = __import__("lang_ui")._map_text("CPU Statistics")
                        _note = _orig_notes.get(_pr, "Original author's project is located here:")
                    except Exception:
                        _note = "Original author's project is located here:"
                    w.set_markup(f"<span size='small' foreground='#94a3b8'>{_note}</span>\n<a href=\"{URL}\">{URL}</a>")
                    w.set_justify(Gtk.Justification.CENTER)
                    w.set_halign(Gtk.Align.CENTER)
                    w.connect("activate-link", _open_repo_url)
            if hasattr(w, "get_children"):
                stack.extend(w.get_children())
    return True

GLib.timeout_add(200, _make_compact)
GLib.timeout_add(400, _rename_app)




