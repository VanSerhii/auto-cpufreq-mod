import os, re, json, threading, urllib.request, subprocess
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib

MOD_VERSION = "3.2.0-11"
BACKUP_DIR = "/var/tmp/auto-cpufreq-mod-backup"
CFG_REPO = "/var/tmp/auto-cpufreq-repo.txt"
CFG_AUTOCHK = "/var/tmp/auto-cpufreq-autochk.txt"
SL = chr(47)

state = {"repo": "VanSerhii" + SL + "auto-cpufreq-mod", "auto_check": True, "has_update": False, "latest_tag": ""}

if os.path.exists(CFG_REPO):
    try:
        r = open(CFG_REPO, encoding="utf-8").read().strip()
        if SL in r: state["repo"] = r
    except Exception: pass

if os.path.exists(CFG_AUTOCHK):
    try:
        state["auto_check"] = (open(CFG_AUTOCHK, encoding="utf-8").read().strip() != "0")
    except Exception: pass

def save_settings(repo, auto_chk):
    state["repo"] = repo.strip()
    state["auto_check"] = bool(auto_chk)
    try:
        open(CFG_REPO, "w", encoding="utf-8").write(state["repo"])
        os.chmod(CFG_REPO, 0o666)
        open(CFG_AUTOCHK, "w", encoding="utf-8").write("1" if auto_chk else "0")
        os.chmod(CFG_AUTOCHK, 0o666)
    except Exception: pass

def fetch_github_release(repo_slug):
    web_base = "https:" + SL + SL + "github.com" + SL + repo_slug
    req = urllib.request.Request(web_base + SL + "releases" + SL + "latest", headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=8) as resp:
        final_url = resp.geturl()
        html = resp.read().decode("utf-8", errors="ignore")
        tag = ""
        if SL + "tag" + SL in final_url:
            tag = final_url.split(SL + "tag" + SL).pop().lstrip("v").strip()
        if not tag:
            m = re.search(r"/releases/tag/v?([^\"'<>/]+)", html)
            if m: tag = m.group(1).strip()
        deb_url = ""
        m_deb = re.search(r"href='([^']+\.deb)'|href=\"([^\"]+\.deb)\"", html)
        if m_deb:
            rel = m_deb.group(1) or m_deb.group(2)
            deb_url = rel if rel.startswith("http") else ("https:" + SL + SL + "github.com" + rel)
        return tag, "", deb_url

def silent_startup_check():
    if not state["auto_check"] or SL not in state["repo"]:
        return False
    def _worker():
        try:
            tag, _, _ = fetch_github_release(state["repo"])
            if tag and tag != MOD_VERSION:
                state["has_update"] = True
                state["latest_tag"] = tag
                GLib.idle_add(_refresh_menu_badge)
        except Exception:
            pass
    threading.Thread(target=_worker, daemon=True).start()
    return False

_menu_item_ref = None
def _refresh_menu_badge():
    if _menu_item_ref is not None:
        import lang_ui
        base = lang_ui._map_text("Updates")
        if state["has_update"]:
            _menu_item_ref.set_label(f"🔄 {base} (v{state['latest_tag']}!)")
        else:
            _menu_item_ref.set_label(f"🔄 {base}")
    return False

def open_update_dialog(parent_win=None):
    import lang_ui
    tr = lang_ui._map_text
    dlg = Gtk.Dialog(title=tr("Updates"), transient_for=parent_win, flags=0)
    dlg.set_default_size(550, 430)
    box = dlg.get_content_area()
    box.set_spacing(10)
    box.set_border_width(14)

    hdr = Gtk.Label()
    hdr.set_markup(f'<span size="large"><b>auto-cpufreq mod by VanSerhii</b></span>  <span foreground="#00f0ff"><b>v{MOD_VERSION}</b></span>')
    hdr.set_halign(Gtk.Align.START)
    box.pack_start(hdr, False, False, 0)

    repo_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    repo_lbl = Gtk.Label(label="GitHub (user/repo):")
    repo_entry = Gtk.Entry()
    repo_entry.set_text(state["repo"])
    repo_entry.set_hexpand(True)
    btn_save = Gtk.Button(label="💾 " + tr("Save"))
    repo_box.pack_start(repo_lbl, False, False, 0)
    repo_box.pack_start(repo_entry, True, True, 0)
    repo_box.pack_start(btn_save, False, False, 0)
    box.pack_start(repo_box, False, False, 0)

    chk_auto = Gtk.CheckButton(label=tr("Silent update check on startup"))
    chk_auto.set_active(state["auto_check"])
    box.pack_start(chk_auto, False, False, 0)

    tv = Gtk.TextView()
    tv.set_editable(False)
    tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
    buf = tv.get_buffer()
    scr = Gtk.ScrolledWindow()
    scr.set_min_content_height(150)
    scr.add(tv)
    box.pack_start(scr, True, True, 0)

    def _log(msg):
        GLib.idle_add(lambda: buf.insert(buf.get_end_iter(), msg + "\n"))

    btn_save.connect("clicked", lambda _: (save_settings(repo_entry.get_text(), chk_auto.get_active()), _log(tr("Settings saved."))))
    chk_auto.connect("toggled", lambda w: save_settings(repo_entry.get_text(), w.get_active()))

    gh_url = "https:" + SL + SL + "github.com" + SL + state["repo"]
    _log(f"{tr('Current mod version:')} v{MOD_VERSION}")
    _log(f"{tr('Target repository:')} {gh_url}")

    act_grid = Gtk.Grid(column_spacing=8, row_spacing=8)
    act_grid.set_column_homogeneous(True)
    btn_chk_mod = Gtk.Button(label="🔍 " + tr("Check Mod Updates"))
    btn_inst_mod = Gtk.Button(label="⬇️ " + tr("Install .deb Update"))
    btn_inst_mod.set_sensitive(False)
    btn_chk_up = Gtk.Button(label="🌐 " + tr("Check Upstream Core"))
    btn_upg_up = Gtk.Button(label="⚡ " + tr("Upgrade Core (Keep Mod)"))
    btn_bak = Gtk.Button(label="📦 " + tr("Backup / Restore Mod"))
    btn_rest = Gtk.Button(label="♻️ " + tr("Restore Mod Backup"))
    btn_rest.set_sensitive(os.path.exists(BACKUP_DIR))

    act_grid.attach(btn_chk_mod, 0, 0, 1, 1)
    act_grid.attach(btn_inst_mod, 1, 0, 1, 1)
    act_grid.attach(btn_chk_up, 0, 1, 1, 1)
    act_grid.attach(btn_upg_up, 1, 1, 1, 1)
    btn_restart = Gtk.Button(label="🔄 " + tr("Restart Program"))
    btn_restart.set_sensitive(False)
    act_grid.attach(btn_bak, 0, 2, 1, 1)
    act_grid.attach(btn_rest, 1, 2, 1, 1)
    act_grid.attach(btn_restart, 0, 3, 2, 1)
    box.pack_start(act_grid, False, False, 0)

    deb_link = {"url": ""}

    def _run_pkexec(args, on_done=None):
        def _w():
            try:
                proc = subprocess.Popen(["pkexec"] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                for line in proc.stdout:
                    _log(line.rstrip())
                rc = proc.wait()
                if rc == 0 and on_done:
                    GLib.idle_add(on_done)
            except Exception as e:
                _log(f"Error: {e}")
        threading.Thread(target=_w, daemon=True).start()

    def _on_chk_mod(_):
        save_settings(repo_entry.get_text(), chk_auto.get_active())
        _log(f"{tr('Checking releases for')} {state['repo']}...")
        def _w():
            try:
                tag, body, d_url = fetch_github_release(state["repo"])
                if not tag:
                    _log(tr("No releases published yet."))
                elif tag == MOD_VERSION:
                    _log(f"{tr('Latest mod version is installed')} (v{MOD_VERSION}).")
                else:
                    _log(f"{tr('New mod version available:')} v{tag}")
                    if d_url:
                        deb_link["url"] = d_url
                        GLib.idle_add(lambda: btn_inst_mod.set_sensitive(True))
            except Exception as e:
                _log(f"{tr('Repository not created yet or unreachable:')} {e}")
        threading.Thread(target=_w, daemon=True).start()

    def _on_inst_mod(_):
        url = deb_link["url"]
        if not url: return
        def _w():
            try:
                dst = "/tmp/auto-cpufreq-mod-update.deb"
                urllib.request.urlretrieve(url, dst)
                subprocess.Popen(["pkexec", "apt", "install", "-y", dst])
            except Exception as e:
                _log(f"Error: {e}")
        threading.Thread(target=_w, daemon=True).start()

    def _on_chk_up(_):
        _log(tr("Checking upstream AdnanHodzic/auto-cpufreq..."))
        def _w():
            try:
                tag, _, _ = fetch_github_release("AdnanHodzic" + SL + "auto-cpufreq")
                _log(f"{tr('Latest upstream version on GitHub:')} v{tag}")
            except Exception as e:
                _log(f"Error: {e}")
        threading.Thread(target=_w, daemon=True).start()

    def _on_upg_up(_):
        _log(tr("Starting smart core upgrade..."))
        _run_pkexec(["/usr/local/bin/upgrade-upstream-core"], lambda: (btn_rest.set_sensitive(True), btn_restart.set_sensitive(True)))

    def _on_bak(_):
        _run_pkexec(["/usr/local/bin/upgrade-upstream-core", "--backup-only"], lambda: btn_rest.set_sensitive(True))

    def _on_rest(_):
        _log(tr("Restoring mod from backup..."))
        _run_pkexec(["/usr/local/bin/upgrade-upstream-core", "--restore-only"], lambda: btn_restart.set_sensitive(True))

    def _on_restart(_):
        subprocess.Popen(["bash", "-c", "sleep 0.6 && /opt/auto-cpufreq/current/venv/bin/auto-cpufreq-gtk >/dev/null 2>&1 &"])
        os._exit(0)

    btn_chk_mod.connect("clicked", _on_chk_mod)
    btn_inst_mod.connect("clicked", _on_inst_mod)
    btn_chk_up.connect("clicked", _on_chk_up)
    btn_upg_up.connect("clicked", _on_upg_up)
    btn_bak.connect("clicked", _on_bak)
    btn_rest.connect("clicked", _on_rest)
    btn_restart.connect("clicked", _on_restart)

    dlg.show_all()

def inject_update_menu(menu):
    global _menu_item_ref
    if getattr(menu, "_upd_injected", False):
        return
    texts = [i.get_label() or "" for i in menu.get_children() if hasattr(i, "get_label")]
    if not any("Интервал" in t or "Refresh" in t or "программе" in t or "About" in t or "Скин" in t for t in texts):
        return
    menu._upd_injected = True
    import lang_ui
    item = Gtk.MenuItem(label=f"🔄 {lang_ui._map_text('Updates')}")
    item.connect("activate", lambda _: open_update_dialog(menu.get_toplevel() if isinstance(menu.get_toplevel(), Gtk.Window) else None))
    menu.insert(item, max(0, len(menu.get_children()) - 1))
    item.show()
    _menu_item_ref = item
    _refresh_menu_badge()

GLib.timeout_add_seconds(8, silent_startup_check)

def refresh_mod_banner_theme(skin_name):
    is_fallout = ("Fallout" in (skin_name or ""))
    for win in Gtk.Window.list_toplevels():
        st = [win]
        while st:
            w = st.pop()
            if isinstance(w, Gtk.Label) and "VanSerhii" in (w.get_text() or ""):
                txt = w.get_text()
                if is_fallout:
                    w.set_markup(f'<span background="#142b19" foreground="#ffb000" weight="bold">  ☢ {txt}  </span>')
                else:
                    w.set_markup(f'<span foreground="#38bdf8" weight="bold">{txt}</span>')
            if hasattr(w, "get_children"):
                st.extend(w.get_children())

GLib.timeout_add(450, lambda: (refresh_mod_banner_theme(__import__("theme_ui").state.get("current", "")), False)[1])

def _patch_about_version():
    for w in Gtk.Window.list_toplevels():
        if False and isinstance(w, Gtk.AboutDialog):
            cur_v = w.get_version() or ""
            if MOD_VERSION not in cur_v:
                w.set_version(f"{MOD_VERSION} (Core {cur_v})" if cur_v else MOD_VERSION)
    return True

GLib.timeout_add(300, _patch_about_version)

def _patch_about_version():
    for w in Gtk.Window.list_toplevels():
        if False and isinstance(w, Gtk.AboutDialog):
            cur_v = w.get_version() or ""
            if MOD_VERSION not in cur_v:
                w.set_version(f"v{MOD_VERSION} (Core {cur_v})" if cur_v else f"v{MOD_VERSION}")
        elif isinstance(w, Gtk.Dialog):
            st = [w]
            while st:
                ch = st.pop()
                if isinstance(ch, Gtk.Label) and (ch.get_text() or "").strip() == "3.2.0":
                    ch.set_text(f"v{MOD_VERSION} (Core 3.2.0)")
                if hasattr(ch, "get_children"):
                    st.extend(ch.get_children())
    return True
