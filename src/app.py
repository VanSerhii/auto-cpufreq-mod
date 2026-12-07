
def _sync_widget_skin(theme_name):
    try:
        import os, json
        sudo_user = os.environ.get("SUDO_USER")
        home = os.path.expanduser(f"~{sudo_user}") if sudo_user else os.path.expanduser("~")
        cfg_dir = os.path.join(home, ".config", "auto-cpufreq")
        os.makedirs(cfg_dir, exist_ok=True)
        cfg_file = os.path.join(cfg_dir, "ui_theme.json")
        with open(cfg_file, "w", encoding="utf-8") as f:
            json.dump({"theme": theme_name}, f, ensure_ascii=False)
        if sudo_user:
            import pwd
            pw = pwd.getpwnam(sudo_user)
            os.chown(cfg_dir, pw.pw_uid, pw.pw_gid)
            os.chown(cfg_file, pw.pw_uid, pw.pw_gid)
    except Exception:
        pass

from gi.repository import GLib
GLib.set_prgname("auto-cpufreq-full")
import gi
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk

from importlib.metadata import PackageNotFoundError, version as package_version
from os.path import isdir
from subprocess import PIPE, run
from threading import Thread
import time

from auto_cpufreq.gui.diagnostics import diagnostics
from auto_cpufreq.gui.refresh_bridge import GtkRefreshBridge
from auto_cpufreq.gui.refresh_timer import GtkRefreshTimer
from auto_cpufreq.gui.report_view import SystemReportView

from auto_cpufreq.config.config import config
from auto_cpufreq.core import check_for_update, daemon_is_running
from auto_cpufreq.globals import GITHUB, IS_INSTALLED_WITH_SNAP
from auto_cpufreq.gui.desktop import open_containing_folder
from auto_cpufreq.gui.monitor_view import MonitorModeView
from auto_cpufreq.gui.objects import (
    BluetoothBootControl, CPUTurboOverride, DaemonNotRunningView,
    DropDownMenu, RadioButtonView, UpdateDialog,
)
from auto_cpufreq.modules.report_presentation import configuration_file_text
from auto_cpufreq.modules.system_info import system_info
from auto_cpufreq.power_helper import bluetoothctl_exists

if IS_INSTALLED_WITH_SNAP:
    CSS_FILE = "/snap/auto-cpufreq/current/style.css"
    ICON_FILE = "/snap/auto-cpufreq/current/icon.png"
elif isdir("/opt/auto-cpufreq/current/share"):
    CSS_FILE = "/opt/auto-cpufreq/current/share/scripts/style.css"
    ICON_FILE = "/opt/auto-cpufreq/current/share/images/icon.png"
else:
    CSS_FILE = "/usr/local/share/auto-cpufreq/scripts/style.css"
    ICON_FILE = "/usr/local/share/auto-cpufreq/images/icon.png"

CONTROL_OPTION_MARGIN = 8

DEFAULT_REFRESH_INTERVAL = 2
REFRESH_INTERVALS = (1, 2, 5)

# The daemon normally applies overrides on its next ~2 second cycle.
# Keep the affected state hidden until a later, fresh report is collected.
CONTROL_APPLY_DELAY_SECONDS = 3


def _configuration_label_text():
    return configuration_file_text(config.path, config.has_config())



import csv
import datetime
import re

class _TelemetrySessionTracker:
    def __init__(self, max_rows=3600):
        self.max_rows = max_rows
        self.rows = []
        self.reset_peaks()

    def reset_peaks(self):
        self.peak_temp = None
        self.peak_temp_time = "-"
        self.peak_freq = None
        self.peak_freq_time = "-"
        self.peak_load = None
        self.peak_load_time = "-"

    @staticmethod
    def _detect_lang():
        try:
            probe = __import__("lang_ui")._map_text("CPU Statistics")
            m = {
                "Статистика процессора": "ru",
                "Статистика процесора": "uk",
                "Statystyki procesora": "pl",
                "CPU-Statistiken": "de",
                "Statistiques CPU": "fr",
                "Estadísticas de CPU": "es",
                "Estatísticas da CPU": "pt",
                "Statistiche CPU": "it",
                "处理器统计": "zh",
                "CPU統計": "ja",
            }
            if probe in m:
                return m[probe]
        except Exception:
            pass
        return "en"

    def record(self, report_obj):
        now_str = datetime.datetime.now().strftime("%d.%m.%Y %H:%M:%S")
        time_short = now_str.split(" ")[1]
        temp_val = freq_val = load_val = None

        if report_obj is not None and not isinstance(report_obj, str):
            d = getattr(report_obj, "__dict__", {})
            for k in ("cpu_usage", "total_cpu_usage", "cpu_load", "usage"):
                if isinstance(d.get(k), (int, float)):
                    load_val = float(d[k]); break
            for k in ("avg_cpu_temp", "cpu_temp", "temp", "max_temp"):
                if isinstance(d.get(k), (int, float)) and d[k] > 0:
                    temp_val = float(d[k]); break
            for c in (d.get("cores") or d.get("cpus") or d.get("per_cpu") or []):
                cd = getattr(c, "__dict__", c if isinstance(c, dict) else {})
                f = cd.get("freq") or cd.get("frequency") or cd.get("cur_freq")
                t = cd.get("temp") or cd.get("temperature")
                if isinstance(f, (int, float)) and f > 100:
                    freq_val = max(freq_val or 0.0, float(f))
                if isinstance(t, (int, float)) and 10 <= t <= 125:
                    temp_val = max(temp_val or 0.0, float(t))

        if freq_val is None:
            try:
                import glob
                fv = [float(open(x).read().strip()) / 1000.0 for x in glob.glob("/sys/devices/system/cpu/cpu[0-9]*/cpufreq/scaling_cur_freq")]
                if fv: freq_val = max(fv)
            except Exception: pass

        if temp_val is None:
            try:
                import glob
                tv = [float(open(x).read().strip()) / 1000.0 for x in glob.glob("/sys/class/hwmon/hwmon*/temp*_input") if 10.0 <= float(open(x).read().strip()) / 1000.0 <= 125.0]
                if tv: temp_val = max(tv)
            except Exception: pass

        if load_val is None:
            try:
                import psutil
                load_val = float(psutil.cpu_percent(interval=None))
            except Exception: pass

        gov_code = "unknown"
        try:
            gov_code = open("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor").read().strip()
        except Exception: pass

        pwr_mode, pwr_cap = "ac", None
        try:
            import glob
            for bat in glob.glob("/sys/class/power_supply/BAT*"):
                pwr_cap = open(f"{bat}/capacity").read().strip()
                st = open(f"{bat}/status").read().strip()
                pwr_mode = "bat" if st == "Discharging" else "ac_bat"
                break
        except Exception: pass

        status_code = "normal"
        if temp_val is not None and temp_val >= 80.0: status_code = "hot"
        elif temp_val is not None and temp_val >= 70.0: status_code = "warm"
        elif load_val is not None and load_val >= 75.0: status_code = "high_load"
        elif load_val is not None and load_val <= 12.0: status_code = "idle"

        if temp_val is not None and (self.peak_temp is None or temp_val > self.peak_temp):
            self.peak_temp, self.peak_temp_time = temp_val, time_short
        if freq_val is not None and (self.peak_freq is None or freq_val > self.peak_freq):
            self.peak_freq, self.peak_freq_time = freq_val, time_short
        if load_val is not None and (self.peak_load is None or load_val > self.peak_load):
            self.peak_load, self.peak_load_time = load_val, time_short

        self.rows.append({
            "timestamp": now_str, "freq": freq_val, "load": load_val, "temp": temp_val,
            "gov_code": gov_code, "pwr_mode": pwr_mode, "pwr_cap": pwr_cap, "status_code": status_code,
        })
        if len(self.rows) > self.max_rows:
            self.rows.pop(0)

    def export_csv(self):
        import os
        lang = self._detect_lang()
        I18N = {
            "ru": {
                "prefix": "Отчёт_ЦП", "title": "ОТЧЁТ МОНИТОРИНГА ПРОЦЕССОРА (auto-cpufreq)",
                "gen": "Сформирован:", "cnt": "Всего замеров:", "sum": "СВОДКА ЗА СЕССИЮ",
                "sf": "Частота ЦП (МГц)", "sl": "Загрузка ЦП (%)", "st": "Температура ЦП (°C)",
                "max": "Максимум (Пик)", "avg": "Среднее значение", "min": "Минимум",
                "cols": ["Дата и время", "Макс. частота ЦП (МГц)", "Загрузка ЦП (%)", "Температура ЦП (°C)", "Режим работы", "Питание", "Состояние системы"],
                "gov": {"performance": "Производительность", "powersave": "Энергосбережение", "schedutil": "Авто (schedutil)", "ondemand": "Авто (ondemand)"},
                "ac": "От сети", "ac_bat": "От сети ({cap}%)", "bat": "Батарея {cap}% (разряд)",
                "st_map": {"hot": "Высокий нагрев!", "warm": "Повышенный нагрев", "high_load": "Высокая нагрузка ЦП", "idle": "Простой системы", "normal": "Обычная работа"},
                "comma": True,
            },
            "en": {
                "prefix": "CPU_Report", "title": "CPU MONITORING REPORT (auto-cpufreq)",
                "gen": "Generated:", "cnt": "Total samples:", "sum": "SESSION SUMMARY",
                "sf": "CPU Frequency (MHz)", "sl": "CPU Load (%)", "st": "CPU Temperature (°C)",
                "max": "Maximum (Peak)", "avg": "Average", "min": "Minimum",
                "cols": ["Timestamp", "Max CPU Freq (MHz)", "CPU Load (%)", "CPU Temp (°C)", "Governor Mode", "Power Source", "System Status"],
                "gov": {"performance": "Performance", "powersave": "Powersave", "schedutil": "Auto (schedutil)", "ondemand": "Auto (ondemand)"},
                "ac": "AC Power", "ac_bat": "AC Power ({cap}%)", "bat": "Battery {cap}% (discharging)",
                "st_map": {"hot": "High Temperature!", "warm": "Elevated Temp", "high_load": "High CPU Load", "idle": "System Idle", "normal": "Normal Operation"},
                "comma": False,
            },
            "pl": {
                "prefix": "Raport_CPU", "title": "RAPORT MONITOROWANIA PROCESORA (auto-cpufreq)",
                "gen": "Wygenerowano:", "cnt": "Liczba pomiarów:", "sum": "PODSUMOWANIE SESJI",
                "sf": "Częstotliwość CPU (MHz)", "sl": "Obciążenie CPU (%)", "st": "Temperatura CPU (°C)",
                "max": "Maksimum (Szczyt)", "avg": "Średnia", "min": "Minimum",
                "cols": ["Data i czas", "Maks. częstotliwość (MHz)", "Obciążenie CPU (%)", "Temperatura CPU (°C)", "Tryb pracy", "Zasilanie", "Stan systemu"],
                "gov": {"performance": "Wydajność", "powersave": "Oszczędzanie energii", "schedutil": "Auto (schedutil)", "ondemand": "Auto (ondemand)"},
                "ac": "Zasilacz sieciowy", "ac_bat": "Zasilacz ({cap}%)", "bat": "Bateria {cap}% (rozładowanie)",
                "st_map": {"hot": "Wysoka temperatura!", "warm": "Podwyższona temp.", "high_load": "Wysokie obciążenie CPU", "idle": "Bezczynność", "normal": "Normalna praca"},
                "comma": True,
            },
            "uk": {
                "prefix": "Звіт_ЦП", "title": "ЗВІТ МОНІТОРИНГУ ПРОЦЕСОРА (auto-cpufreq)",
                "gen": "Сформовано:", "cnt": "Всього замірів:", "sum": "ПІДСУМОК ЗА СЕСІЮ",
                "sf": "Частота ЦП (МГц)", "sl": "Завантаження ЦП (%)", "st": "Температура ЦП (°C)",
                "max": "Максимум (Пік)", "avg": "Середнє значення", "min": "Мінімум",
                "cols": ["Дата і час", "Макс. частота ЦП (МГц)", "Завантаження ЦП (%)", "Температура ЦП (°C)", "Режим роботи", "Живлення", "Стан системи"],
                "gov": {"performance": "Продуктивність", "powersave": "Енергозбереження", "schedutil": "Авто (schedutil)", "ondemand": "Авто (ondemand)"},
                "ac": "Від мережі", "ac_bat": "Від мережі ({cap}%)", "bat": "Батарея {cap}% (розряд)",
                "st_map": {"hot": "Високий нагрів!", "warm": "Підвищений нагрів", "high_load": "Високе навантаження ЦП", "idle": "Простій системи", "normal": "Звичайна робота"},
                "comma": True,
            },
        }
        tr = I18N.get(lang, I18N["en"])
        sudo_user = os.environ.get("SUDO_USER")
        home = os.path.expanduser(f"~{sudo_user}") if sudo_user else os.path.expanduser("~")
        docs_ru, docs_en = os.path.join(home, "Документы"), os.path.join(home, "Documents")
        out_dir = docs_ru if os.path.isdir(docs_ru) else (docs_en if os.path.isdir(docs_en) else home)
        fpath = os.path.join(out_dir, datetime.datetime.now().strftime(f"{tr['prefix']}_%Y-%m-%d_%H-%M-%S.csv"))

        def _fmt(v):
            if v is None: return "-"
            s_val = f"{v:.1f}"
            return s_val.replace(".", ",") if tr["comma"] else s_val

        freqs = [r["freq"] for r in self.rows if r["freq"] is not None]
        loads = [r["load"] for r in self.rows if r["load"] is not None]
        temps = [r["temp"] for r in self.rows if r["temp"] is not None]

        with open(fpath, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow([tr["title"]])
            w.writerow([tr["gen"], datetime.datetime.now().strftime("%d.%m.%Y %H:%M:%S"), tr["cnt"], len(self.rows)])
            w.writerow([])
            w.writerow([tr["sum"], tr["sf"], tr["sl"], tr["st"]])
            w.writerow([tr["max"], _fmt(max(freqs)) if freqs else "-", _fmt(max(loads)) if loads else "-", _fmt(max(temps)) if temps else "-"])
            w.writerow([tr["avg"], _fmt(sum(freqs)/len(freqs)) if freqs else "-", _fmt(sum(loads)/len(loads)) if loads else "-", _fmt(sum(temps)/len(temps)) if temps else "-"])
            w.writerow([tr["min"], _fmt(min(freqs)) if freqs else "-", _fmt(min(loads)) if loads else "-", _fmt(min(temps)) if temps else "-"])
            w.writerow([])
            w.writerow(tr["cols"])
            for r in self.rows:
                gov_txt = tr["gov"].get(r["gov_code"], r["gov_code"])
                if r["pwr_mode"] == "bat" and r["pwr_cap"]: pwr_txt = tr["bat"].format(cap=r["pwr_cap"])
                elif r["pwr_mode"] == "ac_bat" and r["pwr_cap"]: pwr_txt = tr["ac_bat"].format(cap=r["pwr_cap"])
                else: pwr_txt = tr["ac"]
                st_txt = tr["st_map"].get(r["status_code"], r["status_code"])
                w.writerow([r["timestamp"], _fmt(r["freq"]), _fmt(r["load"]), _fmt(r["temp"]), gov_txt, pwr_txt, st_txt])

        if sudo_user:
            import pwd
            pw = pwd.getpwnam(sudo_user)
            os.chown(fpath, pw.pw_uid, pw.pw_gid)
        return fpath

SESSION_TELEMETRY = _TelemetrySessionTracker()

_PEAKS_UI_TR = {
    "ru": {
        "btn": "📊 Пики / CSV", "tip": "Журнал пиковых нагрузок за сессию и экспорт в CSV",
        "win": "Пиковые нагрузки за сессию", "cnt": "Собрано замеров за сессию:",
        "pt": "Пиковая температура ЦП:", "pf": "Пиковая частота ЦП:", "pl": "Пиковая загрузка ЦП:",
        "at": "в", "nd": "нет данных", "reset": "Сбросить пики", "exp": "💾 Экспорт CSV",
        "close": "Закрыть", "saved": "✅ Сохранено:", "reset_done": "Пиковые значения сброшены."
    },
    "uk": {
        "btn": "📊 Піки / CSV", "tip": "Журнал пікових навантажень за сесію та експорт у CSV",
        "win": "Пікові навантаження за сесію", "cnt": "Зібрано замірів за сесію:",
        "pt": "Пікова температура ЦП:", "pf": "Пікова частота ЦП:", "pl": "Пікове завантаження ЦП:",
        "at": "о", "nd": "немає даних", "reset": "Скинути піки", "exp": "💾 Експорт CSV",
        "close": "Закрити", "saved": "✅ Збережено:", "reset_done": "Пікові значення скинуто."
    },
    "pl": {
        "btn": "📊 Szczyty / CSV", "tip": "Dziennik szczytowych obciążeń sesji i eksport do CSV",
        "win": "Szczytowe obciążenia w sesji", "cnt": "Zebrane pomiary w sesji:",
        "pt": "Szczytowa temperatura CPU:", "pf": "Szczytowa częstotliwość CPU:", "pl": "Szczytowe obciążenie CPU:",
        "at": "o", "nd": "brak danych", "reset": "Resetuj szczyty", "exp": "💾 Eksportuj CSV",
        "close": "Zamknij", "saved": "✅ Zapisano:", "reset_done": "Wartości szczytowe zresetowane."
    },
    "en": {
        "btn": "📊 Peaks / CSV", "tip": "Session peak loads log and CSV export",
        "win": "Session Peak Loads", "cnt": "Samples collected in session:",
        "pt": "Peak CPU Temperature:", "pf": "Peak CPU Frequency:", "pl": "Peak CPU Load:",
        "at": "at", "nd": "no data", "reset": "Reset Peaks", "exp": "💾 Export CSV",
        "close": "Close", "saved": "✅ Saved:", "reset_done": "Peak values have been reset."
    }
}

def _get_peaks_ui():
    lang = _TelemetrySessionTracker._detect_lang()
    return _PEAKS_UI_TR.get(lang, _PEAKS_UI_TR["en"])


class ToolWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title="auto-cpufreq-full")
        self.set_default_size(920, 680)
        self.set_border_width(10)
        self.set_resizable(True)
        self.refresh_pending = False
        self.refresh_interval = DEFAULT_REFRESH_INTERVAL
        self.pending_power_updates = set()
        self.pending_power_release = set()
        self.power_apply_sources = {}
        self.destroyed = False
        self._update_check_pending = False
        self._refresh_bridge = GtkRefreshBridge(
            self._collect_report,
            component="GTK dashboard",
            diagnostics=diagnostics,
            active=lambda: not self.destroyed,
            interval=lambda: self.refresh_interval,
            on_report=self._apply_refresh,
            on_error=self._finish_refresh_error,
            before_ack=self._run_pending_refresh,
            thread_name="gtk-dashboard-refresh",
        )
        self._refresh_coordinator = self._refresh_bridge.coordinator
        self._refresh_timer = GtkRefreshTimer(
            coordinator=self._refresh_coordinator,
            request=self._refresh_coordinator.request_if_idle,
            active=lambda: not self.destroyed,
            diagnostics=diagnostics,
            component="GTK dashboard",
            interval=self.refresh_interval,
        )
        self.connect("destroy", self._cleanup_refresh)
        diagnostics.info("GTK window created")
        self.load_css()
        pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(
            filename=ICON_FILE,
            width=500,
            height=500,
            preserve_aspect_ratio=True,
        )
        self.set_icon(pixbuf)
        self.build()

    def _show_peaks_dialog(self, _button):
        t = self._telemetry
        ui = _get_peaks_ui()
        if hasattr(self, "peaks_button"):
            self.peaks_button.set_label(ui["btn"])
            self.peaks_button.set_tooltip_text(ui["tip"])

        win = Gtk.Window(title=ui["win"])
        win.set_transient_for(self)
        win.set_modal(True)
        win.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
        win.set_default_size(470, 275)

        root_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root_box.set_margin_top(14); root_box.set_margin_bottom(14)
        root_box.set_margin_start(16); root_box.set_margin_end(16)

        frame = Gtk.Frame(label=f"  {ui['btn']}  ")
        card_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        card_box.set_margin_top(12); card_box.set_margin_bottom(12)
        card_box.set_margin_start(14); card_box.set_margin_end(14)

        def _summary():
            pt = f"<span foreground='#fb923c' weight='bold'>{t.peak_temp:.1f} °C</span> <span foreground='#94a3b8'>({ui['at']} {t.peak_temp_time})</span>" if t.peak_temp is not None else ui["nd"]
            pf = f"<span foreground='#38bdf8' weight='bold'>{t.peak_freq:.0f} MHz</span> <span foreground='#94a3b8'>({ui['at']} {t.peak_freq_time})</span>" if t.peak_freq is not None else ui["nd"]
            pl = f"<span foreground='#34d399' weight='bold'>{t.peak_load:.1f} %</span> <span foreground='#94a3b8'>({ui['at']} {t.peak_load_time})</span>" if t.peak_load is not None else ui["nd"]
            return (
                f"<b>{ui['cnt']}</b>  <span weight='bold'>{len(t.rows)}</span>\n\n"
                f"🌡  <b>{ui['pt']}</b>   {pt}\n"
                f"⚡  <b>{ui['pf']}</b>   {pf}\n"
                f"📈  <b>{ui['pl']}</b>   {pl}"
            )

        lbl = Gtk.Label()
        lbl.set_markup(_summary())
        lbl.set_xalign(0.0)
        card_box.pack_start(lbl, True, True, 0)

        status_lbl = Gtk.Label(label="")
        status_lbl.set_xalign(0.0)
        status_lbl.set_line_wrap(True)
        card_box.pack_start(status_lbl, False, False, 0)

        frame.add(card_box)
        root_box.pack_start(frame, True, True, 0)

        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        btn_reset = Gtk.Button(label=ui["reset"])
        btn_exp = Gtk.Button(label=ui["exp"])
        btn_close = Gtk.Button(label=ui["close"])

        def _on_reset(_):
            t.reset_peaks()
            lbl.set_markup(_summary())
            status_lbl.set_markup(f"<span foreground='#fbbf24'>{ui['reset_done']}</span>")

        def _on_export(_):
            try:
                saved_path = t.export_csv()
                status_lbl.set_markup(f"<span foreground='#10b981'>{ui['saved']} {saved_path}</span>")
            except Exception as exc:
                status_lbl.set_markup(f"<span foreground='#ef4444'>Error: {exc}</span>")

        btn_reset.connect("clicked", _on_reset)
        btn_exp.connect("clicked", _on_export)
        btn_close.connect("clicked", lambda *_: win.destroy())

        btn_row.pack_start(btn_reset, False, False, 0)
        btn_row.pack_start(btn_exp, False, False, 0)
        btn_row.pack_end(btn_close, False, False, 0)
        root_box.pack_end(btn_row, False, False, 0)

        win.add(root_box)
        win.show_all()

    def main(self):
        self.report_view = SystemReportView()

        controls_frame = Gtk.Frame()
        controls_heading = Gtk.Label(label="Controls", name="bold")
        controls_heading.set_halign(Gtk.Align.START)
        controls_frame.set_label_widget(controls_heading)

        controls_box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=10,
        )
        controls_box.set_margin_top(8)
        controls_box.set_margin_bottom(8)
        controls_box.set_margin_start(10)
        controls_box.set_margin_end(10)
        controls_frame.add(controls_box)

        controls_actions = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=10,
        )
        controls_actions.set_halign(Gtk.Align.END)
        controls_box.pack_start(controls_actions, False, False, 0)

        self.menu = DropDownMenu(self)
        self._add_refresh_interval_menu()
        self._telemetry = SESSION_TELEMETRY
        self.peaks_button = Gtk.Button(label="📊 Пики / CSV")
        self.peaks_button.set_tooltip_text("Журнал пиковых нагрузок за сессию и экспорт в CSV")
        self.peaks_button.connect("clicked", self._show_peaks_dialog)
        controls_actions.pack_end(self.menu, False, False, 0)
        controls_actions.pack_end(self.peaks_button, False, False, 0)
        self.power_button = Gtk.Button(label=__import__("power_ui").get_power_tr()["btn"])
        self.power_button.set_tooltip_text(__import__("power_ui").get_power_tr()["tip"])
        self.power_button.connect("clicked", lambda _: __import__("power_ui").open_power_window(self))
        controls_actions.pack_end(self.power_button, False, False, 0)

        self.governor_control = RadioButtonView()
        self.governor_control.label.set_xalign(0.0)
        self.governor_control.default.set_margin_start(CONTROL_OPTION_MARGIN)
        controls_box.pack_start(self.governor_control, False, False, 0)

        self.control_label_group = Gtk.SizeGroup(
            mode=Gtk.SizeGroupMode.HORIZONTAL
        )
        self.control_label_group.add_widget(self.governor_control.label)
        self.control_option_groups = [
            Gtk.SizeGroup(mode=Gtk.SizeGroupMode.HORIZONTAL)
            for _ in range(3)
        ]
        for group, button in zip(
            self.control_option_groups,
            (
                self.governor_control.default,
                self.governor_control.powersave,
                self.governor_control.performance,
            ),
        ):
            group.add_widget(button)
            button.set_halign(Gtk.Align.START)

        turbo_state, _ = system_info.turbo_on()
        if turbo_state is not None:
            self.turbo_control = CPUTurboOverride()
            self.turbo_control.label.set_xalign(0.0)
            self.turbo_control.auto.set_margin_start(CONTROL_OPTION_MARGIN)
            controls_box.pack_start(self.turbo_control, False, False, 0)
            self.control_label_group.add_widget(self.turbo_control.label)
            for group, button in zip(
                self.control_option_groups,
                (
                    self.turbo_control.auto,
                    self.turbo_control.never,
                    self.turbo_control.always,
                ),
            ):
                group.add_widget(button)
                button.set_halign(Gtk.Align.START)

        if bluetoothctl_exists:
            self.bluetooth_control = BluetoothBootControl(
                show_advanced_button=False
            )
            controls_actions.pack_end(
                self.bluetooth_control.advanced_btn,
                False,
                False,
                0,
            )
            self.bluetooth_control.label.set_xalign(0.0)
            self.bluetooth_control.on_btn.set_margin_start(
                CONTROL_OPTION_MARGIN
            )
            self.control_label_group.add_widget(
                self.bluetooth_control.label
            )
            self.control_option_groups[0].add_widget(
                self.bluetooth_control.on_btn
            )
            self.control_option_groups[1].add_widget(
                self.bluetooth_control.off_btn
            )
            self.bluetooth_control.on_btn.set_halign(Gtk.Align.START)
            self.bluetooth_control.off_btn.set_halign(Gtk.Align.START)
            spacer = Gtk.Label()
            self.control_option_groups[2].add_widget(spacer)
            self.bluetooth_control.inner_box.pack_start(
                spacer, True, True, 0
            )
            controls_box.pack_start(
                self.bluetooth_control, False, False, 0
            )

        config_row = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL, spacing=6
        )
        self.config_label = Gtk.Label(
            label=_configuration_label_text()
        )
        self.config_label.set_halign(Gtk.Align.START)
        self.config_label.set_xalign(0)
        self.config_label.set_line_wrap(True)
        config_row.pack_start(self.config_label, True, True, 0)

        self.config_folder_button = Gtk.Button.new_from_icon_name(
            "folder-open-symbolic", Gtk.IconSize.BUTTON
        )
        self.config_folder_button.set_relief(Gtk.ReliefStyle.NONE)
        self.config_folder_button.set_tooltip_text(
            "Open configuration folder"
        )
        self.config_folder_button.connect(
            "clicked", self._open_config_folder
        )
        config_row.pack_start(
            self.config_folder_button, False, False, 0
        )
        controls_box.pack_start(config_row, False, False, 0)

        self.report_view.prepend_right(controls_frame)

        # Applying… continues to address the shared
        # observed governor/Turbo rows directly.
        self.power_values = self.report_view.power_values

        self.refresh_error_label = Gtk.Label(label="")
        self.refresh_error_label.set_halign(Gtk.Align.START)
        self.refresh_error_label.set_xalign(0)
        self.refresh_error_label.set_no_show_all(True)

        self.scrolled = Gtk.ScrolledWindow()
        self.scrolled.set_policy(
            Gtk.PolicyType.NEVER,
            Gtk.PolicyType.AUTOMATIC,
        )
        self.scrolled.set_can_focus(True)
        self.scrolled.add(self.report_view)

        main_box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=8,
        )
        main_box.pack_start(
            self.refresh_error_label, False, False, 0
        )
        main_box.pack_start(self.scrolled, True, True, 0)
        self.add(main_box)

        self.refresh_in_thread()
        self._schedule_refresh()

    def begin_power_state_apply(self, key):
        if (
            self.destroyed
            or key not in getattr(self, "power_values", {})
        ):
            return False

        source_id = self.power_apply_sources.pop(key, None)
        if source_id is not None:
            GLib.source_remove(source_id)

        # A newer action for this field supersedes any older
        # release that was waiting behind an in-flight refresh.
        self.pending_power_release.discard(key)
        self.pending_power_updates.add(key)
        self.power_values[key].set_text("Applying…")
        return True

    def finish_power_state_apply(self, key, success):
        if (
            self.destroyed
            or key not in self.pending_power_updates
        ):
            return False

        if not success:
            self.pending_power_updates.discard(key)
            self.pending_power_release.discard(key)
            self.request_refresh()
            return True

        source_id = GLib.timeout_add_seconds(
            CONTROL_APPLY_DELAY_SECONDS,
            self._release_power_state_apply,
            key,
        )
        self.power_apply_sources[key] = source_id
        return True

    def _release_power_state_apply(self, key):
        self.power_apply_sources.pop(key, None)

        if (
            self.destroyed
            or key not in self.pending_power_updates
        ):
            return False

        # Never let a report that started before this point replace
        # "Applying…". If one is already running, queue a fresh one.
        if self.refresh_in_progress:
            self.pending_power_release.add(key)
            self.refresh_pending = True
            return False

        self.pending_power_updates.discard(key)
        self.refresh_in_thread()
        return False

    def _open_config_folder(self, _button):
        open_containing_folder(self, config.path)

    def _add_refresh_interval_menu(self):
        refresh_item = Gtk.MenuItem(
            label="Refresh interval"
        )
        refresh_menu = Gtk.Menu()
        group = None

        for seconds in REFRESH_INTERVALS:
            label = (
                f"{seconds} second"
                if seconds == 1
                else f"{seconds} seconds"
            )

            item = Gtk.RadioMenuItem.new_with_label(
                group,
                label,
            )

            if group is None:
                group = item.get_group()

            item.set_active(
                seconds == self.refresh_interval
            )

            item.connect(
                "toggled",
                self._on_refresh_interval_selected,
                seconds,
            )

            refresh_menu.append(item)

        refresh_item.set_submenu(refresh_menu)

        self.menu.menu.prepend(
            Gtk.SeparatorMenuItem()
        )
        self.menu.menu.prepend(refresh_item)
        self.menu.menu.show_all()

    def _on_refresh_interval_selected(
        self,
        item,
        seconds,
    ):
        if item.get_active():
            self.set_refresh_interval(seconds)

    def set_refresh_interval(self, seconds):
        if seconds not in REFRESH_INTERVALS:
            return

        if seconds == self.refresh_interval:
            return

        self.refresh_interval = seconds
        self._refresh_timer.set_interval(seconds)
        diagnostics.info("GTK refresh interval set to %ds", seconds)
        self._schedule_refresh()
        self.request_refresh()

    @property
    def refresh_in_progress(self):
        """Single authoritative collection/delivery state."""
        return self._refresh_coordinator.in_progress

    @property
    def refresh_id(self):
        """Active periodic timer source, exposed for legacy UI inspection."""
        return self._refresh_timer.source_id

    def _schedule_refresh(self):
        self._refresh_timer.start()

    def request_refresh(self):
        return self.refresh_in_thread()

    def _run_pending_refresh(self):
        if (
            not self.refresh_pending
            or self.destroyed
        ):
            return

        self.refresh_pending = False

        # These fields waited for an older report to finish.
        # The refresh started below is therefore the first report
        # collected after their apply delay elapsed.
        for key in self.pending_power_release:
            self.pending_power_updates.discard(key)
        self.pending_power_release.clear()

        self._refresh_coordinator.request()

    def _cleanup_refresh(self, *_args):
        if self.destroyed:
            return
        self.destroyed = True
        # Free UI resources before optional diagnostic I/O. The destroy
        # signal and explicit teardown may both call this method.
        self._refresh_coordinator.close()
        self.refresh_pending = False

        self._refresh_timer.stop()

        for source_id in self.power_apply_sources.values():
            GLib.source_remove(source_id)
        self.power_apply_sources.clear()
        self.pending_power_updates.clear()
        self.pending_power_release.clear()
        try:
            diagnostics.set_error_callback(None)
            diagnostics.info("GTK window closing")
        except Exception:
            pass  # Broken diagnostics must never prevent GTK shutdown.

    def show_debug_log_error(self, message):
        if self.destroyed:
            return
        dialog = Gtk.MessageDialog(
            transient_for=self,
            message_type=Gtk.MessageType.WARNING,
            buttons=Gtk.ButtonsType.CLOSE,
            text="GUI debug logging error",
        )
        dialog.format_secondary_text(message)
        dialog.connect("response", lambda widget, response: widget.destroy())
        dialog.show_all()

    def snap(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        # reference: https://forum.snapcraft.io/t/pkexec-not-found-python-gtk-gnome-app/36579
        label = Gtk.Label(label="GUI not available due to Snap package confinement limitations.\nPlease install auto-cpufreq using auto-cpufreq-installer\nVisit the GitHub repo for more info")
        label.set_justify(Gtk.Justification.CENTER)
        button = Gtk.LinkButton.new_with_label(
            uri=GITHUB,
            label="GitHub Repo"
        )
        
        box.pack_start(label, False, False, 0)
        box.pack_start(button, False, False, 0)
        self.add(box)

    def handle_update(self):
        """Check for updates without blocking the GTK event loop."""
        if self.destroyed or self._update_check_pending:
            return False
        self._update_check_pending = True
        try:
            Thread(
                target=self._check_update_async,
                daemon=True, name="gtk-update-check",
            ).start()
        except RuntimeError as error:
            self._update_check_pending = False
            # An optional version check must not prevent GTK from starting.
            try:
                diagnostics.warning("Cannot start GTK update check: %s", error)
            except Exception:
                pass
        return False

    def _check_update_async(self):
        # No redirect_stdout here: stdout is process-global and redirecting
        # it from a thread could interfere with concurrent debug output.
        try:
            available_tag = check_for_update()
            error = None
        except Exception as exc:
            available_tag, error = None, exc
        try:
            GLib.idle_add(self._finish_update_check, available_tag, error)
        except Exception as exc:
            diagnostics.warning("Cannot deliver GTK update result: %s", exc)

    def _finish_update_check(self, available_tag, error):
        self._update_check_pending = False
        if self.destroyed:
            return False
        if error is not None:
            diagnostics.warning("Update check failed: %s", error)
            return False
        if not available_tag:
            return False

        try:
            installed_version = package_version("auto-cpufreq-full")
        except (PackageNotFoundError, ValueError):
            installed_version = "unknown"

        dialog = UpdateDialog(
            self,
            f"Current version: {installed_version}",
            f"Latest version: {available_tag}",
        )
        response = dialog.run()
        dialog.destroy()
        if self.destroyed or response != Gtk.ResponseType.YES:
            return False
        self.set_sensitive(False)
        try:
            Thread(target=self._run_update, daemon=True).start()
        except RuntimeError as error:
            # Restore the window even if the update worker cannot start.
            return self._finish_update(None, error)
        return False

    def _run_update(self):
        try:
            updater = run(
                ["pkexec", "auto-cpufreq-full", "--update"],
                input="y\n",
                text=True,
                stderr=PIPE,
            )
            error = None
        except OSError as exc:
            updater = None
            error = exc

        if not self.destroyed:
            GLib.idle_add(
                self._finish_update,
                updater,
                error,
            )

    def _finish_update(self, updater, error):
        if self.destroyed:
            return False
        self.set_sensitive(True)

        if error is not None:
            message = str(error)
        elif updater is None:
            message = "Update command failed to start"
        elif updater.returncode == 0:
            message = None
        elif updater.returncode == 126:
            message = "Authorization was cancelled"
        elif updater.returncode == 127:
            message = "Authorization failed"
        else:
            message = (updater.stderr or "").strip() or (
                "Update failed with exit status "
                f"{updater.returncode}"
            )

        if message is not None:
            dialog = Gtk.MessageDialog(
                self,
                0,
                Gtk.MessageType.ERROR,
                Gtk.ButtonsType.OK,
                "Error updating",
            )
            dialog.format_secondary_text(message)
            dialog.run()
            dialog.destroy()
            return False

        success = Gtk.MessageDialog(
            self,
            0,
            Gtk.MessageType.INFO,
            Gtk.ButtonsType.OK,
            "Update successful",
        )
        success.format_secondary_text(
            "The app will now close. Please reopen to apply changes"
        )
        success.run()
        success.destroy()
        self.destroy()
        return False

    def daemon_not_running(self):
        self.box = DaemonNotRunningView(self)
        self.add(self.box)

    def monitor_mode(self):
        self.monitor_view = MonitorModeView(
            self,
            SystemReportView(),
            refresh_interval=self.refresh_interval,
        )
        self.add(self.monitor_view)

    def build(self):
        if IS_INSTALLED_WITH_SNAP: self.snap()
        elif daemon_is_running(): self.main()
        else: self.daemon_not_running()

    def load_css(self):
        screen = Gdk.Screen.get_default()
        self.gtk_provider = Gtk.CssProvider()
        self.gtk_context = Gtk.StyleContext()
        self.gtk_context.add_provider_for_screen(screen, self.gtk_provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.gtk_provider.load_from_file(Gio.File.new_for_path(CSS_FILE))

    def refresh_in_thread(self):
        """Explicit refresh requests may queue one successor if busy.

        Periodic ticks use GtkRefreshTimer and skip occupied collections.
        """
        if self.destroyed:
            return False
        if self._refresh_coordinator.in_progress:
            self.refresh_pending = True
            diagnostics.debug("GTK refresh requested during active collection")
            return True
        try:
            self._refresh_coordinator.request()
        except RuntimeError as error:
            # The periodic timer can retry when worker creation recovers.
            self._finish_refresh_error(str(error))
            return False
        return True

    def _collect_report(self):
        return system_info.generate_system_report()

    def _apply_refresh(self, report):
        SESSION_TELEMETRY.record(report)
        try:
            win = self.get_toplevel()
            if hasattr(win, "peaks_button"):
                u = _get_peaks_ui()
                win.peaks_button.set_label(u["btn"])
                win.peaks_button.set_tooltip_text(u["tip"])
            if hasattr(win, "power_button"):
                pu = __import__("power_ui").get_power_tr()
                win.power_button.set_label(pu["btn"])
                win.power_button.set_tooltip_text(pu["tip"])
        except Exception:
            pass
        if self.destroyed:
            return False

        started = time.monotonic()
        try:
            self.report_view.apply_report(
                report,
                self.pending_power_updates,
            )
            self.config_label.set_text(
                _configuration_label_text()
            )
            self.refresh_error_label.hide()
        except Exception as error:
            diagnostics.exception("GTK dashboard render failed")
            self.refresh_error_label.set_text(
                "Unable to refresh system information: "
                f"{error}"
            )
            self.refresh_error_label.show()
        finally:
            try:
                diagnostics.record_duration(
                    "GTK dashboard render",
                    time.monotonic() - started,
                    slow_after=1.0,
                )
            except Exception:
                pass
        return False

    def _finish_refresh_error(self, message):
        if self.destroyed:
            return False

        diagnostics.warning("GTK dashboard collection error: %s", message)
        self.refresh_error_label.set_text(
            "Unable to refresh system information: "
            f"{message}"
        )
        self.refresh_error_label.show()
        return False
