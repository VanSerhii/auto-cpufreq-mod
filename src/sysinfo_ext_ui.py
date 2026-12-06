import os, subprocess
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib

_TR = {
    "ru": {"dev": "Устройство", "de": "Окружение", "gpu": "GPU", "ram": "ОЗУ", "up": "Аптайм", "gb": "ГБ"},
    "uk": {"dev": "Пристрій", "de": "Оточення", "gpu": "GPU", "ram": "ОЗП", "up": "Аптайм", "gb": "ГБ"},
    "pl": {"dev": "Urządzenie", "de": "Środowisko", "gpu": "Karta graficzna (GPU)", "ram": "Pamięć RAM", "up": "Czas pracy", "gb": "GB"},
    "de": {"dev": "Gerät", "de": "Umgebung", "gpu": "Grafikkarte (GPU)", "ram": "Arbeitsspeicher", "up": "Laufzeit", "gb": "GB"},
    "fr": {"dev": "Appareil", "de": "Environnement", "gpu": "Carte graphique (GPU)", "ram": "Mémoire RAM", "up": "Temps d'activité", "gb": "Go"},
    "es": {"dev": "Dispositivo", "de": "Entorno", "gpu": "Tarjeta gráfica (GPU)", "ram": "Memoria RAM", "up": "Tiempo activo", "gb": "GB"},
    "pt": {"dev": "Dispositivo", "de": "Ambiente", "gpu": "Placa de vídeo (GPU)", "ram": "Memória RAM", "up": "Tempo ativo", "gb": "GB"},
    "it": {"dev": "Dispositivo", "de": "Ambiente", "gpu": "Scheda video (GPU)", "ram": "Memoria RAM", "up": "Tempo di attività", "gb": "GB"},
    "zh": {"dev": "设备型号", "de": "桌面环境", "gpu": "显卡 (GPU)", "ram": "内存 (RAM)", "up": "运行时间", "gb": "GB"},
    "ja": {"dev": "デバイス", "de": "デスクトップ", "gpu": "グラフィック (GPU)", "ram": "メモリ (RAM)", "up": "稼働時間", "gb": "GB"},
    "en": {"dev": "Device", "de": "Desktop", "gpu": "GPU", "ram": "RAM", "up": "Uptime", "gb": "GB"},
}

def _get_lang():
    try:
        probe = __import__("lang_ui")._map_text("CPU Statistics")
        m = {"Статистика процессора": "ru", "Статистика процесора": "uk", "Statystyki procesora": "pl", "CPU-Statistiken": "de", "Statistiques CPU": "fr", "Estadísticas de CPU": "es", "Estatísticas da CPU": "pt", "Statistiche CPU": "it", "处理器统计": "zh", "CPU統計": "ja"}
        if probe in m: return m[probe]
    except Exception: pass
    return "en"

def _read_static_hw():
    dev = "Linux PC"
    for p in ("/sys/class/dmi/id/product_name", "/sys/class/dmi/id/board_name"):
        try:
            v = open(p, encoding="utf-8", errors="ignore").read().strip()
            if v and v.lower() not in ("to be filled by o.e.m.", "system product name", "default string", "none"):
                dev = v; break
        except Exception: pass

    de_name = os.environ.get("XDG_CURRENT_DESKTOP", "").split(":")[-1].strip() or "Desktop"
    if "GNOME" in de_name.upper():
        try:
            out = subprocess.check_output(["gnome-shell", "--version"], text=True, timeout=1).strip()
            parts = out.split()
            if len(parts) >= 3: de_name = f"GNOME {parts[2]}"
        except Exception:
            de_name = "GNOME"
    sess = os.environ.get("XDG_SESSION_TYPE", "").strip().capitalize()
    if sess.lower() == "x11": sess = "X11"
    env_str = f"{de_name} ({sess})" if sess else de_name

    gpu = "Integrated GPU"
    gpus = []
    try:
        out = subprocess.check_output(["lspci"], text=True, timeout=1)
        for line in out.splitlines():
            if any(k in line for k in ("VGA compatible controller:", "3D controller:", "Display controller:")):
                gname = line.split(":", 2)[-1].strip()
                gname = gname.replace("Intel Corporation ", "Intel ").replace("Advanced Micro Devices, Inc. [AMD/ATI] ", "AMD ").replace("NVIDIA Corporation ", "NVIDIA ")
                gname = gname.split("(rev ")[0].strip()
                if gname: gpus.append(gname)
    except Exception:
        # Резервное определение GPU без lspci напрямую из /sys/class/drm
        import glob as _gl
        for ue in sorted(_gl.glob("/sys/class/drm/card[0-9]/device/uevent")):
            try:
                u = open(ue).read()
                if "PCI_ID=8086:" in u: gpus.append("Intel Graphics")
                elif "PCI_ID=1002:" in u: gpus.append("AMD Radeon")
                elif "PCI_ID=10DE:" in u: gpus.append("NVIDIA GeForce")
            except Exception: pass
    if gpus:
        g0 = gpus[0].replace("Graphics ", "").replace("(Ice Lake)", "").replace("(Tiger Lake)", "").replace("(Alder Lake)", "").strip()
        gpu = g0[:22] + ("…" if len(g0) > 22 else "")

    return dev, env_str, gpu

_DEV_NAME, _ENV_STR, _GPU_STR = _read_static_hw()

def _read_dynamic_sys(gb_unit):
    ram_str, ram_pct = "—", 0
    try:
        mem = {}
        for line in open("/proc/meminfo"):
            k, v = line.split(":", 1)
            mem[k] = int(v.strip().split()[0])
        tot = mem.get("MemTotal", 0)
        avail = mem.get("MemAvailable", mem.get("MemFree", 0))
        if tot > 0:
            used = max(0, tot - avail)
            ram_pct = int(round((used / float(tot)) * 100.0))
            ram_str = f"{used / 1048576.0:.1f} / {tot / 1048576.0:.1f} {gb_unit} ({ram_pct}%)"
    except Exception: pass

    up_str = "—"
    try:
        sec = int(float(open("/proc/uptime").read().split()[0]))
        d, rem = divmod(sec, 86400)
        h, rem = divmod(rem, 3600)
        m, _ = divmod(rem, 60)
        up_str = f"{d}d {h}h {m}m" if d > 0 else f"{h}h {m}m"
    except Exception: pass

    return ram_str, ram_pct, up_str

_REFS = None

def _extract_orig_rows(widget):
    rows = []
    grids = []
    st = [widget]
    while st:
        w = st.pop()
        if isinstance(w, Gtk.Grid):
            grids.append(w)
        if hasattr(w, "get_children"):
            st.extend(w.get_children())
    for g in grids:
        for r in range(12):
            kl = g.get_child_at(0, r)
            vl = g.get_child_at(1, r)
            if isinstance(kl, Gtk.Label) and isinstance(vl, Gtk.Label):
                kt = (kl.get_text() or "").strip()
                if kt:
                    rows.append((g, kl, vl))
        if rows:
            break
    return rows

def attach_or_update(frame_w):
    global _REFS
    tr = _TR.get(_get_lang(), _TR["en"])
    res = _read_dynamic_sys(tr["gb"])
    ram_str, ram_pct, up_str = res[-3], res[-2], res[-1]

    if _REFS is None or _REFS["hbox"].get_parent() is None:
        child = frame_w.get_child()
        if child is None:
            return
        orig_rows = _extract_orig_rows(child)
        if len(orig_rows) < 6:
            return

        # Разбираем исходные 6 строк:
        # 0: Дистрибутив, 1: Ядро, 2: Процессор, 3: Лог. ядер, 4: Архитектура, 5: Драйвер ЦП
        g_orig = orig_rows[0][0]
        for _, kl, vl in orig_rows:
            g_orig.remove(kl)
            g_orig.remove(vl)

        hw_grid = Gtk.Grid(column_spacing=10, row_spacing=3)
        sw_grid = Gtk.Grid(column_spacing=10, row_spacing=3)
        sw_grid.set_valign(Gtk.Align.START)

        # Новые метки
        k_dev = Gtk.Label(label=tr["dev"]); k_dev.set_xalign(0.0)
        v_dev = Gtk.Label(); v_dev.set_xalign(0.0)
        k_gpu = Gtk.Label(label=tr["gpu"]); k_gpu.set_xalign(0.0)
        v_gpu = Gtk.Label(); v_gpu.set_xalign(0.0)
        k_ram = Gtk.Label(label=tr["ram"]); k_ram.set_xalign(0.0)
        v_ram = Gtk.Label(); v_ram.set_xalign(0.0)

        k_de = Gtk.Label(label=tr["de"]); k_de.set_xalign(0.0)
        v_de = Gtk.Label(); v_de.set_xalign(0.0)
        k_up = Gtk.Label(label=tr["up"]); k_up.set_xalign(0.0)
        v_up = Gtk.Label(); v_up.set_xalign(0.0)

        # ЛЕВАЯ КОЛОНКА (Аппаратная часть / Hardware):
        # 0: Устройство, 1: Процессор, 2: Лог. ядер, 3: Архитектура, 4: GPU, 5: ОЗУ
        hw_items = [
            (k_dev, v_dev),
            (orig_rows[2][1], orig_rows[2][2]),
            (orig_rows[3][1], orig_rows[3][2]),
            (orig_rows[4][1], orig_rows[4][2]),
            (k_gpu, v_gpu),
            (k_ram, v_ram),
        ]
        for r_idx, (kl, vl) in enumerate(hw_items):
            kl.set_xalign(0.0); vl.set_xalign(0.0)
            if r_idx == 1:
                _ct = (vl.get_text() or '').replace('(R)', '').replace('(TM)', '').split(' CPU @')[0].split(' @')[0].strip()
                if _ct: vl.set_text(_ct)
            hw_grid.attach(kl, 0, r_idx, 1, 1)
            hw_grid.attach(vl, 1, r_idx, 1, 1)

        # ПРАВАЯ КОЛОНКА (Программная среда / Software):
        # 0: Дистрибутив, 1: Ядро, 2: Окружение, 3: Драйвер ЦП, 4: Аптайм
        sw_items = [
            (orig_rows[0][1], orig_rows[0][2]),
            (orig_rows[1][1], orig_rows[1][2]),
            (k_de, v_de),
            (orig_rows[5][1], orig_rows[5][2]),
            (k_up, v_up),
        ]
        for r_idx, (kl, vl) in enumerate(sw_items):
            kl.set_xalign(0.0); vl.set_xalign(0.0)
            sw_grid.attach(kl, 0, r_idx, 1, 1)
            sw_grid.attach(vl, 1, r_idx, 1, 1)

        hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        hbox.set_margin_top(4); hbox.set_margin_bottom(4)
        hbox.set_margin_start(8); hbox.set_margin_end(8)

        frame_w.remove(child)
        hbox.pack_start(hw_grid, False, False, 0)
        sep = Gtk.Separator(orientation=Gtk.Orientation.VERTICAL)
        sep.set_margin_start(4); sep.set_margin_end(4)
        hbox.pack_start(sep, False, False, 0)
        hbox.pack_start(sw_grid, False, False, 0)

        frame_w.add(hbox)
        hbox.show_all()
        _REFS = {
            "hbox": hbox,
            "keys": {"dev": k_dev, "gpu": k_gpu, "ram": k_ram, "de": k_de, "up": k_up},
            "vals": {"dev": v_dev, "gpu": v_gpu, "ram": v_ram, "de": v_de, "up": v_up},
        }

    for k in ("dev", "gpu", "ram", "de", "up"):
        _REFS["keys"][k].set_text(tr[k])

    _REFS["vals"]["dev"].set_markup(f"<span weight='bold'>{GLib.markup_escape_text(_DEV_NAME)}</span>")
    _REFS["vals"]["gpu"].set_markup(f"<span foreground='#a78bfa' weight='bold'>{GLib.markup_escape_text(_GPU_STR)}</span>")
    ram_col = "#f87171" if ram_pct >= 85 else ("#fbbf24" if ram_pct >= 65 else "#34d399")
    _REFS["vals"]["ram"].set_markup(f"<span foreground='{ram_col}' weight='bold'>{GLib.markup_escape_text(ram_str)}</span>")
    _REFS["vals"]["de"].set_markup(f"<span foreground='#38bdf8' weight='bold'>{GLib.markup_escape_text(_ENV_STR)}</span>")
    _REFS["vals"]["up"].set_markup(f"<span foreground='#cbd5e1' weight='bold'>{GLib.markup_escape_text(up_str)}</span>")

def _sync_sysinfo_card():
    try:
        targets = ("Информация о системе", "System Information", "Інформація про систему", "Informacje o systemie", "Systeminformationen", "Informations système", "Información del sistema", "Informações do sistema", "Informazioni di sistema", "系统信息", "システム情報")
        for win in Gtk.Window.list_toplevels():
            st = [win]
            while st:
                w = st.pop()
                if isinstance(w, Gtk.Frame):
                    lbl = w.get_label() or ""
                    lw = w.get_label_widget()
                    if not lbl and isinstance(lw, Gtk.Label):
                        lbl = lw.get_text() or ""
                    if any(t in lbl for t in targets):
                        attach_or_update(w)
                        return True
                if hasattr(w, "get_children"):
                    st.extend(w.get_children())
    except Exception:
        pass
    return True

GLib.timeout_add(450, _sync_sysinfo_card)


def _move_arch_to_sys_stats():
    try:
        if _REFS is None:
            return True
        hbox = _REFS["hbox"]
        ch_list = hbox.get_children()
        if len(ch_list) <= 3:
            return True
        extra_widgets = ch_list[3:]

        for ew in extra_widgets:
            st = [ew]
            while st:
                w = st.pop()
                if isinstance(w, Gtk.Label):
                    t = w.get_text() or ""
                    if "SSE" in t and len(t) > 25:
                        w.set_text(t[:24] + "…")
                if hasattr(w, "get_children"):
                    st.extend(w.get_children())

        sys_stat_targets = ("Статистика системы", "System Statistics", "Статистика системи", "Statystyki systemu", "Systemstatistiken", "Statistiques système", "Estadísticas del sistema", "Estatísticas do sistema", "Statistiche di sistema", "系统统计", "システム統計")
        for win in Gtk.Window.list_toplevels():
            st = [win]
            while st:
                w = st.pop()
                if isinstance(w, Gtk.Frame):
                    lbl = w.get_label() or ""
                    lw = w.get_label_widget()
                    if not lbl and isinstance(lw, Gtk.Label):
                        lbl = lw.get_text() or ""
                    if any(t in lbl for t in sys_stat_targets):
                        ch = w.get_child()
                        if ch is not None and not getattr(w, "_arch_moved", False):
                            w._arch_moved = True
                            shbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
                            shbox.set_margin_top(4); shbox.set_margin_bottom(4)
                            shbox.set_margin_start(8); shbox.set_margin_end(8)
                            w.remove(ch)
                            shbox.pack_start(ch, False, False, 0)
                            sep = Gtk.Separator(orientation=Gtk.Orientation.VERTICAL)
                            sep.set_margin_start(8); sep.set_margin_end(8)
                            shbox.pack_start(sep, False, False, 0)
                            for ew in extra_widgets:
                                hbox.remove(ew)
                                shbox.pack_start(ew, False, False, 0)
                            w.add(shbox)
                            shbox.show_all()
                            return False
                if hasattr(w, "get_children"):
                    st.extend(w.get_children())
    except Exception:
        pass
    return True

GLib.timeout_add(350, _move_arch_to_sys_stats)
