import os, re, glob, cairo
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib

MAX_PTS = 90
hist_mhz = []
hist_temp = []
hist_watts = []

_chart_attached = False
_da = None
_hover_x = None

def _get_chart_theme():
    try:
        sk = __import__("theme_ui").state.get("current", "Аврора Pro")
    except Exception:
        sk = "Аврора Pro"
    if "Fallout" in sk:
        return (0.02, 0.05, 0.03), (0.22, 1.00, 0.08), (0.22, 1.00, 0.08), (1.00, 0.69, 0.00), (0.64, 0.90, 0.21)
    if "Матрица" in sk:
        return (0.03, 0.09, 0.07), (0.06, 0.73, 0.51), (0.20, 0.83, 0.60), (0.18, 0.83, 0.75), (0.53, 0.94, 0.67)
    if "Киберпанк" in sk:
        return (0.04, 0.05, 0.09), (1.00, 0.00, 0.33), (0.00, 0.94, 1.00), (0.99, 0.93, 0.04), (1.00, 0.00, 0.33)
    if "Рубин" in sk or "Карбон" in sk:
        return (0.08, 0.05, 0.06), (0.93, 0.11, 0.14), (0.22, 0.74, 0.97), (0.98, 0.45, 0.09), (0.20, 0.83, 0.60)
    return (0.05, 0.08, 0.14), (0.22, 0.74, 0.97), (0.22, 0.74, 0.97), (0.98, 0.57, 0.24), (0.20, 0.83, 0.60)

def _sample_metrics():
    freqs = []
    try:
        txt = open("/proc/cpuinfo", encoding="utf-8", errors="ignore").read()
        freqs = [float(x) for x in re.findall(r"cpu MHz\s*:\s*([0-9.]+)", txt)]
    except Exception:
        pass
    mhz = sum(freqs) / len(freqs) if freqs else 1400.0

    temp = 45.0
    for hdir in sorted(glob.glob("/sys/class/hwmon/hwmon*")):
        tp = os.path.join(hdir, "temp1_input")
        if not os.path.exists(tp): continue
        try:
            v = int(open(tp).read().strip())
            if 1000 < v < 125000:
                deg = v / 1000.0
                np = os.path.join(hdir, "name")
                nm = open(np).read().strip().lower() if os.path.exists(np) else ""
                if any(k in nm for k in ("k10temp", "coretemp", "zenpower", "cpu")):
                    temp = deg; break
                temp = deg
        except Exception:
            pass

    watts = 12.0
    try:
        import power_sensors
        _, watts = power_sensors.get_cpu_volts_watts()
    except Exception:
        pass

    hist_mhz.append(mhz); hist_temp.append(temp); hist_watts.append(watts)
    if len(hist_mhz) > MAX_PTS:
        hist_mhz.pop(0); hist_temp.pop(0); hist_watts.pop(0)

    if _da is not None:
        top = _da.get_toplevel()
        if not top or top.get_visible():
            _da.queue_draw()
    return True

def _draw_lane(cr, x, y, w, h, title, unit, data, vmin, vmax, col, bg_col, brd_col, fmt_fn):
    r, g, b = col
    cr.set_source_rgb(*bg_col)
    cr.rectangle(x, y, w, h)
    cr.fill()
    cr.set_source_rgba(brd_col[0], brd_col[1], brd_col[2], 0.45)
    cr.set_line_width(1.0)
    cr.rectangle(x + 0.5, y + 0.5, w - 1, h - 1)
    cr.stroke()

    cr.set_source_rgba(1, 1, 1, 0.06)
    for frac in (0.33, 0.66):
        gy = y + h * frac
        cr.move_to(x + 4, gy); cr.line_to(x + w - 4, gy); cr.stroke()

    cur_v = data[-1] if data else 0.0
    max_v = max(data) if data else 0.0
    min_v = min(data) if data else 0.0

    sc = __import__("hidpi_ui").get_ui_scale()
    f_main = 11.0 * sc
    f_sub = 9.5 * sc

    cr.set_source_rgb(r, g, b)
    cr.arc(x + 12 * sc, y + 13 * sc, 3.5 * sc, 0, 6.283)
    cr.fill()

    cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    cr.set_font_size(f_main)
    main_s = f"{title}: {fmt_fn(cur_v)} {unit}"
    ext_m = cr.text_extents(main_s)
    lx_txt = x + 20 * sc
    cr.move_to(lx_txt, y + 17 * sc)
    cr.show_text(main_s)

    cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    cr.set_font_size(f_sub)
    cr.set_source_rgba(0.85, 0.90, 0.96, 0.80)
    stat_s = f"Min: {fmt_fn(min_v)} | Max: {fmt_fn(max_v)} {unit}"
    ext_s = cr.text_extents(stat_s)

    right_edge_left = lx_txt + ext_m.width + 10 * sc
    if right_edge_left + ext_s.width <= x + w - 8 * sc:
        # Помещается в одну строку справа
        cr.move_to(x + w - ext_s.width - 8 * sc, y + 16 * sc)
        cr.show_text(stat_s)
        pad_t = int(24 * sc)
    else:
        # При большом масштабе переносим Min/Max на вторую строку без наложения
        cr.move_to(lx_txt, y + 31 * sc)
        cr.show_text(stat_s)
        pad_t = int(38 * sc)

    if len(data) < 2:
        return

    pad_l, pad_r, pad_b = 10, 10, 8
    pw = max(10.0, w - pad_l - pad_r)
    ph = max(10.0, h - pad_t - pad_b)
    step = pw / float(MAX_PTS - 1)
    x_start = (x + w - pad_r) - (len(data) - 1) * step

    pts = []
    span = max(0.1, float(vmax - vmin))
    for i, val in enumerate(data):
        norm = max(0.0, min(1.0, (val - vmin) / span))
        px = x_start + i * step
        py = (y + h - pad_b) - norm * ph
        pts.append((px, py))

    cr.save()
    cr.rectangle(x + 2, y + pad_t - 2, w - 4, ph + 6)
    cr.clip()

    cr.move_to(pts[0][0], pts[0][1])
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]; x1, y1 = pts[i + 1]
        mx = (x0 + x1) * 0.5
        cr.curve_to(mx, y0, mx, y1, x1, y1)

    cr.line_to(pts[-1][0], y + h - pad_b)
    cr.line_to(pts[0][0], y + h - pad_b)
    cr.close_path()
    grad = cairo.LinearGradient(0, y + pad_t, 0, y + h - pad_b)
    grad.add_color_stop_rgba(0.0, r, g, b, 0.34)
    grad.add_color_stop_rgba(1.0, r, g, b, 0.02)
    cr.set_source(grad)
    cr.fill()

    cr.move_to(pts[0][0], pts[0][1])
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]; x1, y1 = pts[i + 1]
        mx = (x0 + x1) * 0.5
        cr.curve_to(mx, y0, mx, y1, x1, y1)
    cr.set_source_rgb(r, g, b)
    cr.set_line_width(2.1)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.stroke()

    lx, ly = pts[-1]
    cr.arc(lx, ly, 3.2, 0, 6.283)
    cr.fill()

    if _hover_x is not None and x_start <= _hover_x <= pts[-1][0]:
        idx = int(round((_hover_x - x_start) / step))
        idx = max(0, min(len(pts) - 1, idx))
        hx, hy = pts[idx]
        cr.set_source_rgba(1, 1, 1, 0.45)
        cr.set_line_width(1.0)
        cr.move_to(hx, y + pad_t); cr.line_to(hx, y + h - pad_b); cr.stroke()
        cr.set_source_rgb(1, 1, 1)
        cr.arc(hx, hy, 3.5, 0, 6.283); cr.fill()
        sec_ago = len(pts) - 1 - idx
        tip = f"-{sec_ago}s: {fmt_fn(data[idx])} {unit}"
        cr.set_font_size(10.0 * __import__('hidpi_ui').get_ui_scale())
        te = cr.text_extents(tip)
        tx = min(x + w - te.width - 12, max(x + 10, hx + 6))
        cr.set_source_rgba(0.05, 0.08, 0.15, 0.88)
        cr.rectangle(tx - 4, y + pad_t, te.width + 8, 15); cr.fill()
        cr.set_source_rgb(1, 1, 1)
        cr.move_to(tx, y + pad_t + 11); cr.show_text(tip)

    cr.restore()

def _on_draw(widget, cr):
    cr.set_antialias(cairo.ANTIALIAS_BEST)
    alloc = widget.get_allocation()
    W, H = float(alloc.width), float(alloc.height)
    bg_col, brd_col, c_freq, c_temp, c_watt = _get_chart_theme()

    import lang_ui
    tr = lang_ui._map_text
    gap = 10.0
    if W >= 620:
        cw = (W - gap * 2) / 3.0
        ch = H
        max_f = max(2.4, (max(hist_mhz) / 1000.0) if hist_mhz else 2.4)
        _draw_lane(cr, 0, 0, cw, ch, tr("Freq"), "GHz", [v / 1000.0 for v in hist_mhz], 0.4, max_f, c_freq, bg_col, brd_col, lambda v: f"{v:.2f}")
        _draw_lane(cr, cw + gap, 0, cw, ch, tr("Temp"), "°C", hist_temp, 30.0, 95.0, c_temp, bg_col, brd_col, lambda v: f"{v:.0f}")
        _draw_lane(cr, (cw + gap) * 2, 0, cw, ch, tr("Power"), "W", hist_watts, 0.0, max(35.0, max(hist_watts) if hist_watts else 35.0), c_watt, bg_col, brd_col, lambda v: f"{v:.1f}")
    else:
        ch = (H - gap * 2) / 3.0
        max_f = max(2.4, (max(hist_mhz) / 1000.0) if hist_mhz else 2.4)
        _draw_lane(cr, 0, 0, W, ch, tr("Freq"), "GHz", [v / 1000.0 for v in hist_mhz], 0.4, max_f, c_freq, bg_col, brd_col, lambda v: f"{v:.2f}")
        _draw_lane(cr, 0, ch + gap, W, ch, tr("Temp"), "°C", hist_temp, 30.0, 95.0, c_temp, bg_col, brd_col, lambda v: f"{v:.0f}")
        _draw_lane(cr, 0, (ch + gap) * 2, W, ch, tr("Power"), "W", hist_watts, 0.0, max(35.0, max(hist_watts) if hist_watts else 35.0), c_watt, bg_col, brd_col, lambda v: f"{v:.1f}")
    return False

def _on_motion(widget, ev):
    global _hover_x
    _hover_x = ev.x
    widget.queue_draw()
    return False

def _on_leave(widget, ev):
    global _hover_x
    _hover_x = None
    widget.queue_draw()
    return False

def _attach_chart_ui():
    global _chart_attached, _da
    if _chart_attached:
        return False
    import lang_ui
    tr = lang_ui._map_text

    for win in Gtk.Window.list_toplevels():
        st = [win]
        while st:
            w = st.pop()
            if isinstance(w, Gtk.Frame) and any(k in (w.get_label() or "") for k in (
                "Статистика системы", "System Statistics", "Статистика системи",
                "Statystyki systemu", "Systemstatistiken", "Statistiques système",
                "Estadísticas del sistema", "Estatísticas do sistema", "Statistiche di sistema", "系统统计", "システム統計"
            )):
                parent_box = w.get_parent()
                if isinstance(parent_box, Gtk.Box):
                    fr = Gtk.Frame(label="📈 " + tr("Live Telemetry"))
                    fr.set_margin_top(6); fr.set_margin_bottom(4)
                    fr.set_hexpand(True)

                    _da = Gtk.DrawingArea()
                    _da.set_size_request(-1, int(130 * __import__('hidpi_ui').get_ui_scale()))
                    _da.set_hexpand(True)
                    _da.set_margin_top(8); _da.set_margin_bottom(8)
                    _da.set_margin_start(10); _da.set_margin_end(10)
                    _da.add_events(Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
                    _da.connect("draw", _on_draw)
                    _da.connect("motion-notify-event", _on_motion)
                    _da.connect("leave-notify-event", _on_leave)

                    fr.add(_da)
                    parent_box.pack_start(fr, True, True, 0)
                    fr.show_all()
                    _chart_attached = True
                    _sample_metrics()
                    return False
            if hasattr(w, "get_children"):
                st.extend(w.get_children())
    return True

GLib.timeout_add(450, _attach_chart_ui)
GLib.timeout_add(1000, _sample_metrics)


