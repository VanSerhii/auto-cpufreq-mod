import os, re, json, glob, threading, urllib.request, urllib.parse
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gtk, GdkPixbuf, GLib

_TR = {
    "ru": {"tdp": "Теплопакет (TDP)", "tjmax": "Макс. темп. (TjMax)", "mm": "Мин / Макс темп. (сессия)", "src_web": "спец. производителя", "src_loc": "датчик / серия", "loading": "поиск на сайте..."},
    "uk": {"tdp": "Теплопакет (TDP)", "tjmax": "Макс. темп. (TjMax)", "mm": "Мін / Макс темп. (сесія)", "src_web": "спец. виробника", "src_loc": "датчик / серія", "loading": "пошук на сайті..."},
    "pl": {"tdp": "Pakiet termiczny (TDP)", "tjmax": "Maks. temp. (TjMax)", "mm": "Min / Maks temp. (sesja)", "src_web": "spec. producenta", "src_loc": "czujnik / seria", "loading": "wyszukiwanie..."},
    "en": {"tdp": "Thermal Design (TDP)", "tjmax": "Max Temp (TjMax)", "mm": "Min / Max Temp (session)", "src_web": "vendor spec", "src_loc": "sensor / series", "loading": "fetching spec..."},
}

def _get_lang():
    try:
        probe = __import__("lang_ui")._map_text("CPU Statistics")
        m = {"Статистика процессора": "ru", "Статистика процесора": "uk", "Statystyki procesora": "pl"}
        if probe in m: return m[probe]
    except Exception: pass
    return "en"

def _read_cpu_info():
    model, vendor = "Unknown CPU", "GENERIC"
    try:
        txt = open("/proc/cpuinfo", encoding="utf-8", errors="ignore").read()
        for line in txt.splitlines():
            if line.startswith("model name"):
                model = line.split(":", 1)[1].strip(); break
        low = (txt + " " + model).lower()
        if any(k in low for k in ("amd", "ryzen", "athlon", "epyc", "threadripper")): vendor = "AMD"
        elif any(k in low for k in ("intel", "core(tm)", "xeon", "pentium", "celeron")): vendor = "INTEL"
        elif any(k in low for k in ("apple", "arm", "aarch64", "snapdragon")): vendor = "ARM"
    except Exception: pass
    clean = re.sub(r"\(R\)|\(TM\)|CPU @.*|with Radeon.*|Processor", "", model, flags=re.I)
    return vendor, re.sub(r"\s+", " ", clean).strip() or model

_SKIN_PALETTES = {
    "Fallout (Pip-Boy)": ((0.03, 0.06, 0.04), (0.22, 1.00, 0.08), (1.00, 0.69, 0.00), "#e2fbe8", "#ffb000", "#ff6b6b", "#39ff14"),
    "Матрица":           ((0.04, 0.10, 0.08), (0.06, 0.73, 0.51), (0.20, 0.83, 0.60), "#ecfdf5", "#fbbf24", "#fb7185", "#38bdf8"),
    "Киберпанк":         ((0.04, 0.05, 0.09), (1.00, 0.00, 0.33), (0.99, 0.93, 0.04), "#fcee0a", "#00f0ff", "#ff7eb6", "#38bdf8"),
    "Рубин":             ((0.09, 0.06, 0.07), (0.93, 0.11, 0.14), (0.99, 0.65, 0.65), "#ffffff", "#fbbf24", "#fb923c", "#38bdf8"),
    "Карбон":            ((0.07, 0.07, 0.10), (1.00, 0.09, 0.27), (0.99, 0.45, 0.55), "#ffffff", "#fbbf24", "#fb923c", "#38bdf8"),
    "Неон":              ((0.05, 0.07, 0.14), (0.00, 0.94, 1.00), (0.49, 0.23, 0.93), "#f0f9ff", "#fbbf24", "#fb7185", "#38bdf8"),
    "Сапфир":            ((0.05, 0.09, 0.18), (0.00, 0.44, 0.77), (0.22, 0.74, 0.97), "#f0f9ff", "#fbbf24", "#fb923c", "#34d399"),
    "Модерн":            ((0.06, 0.09, 0.16), (0.01, 0.52, 0.78), (0.39, 0.40, 0.95), "#f8fafc", "#fbbf24", "#fb923c", "#38bdf8"),
    "Аврора Pro":        ((0.04, 0.06, 0.12), (0.01, 0.52, 0.78), (0.49, 0.23, 0.93), "#f8fafc", "#fbbf24", "#fb923c", "#38bdf8"),
    "Стандарт":          ((0.12, 0.14, 0.18), (0.23, 0.51, 0.96), (0.58, 0.64, 0.72), "#f1f5f9", "#fbbf24", "#fb923c", "#38bdf8"),
}

def _get_active_skin_palette():
    skin = "Аврора Pro"
    try:
        import theme_ui
        skin = theme_ui.state.get("current") or theme_ui._read_skin()
    except Exception:
        pass
    return skin, _SKIN_PALETTES.get(skin, _SKIN_PALETTES["Аврора Pro"])

def _build_cpu_logo_pixbuf(vendor, model, skin_name=None):
    import cairo
    from gi.repository import Gdk
    m = model.lower()
    if vendor == "INTEL":
        c1_rgb, c2_rgb, badge = (0.00, 0.41, 0.71), (0.00, 0.78, 0.99), "INTEL"
        sub = "CORE ULTRA" if "core ultra" in m else ("CORE i9" if "i9" in m else ("CORE i7" if "i7" in m else ("CORE i5" if "i5" in m else ("CORE i3" if "i3" in m else "CORE"))))
    elif vendor == "AMD":
        c1_rgb, c2_rgb, badge = (0.93, 0.11, 0.14), (1.00, 0.42, 0.00), "AMD"
        sub = "RYZEN 9" if "ryzen 9" in m else ("RYZEN 7" if "ryzen 7" in m else ("RYZEN 5" if "ryzen 5" in m else ("RYZEN 3" if "ryzen 3" in m else ("RYZEN" if "ryzen" in m else ("ATHLON" if "athlon" in m else "CPU / APU")))))
    elif vendor == "ARM":
        c1_rgb, c2_rgb, badge, sub = (0.00, 0.57, 0.74), (0.22, 0.74, 0.97), "ARM", "ARCHITECTURE"
    else:
        c1_rgb, c2_rgb, badge, sub = (0.23, 0.51, 0.96), (0.06, 0.73, 0.51), "CPU", "PROCESSOR"

    sc = __import__('hidpi_ui').get_ui_scale(); w, h = int(88 * sc), int(48 * sc)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    cr = cairo.Context(surf)
    cr.set_source_rgba(0.05, 0.07, 0.12, 0.85)
    cr.rectangle(2, 2, w - 4, h - 4)
    cr.fill()
    cr.set_source_rgb(*c2_rgb)
    cr.set_line_width(1.8)
    cr.rectangle(2, 2, w - 4, h - 4)
    cr.stroke()
    cr.set_source_rgba(c1_rgb[0], c1_rgb[1], c1_rgb[2], 0.35)
    cr.rectangle(5, 5, w - 10, 20)
    cr.fill()
    cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    cr.set_font_size(13 * sc)
    cr.set_source_rgb(1.0, 1.0, 1.0)
    ext = cr.text_extents(badge)
    cr.move_to((w - ext.width) / 2 - ext.x_bearing, 20 * sc)
    cr.show_text(badge)
    cr.set_font_size(8.5 * sc)
    cr.set_source_rgb(*c2_rgb)
    ext2 = cr.text_extents(sub)
    cr.move_to((w - ext2.width) / 2 - ext2.x_bearing, 38 * sc)
    cr.show_text(sub)
    return Gdk.pixbuf_get_from_surface(surf, 0, 0, w, h)

def _local_fallback_specs(vendor, model):
    tdp, tjmax = None, None
    m_up = model.upper()
    if re.search(r"\b\d{4,5}HX\b", m_up): tdp = "55 W"
    elif re.search(r"\b\d{4,5}H\b", m_up): tdp = "45 W"
    elif re.search(r"\b\d{4,5}HS\b", m_up): tdp = "35 W"
    elif re.search(r"\b\d{4,5}P\b", m_up): tdp = "28 W"
    elif re.search(r"\b\d{4,5}[UG]\d?\b", m_up) or "N100" in m_up or "N95" in m_up: tdp = "15 W"
    elif re.search(r"\b\d{4,5}Y\b", m_up): tdp = "7 W"
    elif re.search(r"\b\d{4,5}K\b", m_up): tdp = "125 W"
    elif "A6-34" in m_up or "A8-35" in m_up or "A4-33" in m_up: tdp = "35 W"

    if not tdp:
        for rp in glob.glob("/sys/class/powercap/intel-rapl*/constraint_0_power_limit_uw"):
            try:
                uw = int(open(rp).read().strip())
                if 5_000_000 <= uw <= 150_000_000:
                    tdp = f"{int(round(uw / 1_000_000))} W"; break
            except Exception: pass
    if not tdp:
        tdp = "15–65 W"

    for tp in glob.glob("/sys/class/hwmon/hwmon*/temp*_crit"):
        try:
            mc = int(open(tp).read().strip())
            if 65_000 <= mc <= 125_000:
                tjmax = f"{int(round(mc / 1000.0))} °C"; break
        except Exception: pass
    if not tjmax:
        tjmax = "95–105 °C" if (vendor == "AMD" and "RYZEN" in m_up) else "100 °C"
    return tdp, tjmax

def _fetch_vendor_web_specs(vendor, model):
    sku_m = re.search(r"((?:i[3579]|Ultra\s+[579]|Ryzen\s+[3579]|Athlon|Xeon|Pentium|Celeron|A[4689]|FX)[-\s]?[A-Za-z0-9]{3,10})", model, re.I)
    sku = sku_m.group(1).strip() if sku_m else model
    site = "https://intel.com OR intel.com" if vendor == "INTEL" else ("amd.com" if vendor == "AMD" else "")
    q = urllib.parse.quote_plus(f"{sku} TDP Tjmax {site}".strip())
    req = urllib.request.Request(f"https://duckduckgo.com{q}", headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"})
    html = urllib.request.urlopen(req, timeout=6).read().decode("utf-8", errors="ignore")
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))
    w_tdp, w_tj = None, None
    m_tdp = re.search(r"(?:TDP|Thermal Design Power|Default TDP)[^0-9]{0,25}(\d{1,3}(?:\s*[-–]\s*\d{1,3})?)\s*W\b", text, re.I) or re.search(r"\b(\d{1,3})\s*W\s*(?:TDP|Thermal Design Power)\b", text, re.I)
    if m_tdp and 3 <= int(re.split(r"[-–]", m_tdp.group(1))[0].strip()) <= 350: w_tdp = f"{m_tdp.group(1).strip()} W"
    m_tj = re.search(r"(?:TjMax|Tjunction|Max\.?\s*Operating\s*Temperature)[^0-9]{0,25}(\d{2,3})\s*°?\s*C\b", text, re.I)
    if m_tj and 65 <= int(m_tj.group(1)) <= 120: w_tj = f"{int(m_tj.group(1))} °C"
    return w_tdp, w_tj

class CpuHardwareCardExtension:
    def __init__(self):
        self.vendor, self.model = _read_cpu_info()
        self.tdp_val, self.tjmax_val = _local_fallback_specs(self.vendor, self.model)
        self.from_web, self.searching = False, True
        self.min_temp, self.max_temp = None, None
        self._load_cache_and_fetch()

    def _cache_path(self):
        su = os.environ.get("SUDO_USER")
        home = os.path.expanduser(f"~{su}") if su else os.path.expanduser("~")
        d = os.path.join(home, ".cache", "auto-cpufreq")
        os.makedirs(d, exist_ok=True)
        return os.path.join(d, "cpu_vendor_specs.json")

    def _load_cache_and_fetch(self):
        cp = self._cache_path()
        try:
            if os.path.exists(cp):
                data = json.load(open(cp, encoding="utf-8"))
                if data.get("model") == self.model:
                    self.tdp_val = data.get("tdp") or self.tdp_val
                    self.tjmax_val = data.get("tjmax") or self.tjmax_val
                    self.from_web = bool(data.get("from_web"))
                    if self.from_web: self.searching = False; return
        except Exception: pass
        def _worker():
            try:
                wt, wj = _fetch_vendor_web_specs(self.vendor, self.model)
                if wt: self.tdp_val, self.from_web = wt, True
                if wj: self.tjmax_val, self.from_web = wj, True
                json.dump({"model": self.model, "tdp": self.tdp_val, "tjmax": self.tjmax_val, "from_web": self.from_web}, open(cp, "w", encoding="utf-8"), ensure_ascii=False)
            except Exception: pass
            finally: self.searching = False
        threading.Thread(target=_worker, daemon=True).start()

    def sample_temp(self):
        temps = []
        for p in glob.glob("/sys/class/hwmon/hwmon*/temp*_input"):
            try:
                v = float(open(p).read().strip()) / 1000.0
                if 10.0 <= v <= 125.0: temps.append(v)
            except Exception: pass
        if temps:
            cur = max(temps)
            if self.min_temp is None or cur < self.min_temp: self.min_temp = cur
            if self.max_temp is None or cur > self.max_temp: self.max_temp = cur

_EXT = CpuHardwareCardExtension()
_UI_REFS = None

def attach_or_update(cpu_stats_box):
    global _UI_REFS
    _EXT.sample_temp()
    tr = _TR.get(_get_lang(), _TR["en"])
    skin_name, (_, _, _, h_title, h_tdp, h_tj, h_mm) = _get_active_skin_palette()

    if _UI_REFS is None or _UI_REFS["box"].get_parent() is None:
        existing = list(cpu_stats_box.get_children())
        hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=18)
        left_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        for ch in existing:
            cpu_stats_box.remove(ch)
            left_col.pack_start(ch, False, False, 0)

        hbox.pack_start(left_col, False, False, 0)
        hbox.pack_start(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL), False, False, 4)

        right_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        right_col.set_valign(Gtk.Align.CENTER)
        right_col.set_margin_start(4)
        right_col.set_margin_end(6)

        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        img_logo = Gtk.Image.new_from_pixbuf(_build_cpu_logo_pixbuf(_EXT.vendor, _EXT.model, skin_name))
        hdr.pack_start(img_logo, False, False, 0)

        v_info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        v_info.set_valign(Gtk.Align.CENTER)
        lbl_model = Gtk.Label(); lbl_model.set_xalign(0.0); lbl_model.set_line_wrap(True)
        lbl_src = Gtk.Label(); lbl_src.set_xalign(0.0)
        v_info.pack_start(lbl_model, False, False, 0); v_info.pack_start(lbl_src, False, False, 0)
        hdr.pack_start(v_info, True, True, 0)
        right_col.pack_start(hdr, False, False, 0)

        grid = Gtk.Grid(column_spacing=14, row_spacing=5)
        k_tdp = Gtk.Label(label=tr["tdp"]); k_tdp.set_xalign(0.0); v_tdp = Gtk.Label(); v_tdp.set_xalign(0.0)
        k_tj = Gtk.Label(label=tr["tjmax"]); k_tj.set_xalign(0.0); v_tj = Gtk.Label(); v_tj.set_xalign(0.0)
        k_mm = Gtk.Label(label=tr["mm"]); k_mm.set_xalign(0.0); v_mm = Gtk.Label(); v_mm.set_xalign(0.0)
        grid.attach(k_tdp, 0, 0, 1, 1); grid.attach(v_tdp, 1, 0, 1, 1)
        grid.attach(k_tj,  0, 1, 1, 1); grid.attach(v_tj,  1, 1, 1, 1)
        grid.attach(k_mm,  0, 2, 1, 1); grid.attach(v_mm,  1, 2, 1, 1)
        right_col.pack_start(grid, False, False, 0)

        hbox.pack_start(right_col, True, True, 0)
        cpu_stats_box.pack_start(hbox, False, False, 0)
        hbox.show_all()
        _UI_REFS = {"box": right_col, "img": img_logo, "skin": skin_name, "model": lbl_model, "src": lbl_src, "tdp": v_tdp, "tj": v_tj, "mm": v_mm, "k_tdp": k_tdp, "k_tj": k_tj, "k_mm": k_mm}

    if _UI_REFS["skin"] != skin_name:
        _UI_REFS["skin"] = skin_name
        _UI_REFS["img"].set_from_pixbuf(_build_cpu_logo_pixbuf(_EXT.vendor, _EXT.model, skin_name))

    _UI_REFS["model"].set_markup(f"<span weight='bold' size='medium' foreground='{h_title}'>{GLib.markup_escape_text(_EXT.model)}</span>")
    _UI_REFS["k_tdp"].set_text(tr["tdp"]); _UI_REFS["k_tj"].set_text(tr["tjmax"]); _UI_REFS["k_mm"].set_text(tr["mm"])
    src_txt = tr["loading"] if _EXT.searching else (tr["src_web"] if _EXT.from_web else tr["src_loc"])
    _UI_REFS["src"].set_markup(f"<span size='small' foreground='#34d399'>● {GLib.markup_escape_text(src_txt)}</span>")
    _UI_REFS["tdp"].set_markup(f"<span foreground='{h_tdp}' weight='bold'>{GLib.markup_escape_text(_EXT.tdp_val)}</span>")
    _UI_REFS["tj"].set_markup(f"<span foreground='{h_tj}' weight='bold'>{GLib.markup_escape_text(_EXT.tjmax_val)}</span>")
    if _EXT.min_temp is not None and _EXT.max_temp is not None:
        _UI_REFS["mm"].set_markup(f"<span foreground='{h_mm}' weight='bold'>{_EXT.min_temp:.0f} °C</span>  /  <span foreground='{h_tdp}' weight='bold'>{_EXT.max_temp:.0f} °C</span>")
    else:
        _UI_REFS["mm"].set_text("—")
