"""Power, in three parts: the processor, the battery, and the fan with all sensors."""
import time
from gettext import gettext as _

from gi.repository import Adw, GLib, Gtk

from ..core.history import flatten
from . import labels
from .battery import BatterySection
from .chip import ChipScene
from .journal import HistoryPage
from .pages import Page, fact_row
from .scenes import CoolingPicture, FanRow, PowerFlow, SearchPicture, StackBar, Timeline, fan_turns
from .usage import ProgramsPage


class ChipPage(Page):
    """The processor taken apart, and everything that can be known about it."""

    def __init__(self, client):
        super().__init__(client)
        self.facts, self.details = None, {}
        self.energy, self.last = 0.0, None
        self.scene = self.add(ChipScene())
        self.apart = Gtk.ToggleButton(
            label=_("Put together"), active=True, halign=Gtk.Align.CENTER,
            css_classes=["pill"])
        self.apart.connect("toggled", self._on_apart)
        self.add(self.apart)
        self.flow = self.add(PowerFlow())
        self.timeline = self.add(Timeline(("power",), 150))
        self.parts, self.parts_box = self._bar(_("Where the power goes"))
        self.sleep, self.sleep_box = self._bar(_("How deep the cores sleep"))

        self.rows = {}
        now = self._facts(_("Now"), (
            ("volts", _("Core voltage")), ("fastest", _("Fastest core")),
            ("average", _("Average frequency")), ("slowest", _("Slowest core")),
            ("uncore", _("Frequency of the cache")), ("graphics", _("Graphics frequency")),
            ("temperature", _("Temperature")), ("cores", _("Temperature of the cores")),
            ("power", _("CPU power")), ("long_term", _("Lasting power")),
            ("short_term", _("Short-term power")), ("turbo", _("Turbo boost")),
            ("governor", _("Governor")), ("throttled", _("Slowed down by heat"))))
        self.rows["volts"].set_subtitle(_("What the processor asks for"))
        self.rows["throttled"].set_subtitle(_("Since the start of the computer"))
        about = self._facts(_("Description"), (
            ("model", _("Model")), ("meaning", _("Purpose")), ("codename", _("Code name")),
            ("architecture", _("Architecture")), ("process", _("Process")),
            ("year", _("Year")), ("count", _("Cores and threads")), ("range", _("Frequencies")),
            ("caches", _("Cache")), ("made_for", _("Made for")),
            ("features", _("Instructions")), ("graphics_name", _("Built-in graphics")),
            ("critical", _("Critical temperature")), ("version", _("Version")),
            ("holes", _("Known weaknesses")), ("computer", _("Computer")),
            ("bios", _("BIOS"))))
        self.split(now, about)

    def _on_apart(self, button):
        self.scene.open(button.get_active())
        button.set_label(_("Put together") if button.get_active() else _("Take apart"))

    def _bar(self, title):
        whole = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, visible=False)
        whole.append(Gtk.Label(label=title, xalign=0, margin_start=14, css_classes=["heading"]))
        bar = StackBar()
        whole.append(bar)
        return bar, self.add(whole)

    def _facts(self, title, facts):
        group = self.group(title)
        for key, name in facts:
            self.rows[key] = fact_row(name)
            group.add(self.rows[key])
        return group

    def _tell(self, **texts):
        for key, text in texts.items():
            row = self.rows[key]
            row.set_visible(bool(text) and text != labels.NO_DATA)
            if text and row.value.get_label() != text:
                row.value.set_label(text)

    def on_history(self, rows):
        self.timeline.merge(rows)

    def on_capabilities(self, facts):
        self.facts, chip = facts, facts["chip"]
        self.scene.set_facts(facts)
        self.flow.facts = self.timeline.facts = facts
        cache = ", ".join(
            f"{name} " + (f"{count} × {labels.kibibytes(size / count)}" if count > 1
                          else labels.kibibytes(size))
            for name, (count, size) in chip["caches"].items())
        checked, holes = chip["holes_checked"], chip["holes"]
        self._tell(
            model=facts["model"], meaning=labels.purpose(chip["suffix"], facts["vendor"]),
            codename=chip["codename"], architecture=chip["architecture"],
            process=labels.process(chip["process"]), year=str(chip["year"] or ""),
            count=f"{facts['cores']} / {facts['threads']}",
            range=" – ".join(labels.ghz(khz) for khz in dict.fromkeys(
                (facts["min_khz"], facts["base_khz"], facts["max_khz"])) if khz),
            caches=cache, made_for=labels.watts(facts["power_typical"]),
            features=", ".join(chip["features"]), graphics_name=chip["graphics"],
            critical=labels.degrees(facts["temp_critical"]),
            version=", ".join(filter(None, (
                f"{facts['family']}-{chip['model_number']}-{chip['stepping']}",
                chip["microcode"]))),
            holes=checked and (_("all closed") if not holes else
                               _("open: {names}").format(names=", ".join(holes))),
            computer=chip["computer"], bios=chip["bios"])
        self.rows["version"].set_subtitle(_("Family, model, stepping, microcode"))
        self.rows["codename"].set_subtitle("")

    def on_snapshot(self, snapshot):
        sample, now = snapshot["sample"], time.monotonic()
        # Long gaps mean that the window was hidden: do not guess those hours.
        if self.last is not None and sample["power"] is not None and now - self.last < 15:
            self.energy += sample["power"] * (now - self.last) / 3600
        self.last = now
        self.flow.update(snapshot, self.energy)
        self.timeline.add({"time": sample["time"], **flatten(snapshot)})
        if self.facts:
            self.scene.update(snapshot, self.details)
            self._show_now(snapshot)

    def on_details(self, details):
        self.details = details

    def _show_now(self, snapshot):
        sample, more = snapshot["sample"], self.details
        speeds = list(sample["core_khz"].values())
        volts = list((more.get("volts") or {}).values())
        cores = list((more.get("core_temperatures") or {}).values())
        limits = more.get("limits") or {}
        self._tell(
            volts=volts and " – ".join(f"{v:.3f}" for v in sorted(
                {min(volts), max(volts)})) + " " + _("V"),
            fastest=labels.ghz(max(speeds, default=0)),
            average=labels.ghz(sum(speeds) / len(speeds) if speeds else 0),
            slowest=labels.ghz(min(speeds, default=0)),
            uncore=labels.ghz(more.get("uncore_khz")),
            graphics=more.get("graphics_max") and _("{now} of {most} MHz").format(
                now=more.get("graphics_mhz") or 0, most=more["graphics_max"]),
            temperature=labels.degrees(sample["temperature"]),
            cores=", ".join(f"{t:.0f}" for t in cores) + " °C" if cores else "",
            power=labels.watts(sample["power"]),
            long_term=labels.watts(self.facts["power_limit"]),
            short_term=labels.watts(limits.get("short_term")),
            turbo=labels.on_off(snapshot["cpu"]["turbo"]),
            governor=snapshot["cpu"]["governor"],
            throttled=more.get("throttled") is not None and (
                _("never") if not more["throttled"]
                else _("{count} times").format(count=more["throttled"])))
        self._show_parts(sample, more.get("domains") or {})
        idle = more.get("idle") or []
        awake = max(0, 100 - sum(share for _n, share in idle))
        self.sleep_box.set_visible(bool(idle))
        if idle:
            self.sleep.update([(_("at work"), awake, labels.percent(awake))] + [
                (name, share, labels.percent(share)) for name, share in idle if share >= 0.5])

    def _show_parts(self, sample, domains):
        """Package = cores + graphics + the rest; the computer needs still more."""
        power, core = sample["power"], domains.get("core")
        self.parts_box.set_visible(power is not None and core is not None)
        if power is None or core is None:
            return
        graphics = domains.get("uncore", 0)
        parts = [(_("cores"), core), (_("graphics"), graphics),
                 (_("cache and the rest"), max(0, power - core - graphics)),
                 (_("memory"), domains.get("dram", 0))]
        # On battery its own gauge is better than the one of the processor.
        drain = sum(b["watts"] or 0 for b in sample["batteries"]
                    if b["status"] == "Discharging") or domains.get("psys", 0)
        others = drain - sum(watts for _n, watts in parts)
        if others > 0.2:
            parts.append((_("screen, disk and others"), others))
        self.parts.update([(n, w, labels.watts(w)) for n, w in parts if w >= 0.05])


class BatteryPage(Page):
    def __init__(self, client, prefs):
        super().__init__(client)
        self.charge, self.limit, self.settings = "", 0, None
        # No laptop has more than two or three batteries.
        self.batteries = [self.add(BatterySection(self, prefs)) for _slot in range(3)]
        self._build_care()

    def _build_care(self):
        """Charging that stops early. Visible only on computers with a battery."""
        self.care = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, visible=False)
        self.add(self.care)
        words = self.heading(_("Battery care"), _(
            "A battery that is always full wears out sooner. If the laptop is mostly "
            "plugged in, let charging stop at 80 %."))
        self.content.remove(words)
        group = self.group()
        self.stop_early = Adw.SwitchRow(title=_("Stop charging early"))
        self.stop_early.connect("notify::active", lambda row, _p: self._save_limit())
        self.level = Adw.ActionRow(title=_("Stop at"), subtitle=_(
            "80 % for every day, 60 % if it is always plugged in"))
        self.scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 50, 95, 5)
        self.scale.set_size_request(240, -1)
        self.scale.set_valign(Gtk.Align.CENTER)
        self.scale.set_draw_value(True)
        self.scale.set_value_pos(Gtk.PositionType.RIGHT)
        self.scale.set_format_value_func(lambda _s, value: labels.percent(value))
        for mark in (60, 80):
            self.scale.add_mark(mark, Gtk.PositionType.BOTTOM, None)
        self.scale.set_value(80)
        self.scale.connect("value-changed", self._on_level)
        self.level.add_suffix(self.scale)
        self.once = Adw.ActionRow(title=_("Before a journey"), subtitle=_(
            "Charges to 100 % one time, then the limit is back"))
        self.full = Gtk.Button(label=_("Charge fully once"), valign=Gtk.Align.CENTER)
        self.full.connect("clicked", lambda _b: self.save(
            charge_once=not self.filling))
        self.filling = False
        self.once.add_suffix(self.full)
        for row in (self.stop_early, self.level, self.once):
            group.add(row)
        for child in (words, group):
            self.care.append(child)

    def _save_limit(self):
        self.save(charge_limit=int(self.scale.get_value())
                  if self.stop_early.get_active() else 0)

    def _on_level(self, _scale):
        # Steps of five also while dragging.
        value = 5 * round(self.scale.get_value() / 5)
        if value != self.scale.get_value():
            self.scale.set_value(value)
        elif self.stop_early.get_active():
            self.save_later("charge_limit", lambda: int(self.scale.get_value())
                            if self.stop_early.get_active() else 0)

    def on_settings(self, settings):
        self.limit, self.filling = settings["charge_limit"], settings["charge_once"]
        self.stop_early.set_active(self.limit > 0)
        if self.limit:
            self.scale.set_value(self.limit)
        self.level.set_sensitive(self.limit > 0)
        self.once.set_sensitive(self.limit > 0)
        self.full.set_label(_("Stop at the limit") if self.filling
                            else _("Charge fully once"))

    def on_capabilities(self, facts):
        self.charge = facts["charge"]
        self.stop_early.set_sensitive(bool(self.charge))
        self.stop_early.set_subtitle({
            "percent": _("Kept also when the program is closed or the computer is off"),
            "fixed": _("The maker of this laptop has set the limit, often 60 or 80 %"),
        }.get(self.charge, _("Linux cannot set this on this laptop. Look in the BIOS.")))
        self.level.set_visible(self.charge == "percent")
        self.once.set_visible(bool(self.charge))

    def on_snapshot(self, snapshot):
        sample = snapshot["sample"]
        self.care.set_visible(bool(sample["batteries"]))
        found = sample["batteries"][:len(self.batteries)]
        for section, battery in zip(self.batteries, found):
            section.update(battery, sample["on_ac"], len(found) > 1)
        for section in self.batteries[len(found):]:
            section.set_visible(False)


class FanPage(Page):
    """The fan, the modes of the maker, and every sensor of the computer."""

    def __init__(self, client):
        super().__init__(client)
        self.settings, self.shown, self.on_ac = None, None, True
        self._build_cooling()
        self.sensors = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14,
                               visible=False)
        words = self.heading(_("All sensors"), _(
            "Everything that the drivers of Linux measure in this computer."))
        self.content.remove(words)
        self.sensors.append(words)
        self.sensor_columns = Gtk.Box(spacing=26, homogeneous=True)
        self.sides = [Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18,
                              valign=Gtk.Align.START) for _side in range(2)]
        for side in self.sides:
            self.sensor_columns.append(side)
        self.columns.append(self.sensor_columns)
        self.sensors.append(self.sensor_columns)
        self.add(self.sensors)
        self.values = []

    def _build_cooling(self):
        """The maker's own mode and the fan, or what is known without them."""
        self.cooling = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, visible=False)
        self.add(self.cooling)
        words = self.heading(_("Cooling and noise"), " ")
        self.cooling_note = words.get_last_child()
        self.content.remove(words)
        self.fan = CoolingPicture()
        self.maker_group, self.maker = self.group(), None
        self.fans = FanRow()
        self.fans.set_visible(False)
        self.look = self._row(_("Find"), self._ask_search)
        self.look.set_title(_("Find all sensors"))
        self.board = self._row(_("Undo"), lambda: self.client.update(board_drivers=[]))
        self.board.set_title(_("Added sensors"))
        self.left_out = self._row(
            _("Allow again"), lambda: self.client.update(blocked_drivers=[]))
        self.picture = SearchPicture()
        self.board_group = self.group()
        for row in (self.look, self.board, self.left_out):
            self.board_group.add(row)
        self.searching, self.searched = 0, False  # While this window is open
        self.full = Adw.SwitchRow(title=_("Fan at full speed"), subtitle=_(
            "Cooler, but loud. Switched off, the computer controls its fan itself again."))
        self.full.connect("notify::active", lambda *_a: self.save(
            fan_full=self.full.get_active()))
        self.full_group = self.group()
        self.full_group.add(self.full)
        for child in (words, self.fan, self.fans, self.full_group, self.maker_group,
                      self.board_group, self.picture):
            self.cooling.append(child)

    @staticmethod
    def _row(label, run):
        row = Adw.ActionRow()
        row.button = Gtk.Button(label=label, valign=Gtk.Align.CENTER)
        row.button.connect("clicked", lambda _button: run())
        row.add_suffix(row.button)
        return row

    def _ask_search(self):
        dialog = Adw.AlertDialog(heading=_("Look for sensors?"), body=_(
            "Save your open files first. The drivers come from Linux and only look for "
            "their own chip, but on a few computers this makes the system freeze.") + "\n\n" + _(
            "If that happens, restart the computer. The program leaves out the driver that "
            "it was trying, and everything works as before."))
        dialog.add_response("cancel", _("Cancel"))
        dialog.add_response("find", _("Find"))
        dialog.set_response_appearance("find", Adw.ResponseAppearance.SUGGESTED)
        dialog.connect("response", lambda _d, answer: answer == "find" and self._search())
        dialog.present(self.get_root())
        self.question = dialog

    def _search(self):
        def done(_found):
            GLib.source_remove(self.searching)
            self.searching = 0
            self.look.button.set_sensitive(True)
            self.client.load_capabilities()
            self.client.refresh()

        self.searched = True
        self.look.button.set_sensitive(False)
        # More often than usual, to show each step.
        self.searching = GLib.timeout_add(200, lambda: self.client.refresh() or True)
        self.client.find_board_sensors(done)

    def _show_search(self, search):
        search = search if self.searched else None
        self.picture.set_visible(bool(search))
        if not search:
            self.look.set_subtitle(
                _("Tries the drivers of Linux that Ubuntu does not load by itself: for "
                  "fans, voltages and disks."))
            return
        self.picture.update(search)
        total = len(search["drivers"])
        if search["running"]:
            step = min(search["step"], total - 1)
            words = _("{step} of {total}: {name}").format(
                step=step + 1, total=total, name=search["drivers"][step])
        elif search["found"]:
            words = _("Found: {names}").format(names=", ".join(search["found"]))
        else:
            words = _("Nothing found. Linux has no driver for this computer, or its "
                      "firmware does not let go of the sensors.")
        self.look.set_subtitle(words)

    def _show_board(self):
        """The search, what it has found, and what had to be left out."""
        settings, facts = self.settings or {}, self.fan.facts or {}
        found = settings.get("board_drivers", [])
        bad = settings.get("blocked_drivers", [])
        self.look.set_visible(bool(facts.get("board_search")) or bool(self.searching))
        self.board.set_visible(bool(found))
        self.board.set_subtitle(_("Loaded at each start: {names}").format(
            names=", ".join(found)))
        self.left_out.set_visible(bool(bad))
        self.left_out.set_title(_("Left out: {names}").format(names=", ".join(bad)))
        self.left_out.set_subtitle(
            _("The computer stopped or reported an error while this driver was starting. "
              "It is not loaded any more."))
        self.board_group.set_visible(any(
            row.get_visible() for row in (self.look, self.board, self.left_out)))

    def _show_cooling(self, facts):
        self.fan.facts = facts
        self.fans.laptop = bool(facts.get("laptop"))
        self.fan.queue_resize()
        self.cooling.set_visible(bool(
            facts["platform"] or facts["has_fan"] or facts["temp_source"]))
        self._show_note()
        self.full_group.set_visible(bool(facts.get("fan_full")))
        self.maker_group.set_visible(bool(facts["platform"]))
        if self.maker:
            self.maker_group.remove(self.maker)
            self.maker = None
        if facts["platform"]:
            self.maker = self.choice_row(_("Mode of the maker"), "platform", (
                ("auto", _("Follows the mode")), ("keep", _("Leave it alone")),
                *((name, _("Always: {name}").format(name=labels.platform(name)))
                  for name in facts["platform"])))
            self.maker_group.add(self.maker)

    def _show_note(self):
        facts = self.fan.facts
        self.cooling_note.set_label(
            _("Many computers have modes of their maker for the fan and the power. The "
              "program switches them together with yours.") if facts["platform"]
            else _("The fan runs at full speed. The scale shows how much room is left before "
                   "overheating.") if self.settings and self.settings["fan_full"]
            else _("The computer controls its fan itself. The scale shows how much room is "
                   "left before overheating.") if facts["has_fan"]
            else _("Linux gets no data about a fan here, so its speed is unknown. The "
                   "computer controls it itself. The scale shows how much room is left "
                   "before overheating.") + (" " + _(
                       "On some laptops it appears once the fan has turned. “Report a "
                       "problem” in the menu tells what is needed to add this one.")
                       if facts.get("laptop") else ""))

    def on_settings(self, settings):
        if self.settings and self.settings["board_drivers"] != settings["board_drivers"]:
            self.client.load_capabilities()  # There are other sensors now.
        self.settings = settings
        self._show_board()
        self.full.set_active(settings["fan_full"])
        if self.fan.facts:
            self._show_note()
        if self.maker:
            values = ("auto", "keep", *self.fan.facts["platform"])
            self.maker.show_value(settings["platform"] if settings["platform"] in values
                                  else "auto")

    def on_capabilities(self, facts):
        self._show_cooling(facts)
        self._show_board()
        if self.settings:
            self.show_settings(self.settings)

    def on_snapshot(self, snapshot):
        self.on_ac = snapshot["sample"]["on_ac"]
        self._show_search(snapshot["search"])
        # On some laptops the fan is known only once it has turned.
        if self.fan.facts and not self.fan.facts["has_fan"] and (
                fan_turns(snapshot["sample"]) is not None):
            self.client.load_capabilities()
        self.fan.update(snapshot)
        if self.maker:
            self.maker.set_subtitle(
                _("Changed with a key or another program. It stays so until your mode "
                  "changes.") if snapshot["platform"]["by_hand"]
                else _("Now: {reasons}").format(
                    reasons=labels.platform(snapshot["platform"]["now"])))

    @staticmethod
    def _fan_name(sensor, number):
        known = labels.sensor_meaning(sensor["meaning"])
        name = known[0] if known else labels.sensor_label(sensor["label"])[0]
        return name or _("Fan {number}").format(number=number)

    def on_details(self, details):
        """One group for each chip; built again only when a sensor comes or goes."""
        fans = [(s, self._fan_name(s, number)) for number, s in enumerate(
            (s for s in details.get("sensors") or [] if s["kind"].startswith("fan")), 1)]
        turning = [(s, name) for s, name in fans if s["value"] > 0]
        # One is drawn large: that of the processor, or else the fastest.
        main = next((s for s, _n in fans if s["main"]), None) or max(
            (s for s, _n in turning), key=lambda s: s["value"], default=None)
        self.fan.name = next((n for s, n in fans if s is main), "") if len(fans) > 1 else ""
        others = [(name, fan_turns({"fan": round(s["value"]), "fan_percent": s["value"]
                                    if s["kind"] == "fan_percent" else None}),
                   labels.reading(s["kind"], s["value"]))
                  for s, name in turning if s is not main]
        self.fans.set_visible(bool(others))
        if others:
            self.fans.update(others, self.on_ac)
        found = {}
        for sensor in details.get("sensors") or []:
            found.setdefault(sensor["chip"], []).append(sensor)
        shape = [(chip, [(s["label"], s["kind"], s["meaning"]) for s in rows])
                 for chip, rows in found.items()]
        if shape != self.shown:
            self.shown = shape
            self._build_sensors(found)
        for value, sensor in zip(self.values, (s for rows in found.values() for s in rows)):
            text = labels.reading(sensor["kind"], sensor["value"])
            if value.get_label() != text:
                value.set_label(text)
        self.sensors.set_visible(bool(found))

    def _build_sensors(self, found):
        heights = [0, 0]
        for side in self.sides:
            while side.get_first_child():
                side.remove(side.get_first_child())
        self.values = []
        for chip, rows in found.items():
            group = self.group(labels.sensor_chip(chip), chip)
            nameless = [s for s in rows if s["kind"] == "in" and not (
                s["label"] or s["meaning"])]
            hidden = None
            if nameless:  # Numbers that nobody can explain stay folded away.
                hidden = Adw.ExpanderRow(
                    title=_("Voltages without a name"),
                    subtitle=_("The maker of the board does not tell what they are, and "
                               "their numbers can be far from the real voltage.")
                    if any(s["meaning"] for s in rows) else
                    _("This board is not in the list yet. Send a problem report from the "
                      "menu, and the names can be added."))
            kinds = [s["kind"] for s in rows if not (s["label"] or s["meaning"])]
            count = {}
            for sensor in rows:
                kind, name, words = sensor["kind"], "", ""
                known = labels.sensor_meaning(sensor["meaning"])
                if known or sensor["label"]:
                    name, words = known or labels.sensor_label(sensor["label"])
                else:
                    count[kind] = count.get(kind, 0) + 1
                    name = labels.sensor_kind(kind) + (
                        f" {count[kind]}" if kinds.count(kind) > 1 else "")
                row = fact_row(GLib.markup_escape_text(name))
                if sensor["critical"]:
                    words = _("critical {value}").format(
                        value=labels.degrees(sensor["critical"]))
                row.set_subtitle(words)
                if sensor in nameless:
                    hidden.add_row(row)
                else:
                    group.add(row)
                self.values.append(row.value)
            if hidden:
                group.add(hidden)
            side = heights.index(min(heights))
            heights[side] += len(rows) - len(nameless) + bool(nameless) + 1.5
            self.sides[side].append(group)


class PowerPage(Gtk.Box):
    """The parts, with a rail beside them that shows the main numbers."""

    __gtype_name__ = "AcfmPowerPage"

    def __init__(self, client, prefs):
        super().__init__()
        self.client = client
        self.chip, self.battery, self.fan = (
            ChipPage(client), BatteryPage(client, prefs), FanPage(client))
        self.programs, self.past = ProgramsPage(client), HistoryPage(client)
        self.pages = {"chip": self.chip, "programs": self.programs, "battery": self.battery,
                      "fan": self.fan, "past": self.past}
        self.stack = Gtk.Stack(
            hexpand=True, vexpand=True,
            transition_type=Gtk.StackTransitionType.SLIDE_UP_DOWN, transition_duration=260)
        self.rail = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_top=14,
                            margin_bottom=10, margin_start=12, margin_end=4)
        self.append(self.rail)
        self.append(self.stack)
        self.buttons, first = {}, None
        for name, title, icon in (
                ("chip", _("Processor"), "acfm-processor-symbolic"),
                ("programs", _("Programs"), "view-app-grid-symbolic"),
                ("battery", _("Battery"), "battery-good-symbolic"),
                ("fan", _("Fan"), "acfm-fan-symbolic"),
                ("past", _("History"), "document-open-recent-symbolic")):
            self.stack.add_named(self.pages[name], name)
            button = Gtk.ToggleButton(css_classes=["flat", "acfm-rail"], group=first)
            first = first or button
            line = Gtk.Box(spacing=12)
            button.icon = Gtk.Image(icon_name=icon, pixel_size=22)
            line.append(button.icon)
            words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
            words.append(Gtk.Label(label=title, xalign=0, css_classes=["heading"]))
            button.note = Gtk.Label(xalign=0, css_classes=["caption", "dim-label", "numeric"])
            words.append(button.note)
            line.append(words)
            button.words = words
            button.set_child(line)
            button.connect("toggled", self._on_choice, name)
            self.rail.append(button)
            self.buttons[name] = button
        self.buttons["chip"].set_active(True)
        self.columns = [row for page in self.pages.values() for row in page.columns]

        self.connect("notify::orientation", self._on_turned)

    def _on_choice(self, button, name):
        if button.get_active():
            self.stack.set_visible_child_name(name)
            self._ask()
        self._show_words()

    def _show_words(self):
        """On top there is only room for the name of the open part."""
        flat = self.get_orientation() == Gtk.Orientation.VERTICAL
        for button in self.buttons.values():
            button.words.set_visible(not flat or button.get_active())
            button.note.set_visible(not flat)
            (button.add_css_class if flat else button.remove_css_class)("acfm-flat")
        self.rail.set_spacing(0 if flat else 6)
        self.programs.set_narrow(flat)

    def choose(self, name):
        self.buttons[name].set_active(True)

    def _on_turned(self, *_args):
        """In a narrow window the rail lies on top."""
        flat = self.get_orientation() == Gtk.Orientation.VERTICAL
        self.rail.set_orientation(Gtk.Orientation.HORIZONTAL if flat
                                  else Gtk.Orientation.VERTICAL)
        self.rail.set_halign(Gtk.Align.CENTER if flat else Gtk.Align.FILL)
        self._show_words()

    def _ask(self):
        """All sensors, but only for a page that shows them."""
        if self.get_mapped() and self.stack.get_visible_child_name() in (
                "chip", "fan"):
            self.client.load_details(self._got)

    def _got(self, details):
        self.chip.on_details(details)
        self.fan.on_details(details)

    def on_snapshot(self, snapshot):
        sample = snapshot["sample"]
        self._ask()
        for page in self.pages.values():
            page.on_snapshot(snapshot)
        batteries = sample["batteries"]
        self.buttons["battery"].set_visible(bool(batteries))
        if not batteries and self.buttons["battery"].get_active():
            self.choose("chip")
        self.buttons["chip"].note.set_label(", ".join(
            t for t in (labels.watts(sample["power"]), labels.degrees(sample["temperature"]))
            if t != labels.NO_DATA) or labels.percent(sample["load"]))
        if batteries:
            self.buttons["battery"].note.set_label(
                f"{labels.percent(batteries[0]['percent'])}, "
                f"{labels.battery_status(batteries[0]['status']).lower()}")
        self.buttons["fan"].note.set_label(
            _("all sensors") if sample["fan"] is None and sample.get("fan_percent") is None
            else labels.fan(sample))
        self.buttons["programs"].note.set_label(_("who uses the power"))
        self.buttons["past"].note.set_label(_("day, week, month"))

    def on_capabilities(self, facts):
        self.buttons["fan"].icon.set_from_icon_name(
            "acfm-blower-symbolic" if facts.get("laptop") else "acfm-fan-symbolic")
        for page in self.pages.values():
            page.on_capabilities(facts)

    def on_history(self, rows):
        self.chip.on_history(rows)

    def show_settings(self, settings):
        for page in self.pages.values():
            page.show_settings(settings)
