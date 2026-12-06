import os, time, signal
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib, Pango

_prev_proc_ticks = {}
_prev_total_ticks = 0

def _read_total_ticks():
    try:
        parts = open("/proc/stat").readline().split()[1:]
        return sum(int(x) for x in parts)
    except Exception:
        return 0

def _get_live_top5():
    global _prev_proc_ticks, _prev_total_ticks
    tot_now = _read_total_ticks()
    dt_tot = max(1, tot_now - _prev_total_ticks)
    cur_ticks = {}
    res = []
    my_pid = os.getpid()

    for pid_s in os.listdir("/proc"):
        if not pid_s.isdigit():
            continue
        pid = int(pid_s)
        if pid <= 2 or pid == my_pid:
            continue
        try:
            st = open(f"/proc/{pid}/stat", errors="ignore").read()
            rparen = st.rfind(")")
            comm = st[st.find("(") + 1:rparen]
            if comm.startswith("auto-cpufreq") or comm.startswith("kworker") or comm.startswith("irq/") or comm.startswith("migration") or comm.startswith("rcu_"):
                continue
            fields = st[rparen + 2:].split()
            utime, stime = int(fields[11]), int(fields[12])
            rss_pages = int(fields[21])
            if rss_pages <= 0:
                continue
            pticks = utime + stime
            cur_ticks[pid] = pticks

            if _prev_total_ticks > 0 and pid in _prev_proc_ticks:
                dp = max(0, pticks - _prev_proc_ticks[pid])
                cpu_pct = (dp / float(dt_tot)) * 100.0
                ram_mb = (rss_pages * 4096) // (1024 * 1024)
                res.append((pid, cpu_pct, ram_mb, comm))
        except Exception:
            continue

    _prev_proc_ticks = cur_ticks
    _prev_total_ticks = tot_now
    res.sort(key=lambda x: (x[1], x[2]), reverse=True)
    return res[:5]


_TOP5_I18N = {
    "Русский": {
        "menu": "🔥 Топ-5 процессов (ЦП)", "win": "🔥 Топ-5 процессов (ЦП)", "kill": "✖ Завершить",
        "cols": ("№", "Программа (PID)", "ЦП (%)", "Память", "Действие", "Обновляется каждые 2 сек · Реальная мгновенная нагрузка приложений на все ядра.")
    },
    "Українська": {
        "menu": "🔥 Топ-5 процесів (ЦП)", "win": "🔥 Топ-5 процесів (ЦП)", "kill": "✖ Завершити",
        "cols": ("№", "Програма (PID)", "ЦП (%)", "Пам'ять", "Дія", "Оновлюється кожні 2 сек · Реальне миттєве навантаження програм на всі ядра.")
    },
    "Polski": {
        "menu": "🔥 Top 5 procesów (CPU)", "win": "🔥 Top 5 procesów (CPU)", "kill": "✖ Zakończ",
        "cols": ("Nr", "Program (PID)", "CPU (%)", "Pamięć", "Akcja", "Odświeżanie co 2 s · Rzeczywiste bieżące obciążenie aplikacji na wszystkie rdzenie.")
    },
    "Deutsch": {
        "menu": "🔥 Top-5-Prozesse (CPU)", "win": "🔥 Top-5-Prozesse (CPU)", "kill": "✖ Beenden",
        "cols": ("Nr", "Programm (PID)", "CPU (%)", "RAM", "Aktion", "Aktualisierung alle 2 Sek. · Echtzeit-CPU-Last der Anwendungen über alle Kerne.")
    },
    "Français": {
        "menu": "🔥 Top 5 des processus (CPU)", "win": "🔥 Top 5 des processus (CPU)", "kill": "✖ Terminer",
        "cols": ("N°", "Application (PID)", "CPU (%)", "Mémoire", "Action", "Actualisation toutes les 2 s · Charge CPU instantanée réelle sur tous les cœurs.")
    },
    "Español": {
        "menu": "🔥 Top 5 procesos (CPU)", "win": "🔥 Top 5 procesos (CPU)", "kill": "✖ Finalizar",
        "cols": ("N.º", "Aplicación (PID)", "CPU (%)", "Memoria", "Acción", "Se actualiza cada 2 s · Carga instantánea real de aplicaciones en todos los núcleos.")
    },
    "Português": {
        "menu": "🔥 Top 5 processos (CPU)", "win": "🔥 Top 5 processos (CPU)", "kill": "✖ Terminar",
        "cols": ("N.º", "Aplicação (PID)", "CPU (%)", "Memória", "Ação", "Atualizado a cada 2 s · Carga instantânea real das aplicações em todos os núcleos.")
    },
    "Italiano": {
        "menu": "🔥 Top 5 processi (CPU)", "win": "🔥 Top 5 processi (CPU)", "kill": "✖ Termina",
        "cols": ("N.", "Applicazione (PID)", "CPU (%)", "Memoria", "Azione", "Aggiornamento ogni 2 s · Carico istantaneo reale delle applicazioni su tutti i core.")
    },
    "中文": {
        "menu": "🔥 CPU 占用前 5 进程", "win": "🔥 CPU 占用前 5 进程", "kill": "✖ 结束进程",
        "cols": ("序号", "应用程序 (PID)", "CPU (%)", "内存", "操作", "每 2 秒刷新 · 所有核心上的应用程序实时瞬时负载。")
    },
    "日本語": {
        "menu": "🔥 CPU 使用率トップ 5 プロセス", "win": "🔥 CPU 使用率トップ 5 プロセス", "kill": "✖ 終了",
        "cols": ("番号", "アプリケーション (PID)", "CPU (%)", "メモリ", "操作", "2秒ごとに更新 · 全コアに対するアプリのリアルタイム瞬間負荷。")
    },
    "English": {
        "menu": "🔥 Top 5 CPU Processes", "win": "🔥 Top 5 CPU Processes", "kill": "✖ End Task",
        "cols": ("#", "Application (PID)", "CPU (%)", "Memory", "Action", "Updates every 2s · Real-time instantaneous application load across all cores.")
    },
}

def _get_top5_tr():
    try:
        lng = __import__("lang_ui").state.get("lang", "English")
    except Exception:
        lng = "English"
    return _TOP5_I18N.get(lng, _TOP5_I18N["English"])

def open_top5_window():
    import lang_ui
    tr = lang_ui._map_text
    cur_lang = lang_ui.state.get("lang", "English")

    parent_win = next((w for w in Gtk.Window.list_toplevels() if isinstance(w, Gtk.Window) and w.is_visible()), None)
    h_num, h_proc, h_cpu, h_ram, h_act, sub_hint = _get_top5_tr()["cols"]
    win = Gtk.Window(title=_get_top5_tr()["win"])
    if parent_win:
        win.set_transient_for(parent_win)
    win.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
    win.set_default_size(650, 355)

    root_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    root_box.set_margin_top(14); root_box.set_margin_bottom(14); root_box.set_margin_start(16); root_box.set_margin_end(16)

    lbl_h = Gtk.Label()
    lbl_h.set_markup(f"<span size='small' foreground='#94a3b8'>{sub_hint}</span>")
    lbl_h.set_line_wrap(True); lbl_h.set_xalign(0.0)
    root_box.pack_start(lbl_h, False, False, 0)

    frame = Gtk.Frame()
    grid = Gtk.Grid(column_spacing=16, row_spacing=8)
    grid.set_margin_top(10); grid.set_margin_bottom(10); grid.set_margin_start(14); grid.set_margin_end(14)
    frame.add(grid)
    root_box.pack_start(frame, True, True, 0)

    alive = {"run": True}
    win.connect("destroy", lambda *_: alive.update({"run": False}))

    def _kill_pid(pid, name):
        title_map = {
            "Русский": f"Завершить программу «{name}» (PID {pid})?",
            "Українська": f"Завершити програму «{name}» (PID {pid})?",
            "Polski": f"Zakończyć program «{name}» (PID {pid})?",
            "Deutsch": f"Programm «{name}» (PID {pid}) beenden?",
        }
        body_map = {
            "Русский": "Внимание! Принудительное закрытие программы может привести к потере несохранённых данных или сбою в работе системы, если это системная служба.\n\nВы должны понимать, что делаете. Действительно завершить этот процесс?",
            "Українська": "Увага! Примусове закриття програми може призвести до втрати незбережених даних або збою в роботі системи, якщо це системна служба.\n\nВи повинні розуміти, що робите. Дійсно завершити цей процес?",
            "Polski": "Uwaga! Wymuszone zamknięcie programu może spowodować utratę niezapisanych danych. Upewnij się, że wiesz, co robisz. Kontynuować?",
            "Deutsch": "Achtung! Das Beenden eines Programms kann zum Verlust ungespeicherter Daten führen. Stellen Sie sicher, dass Sie wissen, was Sie tun. Fortfahren?",
        }
        dlg = Gtk.MessageDialog(
            transient_for=win,
            flags=Gtk.DialogFlags.MODAL,
            message_type=Gtk.MessageType.WARNING,
            buttons=Gtk.ButtonsType.NONE,
            text=title_map.get(cur_lang, f"End application «{name}» (PID {pid})?")
        )
        dlg.format_secondary_text(body_map.get(cur_lang, "Warning! Force-closing an application may cause loss of unsaved data or system instability.\n\nMake sure you understand what you are doing. Proceed?"))
        dlg.add_button(tr("Cancel"), Gtk.ResponseType.CANCEL)
        btn_yes = dlg.add_button(_get_top5_tr()["kill"], Gtk.ResponseType.OK)
        btn_yes.get_style_context().add_class("destructive-action")
        resp = dlg.run()
        dlg.destroy()
        if resp != Gtk.ResponseType.OK:
            return
        try:
            os.kill(pid, signal.SIGTERM)
            __import__("pro_tools_ui")._notify("auto-cpufreq mod by VanSerhii", f"✖ Process {name} (PID {pid}) terminated")
        except Exception:
            pass
        _refresh()

    def _refresh():
        if not alive["run"]:
            return False
        for ch in grid.get_children():
            grid.remove(ch)

        for col_i, h_text in enumerate((h_num, h_proc, h_cpu, h_ram, h_act)):
            hl = Gtk.Label()
            hl.set_markup(f"<span weight='bold' foreground='#38bdf8'>{h_text}</span>")
            hl.set_xalign(0.0 if col_i <= 1 else 0.5)
            if col_i == 1:
                hl.set_hexpand(True)
            grid.attach(hl, col_i, 0, 1, 1)

        sep = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        grid.attach(sep, 0, 1, 5, 1)

        procs = _get_live_top5()
        for row_idx, (pid, cpu, ram_mb, comm) in enumerate(procs, 1):
            r = row_idx + 1
            col = "#f87171" if cpu >= 35 else ("#fbbf24" if cpu >= 10 else "#34d399")

            l_num = Gtk.Label(label=str(row_idx), xalign=0.0)
            l_name = Gtk.Label(xalign=0.0)
            l_name.set_markup(f"<b>{GLib.markup_escape_text(comm)}</b>  <span size='small' foreground='#94a3b8'>(PID {pid})</span>")
            l_name.set_ellipsize(Pango.EllipsizeMode.END)
            l_name.set_max_width_chars(26)
            l_name.set_hexpand(True)

            l_cpu = Gtk.Label(xalign=0.5)
            l_cpu.set_markup(f"<span weight='bold' foreground='{col}'>{cpu:.1f}%</span>")

            l_ram = Gtk.Label(xalign=0.5)
            l_ram.set_markup(f"<span foreground='#cbd5e1'>{ram_mb} MB</span>")

            btn_k = Gtk.Button(label=_get_top5_tr()["kill"])
            btn_k.connect("clicked", lambda _, p=pid, n=comm: _kill_pid(p, n))

            grid.attach(l_num, 0, r, 1, 1)
            grid.attach(l_name, 1, r, 1, 1)
            grid.attach(l_cpu, 2, r, 1, 1)
            grid.attach(l_ram, 3, r, 1, 1)
            grid.attach(btn_k, 4, r, 1, 1)

        grid.show_all()
        return True

    _refresh()
    GLib.timeout_add_seconds(2, _refresh)

    btn_close = Gtk.Button(label={"Русский": "Закрыть", "Українська": "Закрити", "Polski": "Zamknij", "Deutsch": "Schließen", "Français": "Fermer", "Español": "Cerrar", "Português": "Fechar", "Italiano": "Chiudi", "中文": "关闭", "日本語": "閉じる", "English": "Close"}.get(__import__("lang_ui").state.get("lang", "English"), "Close"))
    btn_close.connect("clicked", lambda _: win.destroy())
    root_box.pack_end(btn_close, False, False, 0)

    win.add(root_box)
    win.show_all()

def _inject_top5_menu():
    import lang_ui
    tr = lang_ui._map_text
    for win in Gtk.Window.list_toplevels():
        st = [win]
        while st:
            w = st.pop()
            menus = [w.get_popup()] if (isinstance(w, Gtk.MenuButton) and w.get_popup()) else ([w] if isinstance(w, Gtk.Menu) else [])
            for m in menus:
                if getattr(m, "_top5_mi", None) is not None:
                    m._top5_mi.set_label(_get_top5_tr()["menu"])
                    continue
                texts = [i.get_label() or "" for i in m.get_children() if hasattr(i, "get_label")]
                if not any(x in t for t in texts for x in ("Интервал", "Інтервал", "Refresh", "Interwał", "Aktualisierungs", "Intervalle", "Intervalo", "Intervallo", "刷新", "更新間隔", "программе", "програму", "About")):
                    continue
                mi = Gtk.MenuItem(label=_get_top5_tr()["menu"])
                mi.connect("activate", lambda _: open_top5_window())
                m.insert(mi, 6)
                mi.show_all()
                m._top5_mi = mi
            if hasattr(w, "get_children"):
                st.extend(w.get_children())
    return True

GLib.timeout_add(750, _inject_top5_menu)
