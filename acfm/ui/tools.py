"""Tools: stress test, busiest programs, and saving of readings."""
import os
import subprocess
import time
from gettext import gettext as _
from pathlib import Path

from gi.repository import Adw, Gio, GLib, Gtk

from .. import VERSION, burn
from ..core.history import History
from ..core.processes import ProcessList
from . import labels
from .pages import Page, fact_row
from .scenes import TestDial

MINUTES = (1, 3, 5, 10, 30)
STALE_SECONDS = 6
PROCESS_SECONDS = 2


class ToolsPage(Page):
    def __init__(self, client):
        super().__init__(client)
        self.facts = {}
        self.snapshot = None
        self.history = History()
        self._build_stress()
        self._build_processes()
        self._build_files()

    # ---- stress test ---------------------------------------------------

    def _build_stress(self):
        self.workers, self.stress_timer = [], None
        self.heading(
            _("Stress test"),
            _("Loads every core to check the cooling. It stops by itself when the "
              "processor gets too hot. The thermal guard stays on."))
        self.dial = TestDial()
        side = self.group()
        self.length = Adw.ComboRow(title=_("Duration"), model=Gtk.StringList.new(
            [_("{count} min").format(count=m) for m in MINUTES]))
        self.stop_at = Adw.SpinRow.new_with_range(60, 105, 1)
        self.stop_at.set_title(_("Stop at, °C"))
        self.stop_at.set_value(90)
        self.stop_at.connect("notify::value", lambda *_a: self._show_dial())
        self.result = fact_row(_("Last result"))
        self.result.set_visible(False)
        for row in (self.length, self.stop_at, self.result):
            side.add(row)
        self.button = Gtk.Button(halign=Gtk.Align.CENTER, margin_top=18)
        self.button.connect("clicked", self._on_stress)
        side.add(self.button)
        self.split(self.dial, side)
        side.set_valign(Gtk.Align.CENTER)
        self._show_button()

    def _show_dial(self):
        if not self.snapshot:
            return
        heat = self.snapshot["sample"]["temperature"]
        row = self.history.rows[-1]
        if self.running:
            left = max(0, self.seconds - (time.time() - self.started))
            part = 1 - left / self.seconds
            middle = _("{time} left").format(time=f"{int(left) // 60}:{int(left) % 60:02d}")
            small = f"{labels.ghz(row['average_khz'])}, {labels.watts(row['power'])}"
            if self.snapshot["guard"]["active"]:
                middle = _("Thermal guard")
        else:
            part, middle, small = 0.0, _("Ready to start"), ""
        if not self.facts.get("temp_source"):
            middle, small = _("No temperature sensor"), ""
        self.dial.update(part, heat, self.stop_at.get_value(),
                         (labels.degrees(heat), middle, small), self.running)

    def on_capabilities(self, facts):
        self.facts = facts
        if facts["temp_critical"]:
            self.stop_at.set_value(facts["temp_critical"] - 2)
        if not facts["temp_source"]:
            self.button.set_sensitive(False)

    @property
    def running(self):
        return self.stress_timer is not None

    def _show_button(self):
        self.button.set_label(_("Stop") if self.running else _("Start"))
        self.button.set_css_classes(
            ["pill", "destructive-action" if self.running else "suggested-action"])
        self.length.set_sensitive(not self.running)
        self.stop_at.set_sensitive(not self.running)

    def _on_stress(self, _button):
        if self.running:
            self.stop_stress(_("Stopped by you"))
        else:
            self.start_stress(60 * MINUTES[self.length.get_selected()])

    def start_stress(self, seconds):
        self.started = self.fresh = time.time()
        self.held = []
        self.seconds = seconds
        command = ["/usr/bin/python3", "-I", burn.__file__, str(seconds),
                   str(os.getpid())]
        for _index in range(self.facts["threads"]):
            self.workers.append(subprocess.Popen(command, stdin=subprocess.DEVNULL))
        # Its own timer, so that the test is watched in a hidden window too.
        self.stress_timer = GLib.timeout_add_seconds(1, self._watch_stress)
        self._show_button()
        self._watch_stress()

    def _watch_stress(self):
        now = time.time()
        left = self.seconds - (now - self.started)
        if left <= 0:
            self.stop_stress(_("Finished"))
            return False
        if now - self.fresh > STALE_SECONDS:
            self.stop_stress(_("Stopped, because the readings stopped coming"))
            return False
        self.client.refresh()
        return True

    def stop_stress(self, reason):
        if not self.running:
            return
        GLib.source_remove(self.stress_timer)
        self.stress_timer = None
        for worker in self.workers:
            worker.kill()
        for worker in self.workers:
            worker.wait()
        self.workers = []
        self._show_button()
        parts = [reason]
        heat = self.history.summary("temperature", self.started)
        if heat:
            parts.append(_("up to {value}").format(value=labels.degrees(heat[2])))
        speed = self.history.summary("average_khz", self.started)
        if speed:
            parts.append(_("average {value}").format(value=labels.ghz(speed[1])))
        power = self.history.summary("power", self.started)
        if power:
            parts.append(_("up to {value}").format(value=labels.watts(power[2])))
        if held := labels.held_back(self.held):
            parts.append(_("held back by: {reasons}").format(reasons=held))
        self.result.value.set_label(", ".join(parts))
        self.result.set_visible(True)

    def on_snapshot(self, snapshot):
        self.snapshot = snapshot
        self.history.add(snapshot)
        self.fresh = time.time()
        self._show_dial()
        if not self.running:
            return
        self.held.append(snapshot["sample"]["held"])
        heat = snapshot["sample"]["temperature"]
        if heat is None or heat >= self.stop_at.get_value():
            self.stop_stress(_("Stopped, too hot"))

    # ---- programs ------------------------------------------------------

    def _build_processes(self):
        self.processes = ProcessList()
        self.process_group = self.group(
            _("Busiest programs"), _("Share of the whole processor."))
        self.process_rows = []
        self.process_timer = None
        self.connect("map", lambda *_a: self._watch_processes(True))
        self.connect("unmap", lambda *_a: self._watch_processes(False))

    def _watch_processes(self, wanted):
        if wanted and self.process_timer is None:
            self._show_processes()
            self.process_timer = GLib.timeout_add_seconds(
                PROCESS_SECONDS, self._show_processes)
        elif not wanted and self.process_timer is not None:
            GLib.source_remove(self.process_timer)
            self.process_timer = None

    def _show_processes(self):
        found = self.processes.busiest()
        while len(self.process_rows) < len(found):
            row = Adw.ActionRow()
            row.bar = Gtk.LevelBar(min_value=0, max_value=1, width_request=110,
                                   valign=Gtk.Align.CENTER, css_classes=["share"])
            row.add_suffix(row.bar)
            row.share = Gtk.Label(css_classes=["numeric"], width_chars=7, xalign=1)
            row.close = Gtk.Button(
                icon_name="window-close-symbolic", valign=Gtk.Align.CENTER,
                tooltip_text=_("End the program"), css_classes=["flat"])
            row.close.connect("clicked", self._on_end, row)
            row.add_suffix(row.share)
            row.add_suffix(row.close)
            self.process_group.add(row)
            self.process_rows.append(row)
        for index, row in enumerate(self.process_rows):
            row.set_visible(index < len(found))
            if index < len(found):
                row.process = process = found[index]
                row.set_title(GLib.markup_escape_text(process["name"]))
                row.set_subtitle(_("{size} MB, process {pid}").format(
                    size=process["memory"] // 2**20, pid=process["pid"]))
                row.share.set_label(f"{process['percent']:.1f} %")
                row.bar.set_value(min(1, process["percent"] / 100) ** 0.5)
                # Ending the desktop or this window would only cause harm.
                row.close.set_sensitive(process["own"] and not process["vital"])
        return True

    def _on_end(self, _button, row):
        process = row.process  # The row may show another program a moment later.
        dialog = Adw.AlertDialog(
            heading=_("End “{name}”?").format(name=process["name"]),
            body=_("Unsaved work in this program may be lost."))
        dialog.add_response("cancel", _("Cancel"))
        dialog.add_response("end", _("End"))
        dialog.set_response_appearance("end", Adw.ResponseAppearance.DESTRUCTIVE)

        def answered(_dialog, response):
            if response != "end":
                return
            try:
                self.processes.end(process["pid"], process["started"])
            except OSError as error:
                self.client.emit("failed", error.strerror)

        dialog.connect("response", answered)
        dialog.present(self)

    # ---- files ---------------------------------------------------------

    def _build_files(self):
        group = self.group(
            _("Save"), _("Readings since this window was opened."))
        for title, subtitle, name, make in (
            (_("Report"), _("Processor, settings and a summary, as text"),
             "auto-cpufreq-report.txt", self.report),
            (_("All readings"), _("A table for a spreadsheet, CSV"),
             "auto-cpufreq-readings.csv", self.history.to_csv),
        ):
            row = Adw.ActionRow(title=title, subtitle=subtitle)
            button = Gtk.Button(label=_("Save…"), valign=Gtk.Align.CENTER)
            button.connect("clicked", self._on_save, name, make)
            row.add_suffix(button)
            group.add(row)
        self.split(self.process_group, group)

    def _on_save(self, _button, name, make):
        dialog = Gtk.FileDialog(initial_name=name)
        folder = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOCUMENTS)
        if folder:
            dialog.set_initial_folder(Gio.File.new_for_path(folder))

        def chosen(source, result):
            try:
                file = source.save_finish(result)
            except GLib.Error:
                return  # Cancelled.
            try:
                Path(file.get_path()).write_text(make(), encoding="utf-8")
            except (OSError, TypeError) as error:
                self.client.emit("failed", str(error))
                return
            self.client.emit("failed", _("Saved"))

        dialog.save(self.get_root(), None, chosen)

    def report(self):
        facts, snapshot = self.facts, self.snapshot
        lines = [
            f"auto-cpufreq mod {VERSION}", time.strftime("%Y-%m-%d %H:%M:%S"), "",
            f"{_('Processor')}: {facts['model']}",
            f"{_('Cores and threads')}: {facts['cores']} / {facts['threads']}",
            f"{_('Frequency range')}: {labels.ghz(facts['min_khz'])} – "
            f"{labels.ghz(facts['max_khz'])}",
            f"{_('Kernel driver')}: {facts['driver'] or _('None')}",
            f"{_('Critical temperature')}: {labels.degrees(facts['temp_critical'])}", "",
            f"{_('Mode')}: {labels.profile(snapshot['mode'])} "
            f"({labels.reason(snapshot)})",
            f"{_('Governor')}: {snapshot['cpu']['governor'] or labels.NO_DATA}",
            f"{_('Energy preference')}: {snapshot['cpu']['epp'] or labels.NO_DATA}",
            f"{_('Turbo boost')}: {labels.on_off(snapshot['cpu']['turbo'])}",
            f"{_('Current ceiling')}: {labels.ghz(snapshot['cpu']['limit_khz'])}", "",
            _("Lowest, average and highest:"),
        ]
        for title, column, show in (
            (_("Temperature"), "temperature", labels.degrees),
            (_("CPU power"), "power", labels.watts),
            (_("CPU load"), "load", labels.percent),
            (_("Frequency"), "average_khz", labels.ghz),
        ):
            values = self.history.summary(column)
            lines.append(f"{title}: " + (
                " / ".join(show(v) for v in values) if values else labels.NO_DATA))
        if snapshot["problems"]:
            lines += ["", _("Some settings were not accepted by the system"),
                      *snapshot["problems"]]
        return "\n".join(lines) + "\n"
