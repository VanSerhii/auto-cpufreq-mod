"""For professionals: fixed frequencies, overclocking and a lower voltage."""
import os
import subprocess
import time
from gettext import gettext as _

from gi.repository import Adw, GLib, Gtk

from .. import burn
from ..core.tuner import CoolTuner, Measured, Tuner
from . import labels
from .pages import Page, fact_row
from .scenes import FrequencyPicker, TuneChart

STEP_SECONDS = 25    # Load for each step of the search ...
WARM_SECONDS = 9     # ... of which the first ones do not count.
FINAL_SECONDS = 60
SPARE_SECONDS = 20   # The service undoes a trial this long after its load.
KEEP_SECONDS = 30
STALE_SECONDS = 6


class LoadTest:
    """Full load for some seconds with settings that end by themselves."""

    def __init__(self, page, values, seconds, done, stopped):
        self.page, self.seconds = page, seconds
        self.done, self.stopped = done, stopped
        self.workers, self.timer, self.samples = [], None, []
        self.closed, self.held = False, []
        page.client.try_overclock(
            values, seconds + SPARE_SECONDS, self._begin, lambda: self._end(stopped, ""))

    def _begin(self):
        if self.closed:
            return
        self.started = self.fresh = time.monotonic()
        command = ["/usr/bin/python3", "-I", burn.__file__, str(self.seconds + 5),
                   str(os.getpid()), "check"]
        self.workers = [subprocess.Popen(command, stdin=subprocess.DEVNULL)
                        for _index in range(self.page.facts["threads"])]
        self.timer = GLib.timeout_add_seconds(1, self._watch)

    @property
    def part(self):
        if not self.workers:
            return 0.0
        return min(1.0, (time.monotonic() - self.started) / self.seconds)

    def _watch(self):
        now = time.monotonic()
        if any(w.poll() == 3 for w in self.workers):
            self._end(self.done, self._measured(failed=True))
        elif now - self.fresh > STALE_SECONDS:
            self._end(self.stopped, _("Stopped, because the readings stopped coming"))
        elif now - self.started >= self.seconds:
            self._end(self.done, self._measured())
        else:
            self.page.client.refresh()
            self.page.show_progress()
        return self.timer is not None

    def add(self, snapshot):
        if not self.workers:
            return
        self.fresh = time.monotonic()
        sample, limit = snapshot["sample"], snapshot["guard"]["limit"]
        if sample["temperature"] is None:
            self._end(self.stopped, _("No temperature sensor"))
            return
        self.held.append(sample["held"])
        speeds = list(sample["core_khz"].values())
        self.samples.append((
            self.fresh - self.started, sum(speeds) / max(1, len(speeds)),
            sample["temperature"], sample["power"]))
        if sample["temperature"] >= limit:
            self._end(self.done, self._measured())  # Too hot counts as a result.

    def _measured(self, failed=False):
        rows = [r for r in self.samples if r[0] >= WARM_SECONDS] or self.samples
        if not rows:
            return Measured(0, 0, None, True)
        power = [r[3] for r in rows if r[3] is not None]
        return Measured(sum(r[1] for r in rows) / len(rows), max(r[2] for r in rows),
                        sum(power) / len(power) if power else None, failed)

    def stop(self):
        self._end(None, None)

    def _end(self, report, value):
        if self.closed:
            return
        self.closed = True
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = None
        for worker in self.workers:
            worker.kill()
        for worker in self.workers:
            worker.wait()
        if report:
            report(value)


class ExpertPage(Page):
    def __init__(self, client):
        super().__init__(client)
        self.facts, self.offer = {}, {}
        self.snapshot, self.settings = None, None
        self.test = self.tuner = None
        self.steps, self.pickers, self.question = [], {}, None
        self.base, self.held = {}, ""
        self._build_gate()
        self.body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=26)
        self.content.append(self.body)
        self.body.set_visible(False)
        outer, self.content = self.content, self.body
        self._build_fixed()
        self._build_overclock()
        self._build_exit()
        self.content = outer

    # ---- accepting the risk --------------------------------------------

    def _build_gate(self):
        self.gate = Adw.StatusPage(
            icon_name="acfm-expert-symbolic", title=_("For professionals"),
            description=_("Fix the frequency of the processor, or overclock it by hand "
                          "or automatically. Wrong settings can freeze the computer "
                          "and cost unsaved work.") + "\n\n" + self._bios_first())
        button = Gtk.Button(label=_("Read the risks and open"), halign=Gtk.Align.CENTER,
                            css_classes=["pill", "suggested-action"])
        button.connect("clicked", self._ask_consent)
        self.gate.set_child(button)
        self.add(self.gate)

    @staticmethod
    def _bios_first():
        return _("The BIOS is the better place for overclocking and a lower voltage. "
                 "Use this section only when the BIOS has no such settings, as in many "
                 "laptops.")

    def _ask_consent(self, _button):
        dialog = Adw.AlertDialog(
            heading=_("You act at your own risk"),
            body="\n\n".join((
                self._bios_first(),
                _("Overclocking makes the processor hotter and uses more power than its "
                  "maker intended. The computer can freeze, restart or lose unsaved "
                  "data. Parts can wear out sooner or fail, and the warranty can end."),
                _("The program lowers the risk: it never raises voltages, tries "
                  "changes for a short time first, and goes back when it gets too hot "
                  "or after a crash. It cannot remove the risk."),
                _("The authors are not liable for any damage."))))
        self.agree = Gtk.CheckButton(
            label=_("I understand this, accept the risks and take full responsibility"))
        self.agree.get_last_child().set_wrap(True)
        dialog.set_extra_child(self.agree)
        dialog.add_response("cancel", _("Cancel"))
        dialog.add_response("accept", _("Accept and open"))
        dialog.set_response_appearance("accept", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.set_response_enabled("accept", False)
        dialog.set_default_response("cancel")
        self.agree.connect("toggled", lambda check: dialog.set_response_enabled(
            "accept", check.get_active()))
        dialog.connect("response", lambda _d, answer: answer == "accept"
                       and self.save(expert=True))
        dialog.present(self)

    def _build_exit(self):
        button = Gtk.Button(label=_("Reset everything and close this section"),
                            halign=Gtk.Align.CENTER, css_classes=["pill"])
        button.connect("clicked", lambda _b: (self.stop(), self.save(expert=False)))
        self.add(button)

    # ---- a fixed frequency ---------------------------------------------

    def _build_fixed(self):
        self.heading(_("Fixed frequency"), _(
            "The processor keeps one speed instead of changing it all the time. "
            "Frequencies too slow for a usable system are left out."))
        self.fixed_box = self.add(
            Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18))
        group = self.group()
        self.keep = Adw.SwitchRow(title=_("Keep this frequency"), subtitle=_(
            "The thermal guard can still lower it. With many busy cores the processor "
            "itself may run a little slower."))
        self.keep.connect("notify::active", lambda *_a: self._save_fixed())
        group.add(self.keep)
        self.add(group)

    def _make_pickers(self, choices):
        while child := self.fixed_box.get_first_child():
            self.fixed_box.remove(child)
        self.pickers = {}
        for kind, values in choices.items():
            picker = FrequencyPicker(lambda _khz: self._save_fixed(later=True))
            picker.choices, picker.enabled = values, True
            picker.base = self.facts["base_khz"] if kind in ("", "performance") else 0
            picker.set_chosen(min(values, key=lambda khz: abs(
                khz - (picker.base or values[-1]))))
            line = Gtk.Box(spacing=6, margin_start=14, margin_end=14)
            line.append(Gtk.Label(
                label=labels.core_kind(kind) if kind else _("All cores"), xalign=0,
                hexpand=True, css_classes=["heading"]))
            for icon, step, text in (("list-remove-symbolic", -1, _("Slower")),
                                     ("list-add-symbolic", 1, _("Faster"))):
                button = Gtk.Button(icon_name=icon, tooltip_text=text,
                                    css_classes=["circular"])
                button.connect("clicked", lambda _b, p=picker, s=step: p.move(s))
                line.append(button)
            self.fixed_box.append(line)
            self.fixed_box.append(picker)
            self.pickers[kind] = picker

    def _save_fixed(self, later=False):
        if self.loading:
            return
        value = lambda: {k: p.chosen for k, p in self.pickers.items()} if (
            self.keep.get_active()) else {}
        if later:
            if self.keep.get_active():
                self.save_later("fixed", value)
        else:
            self.save(fixed=value())

    # ---- overclocking --------------------------------------------------

    def _build_overclock(self):
        self.heading(_("Overclocking and voltage"), _(
            "Every change is tried under full load first. Keep it only when it works; "
            "without your answer the settings from before come back.")
            + "\n\n" + self._bios_first())
        allowed = self.group(_("What this processor allows"))
        self.can_ratio = fact_row(_("Turbo multiplier"))
        self.can_power = fact_row(_("Power limits"))
        self.can_volts = fact_row(_("Voltage"))
        self.in_force = fact_row(_("In force now"))
        self.at_start = fact_row(_("After a restart"))
        self.at_start.value.set_label(_("Applied by itself, without this window"))
        for row in (self.can_ratio, self.can_power, self.can_volts, self.in_force,
                    self.at_start):
            allowed.add(row)
        self.add(allowed)

        self.auto = self.group(_("Automatic"), _(
            "Raises the limits step by step, measures speed and heat, and stops where "
            "it brings nothing more. It takes a few minutes. Save your work first."))
        self.auto_button = Gtk.Button(halign=Gtk.Align.CENTER, margin_top=6)
        self.auto_button.connect("clicked", self._on_auto)
        self.chart = TuneChart()
        self.chart.set_visible(False)
        self.verdict = Gtk.Label(wrap=True, justify=Gtk.Justification.CENTER,
                                 margin_top=12, visible=False)
        self.cool_button = Gtk.Button(halign=Gtk.Align.CENTER, margin_top=12)
        self.cool_button.connect("clicked", self._on_cool)
        self.cool_note = Gtk.Label(
            label=_("Lowers the voltage in small steps: less heat at the same speed. "
                    "The computer can freeze during the search; after a restart the "
                    "stock voltage is back."),
            wrap=True, justify=Gtk.Justification.CENTER, margin_top=8,
            css_classes=["dim-label", "caption"])
        for child in (self.chart, self.verdict, self.auto_button, self.cool_button,
                      self.cool_note):
            self.auto.add(child)

        self.manual = self.group(_("Manual"))
        self.sliders = {}
        for key, title, subtitle in (
            ("pl1", _("Lasting power, W"), _("How much it may use all the time")),
            ("pl2", _("Short-term power, W"), _("How much it may use for some seconds")),
            ("steps", _("Extra turbo speed, MHz"), _("Added to the stock turbo")),
            ("uv", _("Lower voltage, mV"), _("Taken off the stock voltage; it can "
                                             "only go down")),
        ):
            row = Adw.ActionRow(title=title, subtitle=subtitle)
            scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 1, 1)
            scale.set_size_request(200, -1)
            scale.set_valign(Gtk.Align.CENTER)
            scale.update_property([Gtk.AccessibleProperty.LABEL], [title])
            row.scale = scale
            row.value = Gtk.Label(width_chars=6, xalign=1, css_classes=["numeric"])
            scale.connect("value-changed", self._on_slider, key)
            row.add_suffix(scale)
            row.add_suffix(row.value)
            self.manual.add(row)
            self.sliders[key] = row
        buttons = Gtk.Box(halign=Gtk.Align.CENTER, spacing=12, margin_top=18)
        self.try_button = Gtk.Button(css_classes=["pill", "suggested-action"])
        self.try_button.connect("clicked", self._on_try)
        self.stock_button = Gtk.Button(label=_("Back to stock"), css_classes=["pill"])
        self.stock_button.connect("clicked", self._on_stock)
        buttons.append(self.try_button)
        buttons.append(self.stock_button)
        self.manual.add(buttons)
        self.split(self.auto, self.manual)
        self._show_buttons()

    def _on_slider(self, scale, key):
        value = int(scale.get_value())
        self.sliders[key].value.set_label(
            f"+{value * 100}" if key == "steps" else f"−{value}" if key == "uv" and value
            else str(value))
        # The short limit can never be the lower one.
        if key == "pl1" and "pl2" in self.offer["power"]:
            other = self.sliders["pl2"].scale
            if other.get_value() < value:
                other.set_value(value)
        elif key == "pl2" and self.sliders["pl1"].scale.get_value() > value:
            self.sliders["pl1"].scale.set_value(value)

    def _chosen(self):
        values = {k: int(self.sliders[k].scale.get_value()) for k in self.offer["power"]}
        if self.offer["steps"]:
            values["steps"] = int(self.sliders["steps"].scale.get_value())
        if self.offer["volts"]:
            values["uv"] = int(self.sliders["uv"].scale.get_value())
        return values

    def _words(self, values):
        parts = []
        if values.get("pl1"):
            parts.append(" / ".join(f"{values[k]}" for k in ("pl1", "pl2") if k in values)
                         + " " + _("W"))
        if values.get("steps"):
            parts.append(f"+{values['steps'] * 100} " + _("MHz"))
        if values.get("uv"):
            parts.append(f"−{values['uv']} " + _("mV"))
        return ", ".join(parts) or _("Stock")

    def _show_buttons(self):
        busy, searching = self.test is not None, self.tuner is not None
        cooling = isinstance(self.tuner, CoolTuner)
        for button, own, text in (
            (self.auto_button, searching and not cooling, _("Find the best settings")),
            (self.cool_button, cooling, _("Find a cooler voltage")),
        ):
            button.set_label(_("Stop") if own else text)
            button.set_css_classes(
                ["pill", "destructive-action" if own else "suggested-action"])
            button.set_sensitive(own or not busy)
        self.try_button.set_label(_("Stop") if busy and not searching
                                  else _("Test for one minute"))
        self.try_button.set_sensitive(not searching)
        self.stock_button.set_sensitive(not busy)
        for row in self.sliders.values():
            row.set_sensitive(not busy)

    def _say(self, text):
        self.verdict.set_label(text)
        self.verdict.set_visible(bool(text))

    def _run(self, values, seconds, done):
        def finished(result):
            self.held = labels.held_back(self.test.held)
            self.test = None
            self.steps[-1][1] = result
            self.show_progress()
            done(result)

        self.steps.append([self._words(values), None])
        self.chart.set_visible(True)
        self.test = LoadTest(self, values, seconds, finished, self._cancelled)
        self.show_progress()

    def show_progress(self):
        part = self.test.part if self.test else 1.0
        limit = self.snapshot["guard"]["limit"] if self.snapshot else 100
        self.chart.update([(name, done, part) for name, done in self.steps], limit)
        self._show_buttons()

    def _cancelled(self, reason):
        """Not finished: nothing of it stays."""
        self.test = self.tuner = None
        self.steps = [s for s in self.steps if s[1]]
        self._say(reason)
        self.show_progress()
        if self.snapshot and self.snapshot["expert"]["trial_left"]:
            self.client.update(overclock=self.settings["overclock"])

    def stop(self):
        if self.test:
            self.test.stop()
            self._cancelled(_("Stopped by you"))

    # by hand

    def _on_try(self, _button):
        if self.test:
            self.stop()
            return
        values, self.steps = self._chosen(), []
        self._say("")

        def done(result):
            limit = self.snapshot["guard"]["limit"]
            if result.failed:
                self._reject(_("The processor miscalculated. These settings are not safe."))
            elif result.temperature >= limit:
                self._reject(_("It got too hot. These settings are not safe."))
            else:
                self._ask_keep(values, _("{speed} at {heat} under full load").format(
                    speed=labels.ghz(result.khz), heat=labels.degrees(result.temperature)))

        self._run(values, FINAL_SECONDS, done)

    def _on_stock(self, _button):
        self.steps = []
        self.chart.set_visible(False)
        self._say("")
        self.save(overclock={})

    def _reject(self, text):
        self._say(text)
        self.client.update(overclock=self.settings["overclock"])

    # automatic

    def _on_auto(self, _button):
        if self.tuner:
            self.stop()
            return
        # A lower voltage that is in use stays, so that it is tested as well.
        self._search(Tuner(self.offer, self.snapshot["guard"]["limit"]),
                     {k: v for k, v in self.settings["overclock"].items() if k == "uv"})

    def _on_cool(self, _button):
        if self.tuner:
            self.stop()
            return
        self._search(CoolTuner(self.offer["volts"]),
                     {k: v for k, v in self.settings["overclock"].items() if k != "uv"})

    def _search(self, tuner, base):
        self.tuner, self.base, self.steps = tuner, base, []
        self._say("")
        self._next_step()

    def _next_step(self):
        tuner = self.tuner
        seconds = FINAL_SECONDS if tuner.phase == "final" else STEP_SECONDS

        def done(result):
            tuner.feed(result)
            if tuner.values is not None:
                self._next_step()
                return
            self.tuner = None
            self._show_buttons()
            if isinstance(tuner, CoolTuner):
                self._cool_result(tuner)
                return
            why = {
                "hot": _("More would be too hot."),
                "unstable": _("More would be unstable."),
                "no-gain": _("More power or speed steps bring nothing here."),
            }.get(tuner.ending, "")
            if tuner.best:
                text = _("{percent} faster under full load.").format(
                    percent=f"{tuner.gain:.1f} %")
                self._ask_keep({**self.base, **tuner.best}, f"{text} {why}")
            else:
                self._reject(_("The stock settings are already the best for this "
                               "processor.") + " " + why + (
                    "\n" + _("Held back by: {reasons}").format(reasons=self.held)
                    if self.held else ""))

        self._run({**self.base, **tuner.values}, seconds, done)

    def _cool_result(self, tuner):
        if not tuner.best:
            self._reject(_("This processor needs its stock voltage."))
            return
        text = _("{degrees} cooler under full load").format(
            degrees=labels.degrees(max(0, tuner.degrees)))
        if tuner.watts is not None:
            text += ", " + _("{watts} less").format(watts=labels.watts(max(0, tuner.watts)))
        self._ask_keep({**self.base, **tuner.best}, text + ". " + _(
            "If the computer ever freezes with light work, choose a smaller value."))

    def _ask_keep(self, values, text):
        """Like a new screen resolution: no answer means no."""
        dialog = Adw.AlertDialog(heading=_("Keep {settings}?").format(
            settings=self._words(values)))
        dialog.add_response("back", _("Go back"))
        dialog.add_response("keep", _("Keep"))
        dialog.set_response_appearance("keep", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response("back")
        left = [KEEP_SECONDS]
        self.question = dialog

        def count():
            dialog.set_body(f"{text}\n\n" + _(
                "Without an answer it goes back in {count} s.").format(count=left[0]))
            left[0] -= 1
            if left[0] < 0:
                timer[0] = 0
                dialog.close()
                return False
            return True

        def answered(_dialog, answer):
            if self.question is not dialog:
                return  # Only the first answer counts.
            if timer[0]:
                GLib.source_remove(timer[0])
            self.question = None
            if answer == "keep":
                self._say(_("In use: {settings}").format(settings=self._words(values)))
                self.client.update(overclock=values)
                self._show_sliders(values)
            else:
                self._reject(_("The settings from before are back."))

        dialog.connect("response", answered)
        timer = [GLib.timeout_add_seconds(1, count)]
        count()
        # The trial must last at least as long as the question.
        self.client.try_overclock(values, KEEP_SECONDS + 5, lambda: None, lambda: None)
        dialog.present(self)

    # ---- values from the service ---------------------------------------

    def on_capabilities(self, facts):
        first = facts["fixed"] != self.facts.get("fixed")
        self.facts, self.offer = facts, facts["overclock"]
        if first:
            self.loading = True
            self._make_pickers(facts["fixed"])
            self.loading = False
        offer = self.offer
        maker = {"locked": _("Locked by Intel in this processor"),
                 "secure-boot": _("Unlocked, but Secure Boot forbids it"),
                 "amd": _("Linux has no driver of its own for this on AMD yet"),
                 "missing": _("Not available here")}
        self.can_ratio.value.set_label(
            _("up to {value} more").format(value=f"{offer['steps'] * 100} " + _("MHz"))
            if offer["steps"] else maker[offer["ratio_reason"]])
        power = offer["power"].get("pl1") or offer["power"].get("pl2")
        self.can_power.value.set_label(
            _("from {low} to {high}").format(low=power["stock"], high=f"{power['high']} "
                                             + _("W"))
            if power else {
                "locked": _("Locked by the firmware of this computer"),
                "unlimited": _("Already without a limit"),
                "amd": _("Linux has no driver of its own for this on AMD yet"),
            }.get(offer["power_reason"], _("Not available here")))
        self.can_volts.value.set_label(
            _("up to {value} lower").format(value=f"{offer['volts']} " + _("mV"))
            if offer["volts"] else {
                "locked": _("Not allowed by the BIOS of this computer"),
                "model": _("Not known well enough for this processor"),
            }.get(offer["volts_reason"]) or maker.get(offer["volts_reason"], labels.NO_DATA))
        for key, row in self.sliders.items():
            limit = ({"stock": 0, "high": offer["steps"]} if key == "steps"
                     else {"stock": 0, "high": offer["volts"]} if key == "uv"
                     else offer["power"].get(key))
            row.set_visible(bool(limit and limit["high"]))
            if limit and limit["high"]:
                row.scale.set_range(limit["stock"], limit["high"])
        faster = bool(offer["steps"] or offer["power"])
        possible = faster or bool(offer["volts"])
        self.auto_button.set_visible(faster)
        self.cool_button.set_visible(bool(offer["volts"]))
        self.cool_note.set_visible(bool(offer["volts"]))
        self.auto.set_visible(possible)
        self.manual.set_visible(possible)
        self.fixed_box.set_sensitive(facts["control"] != "none")
        self.keep.set_sensitive(facts["control"] != "none")
        if self.settings:
            self.show_settings(self.settings)

    def _show_sliders(self, values):
        for key, row in self.sliders.items():
            stock = self.offer["power"].get(key, {}).get("stock", 0)
            row.scale.set_value(values.get(key, stock))
            self._on_slider(row.scale, key)

    def on_settings(self, settings):
        # The top frequency may have moved, or the voltage was checked just now.
        if self.settings and any(
                settings[k] != self.settings[k] for k in ("overclock", "expert")):
            self.client.load_capabilities()
        self.settings = settings
        self.at_start.set_visible(bool(settings["fixed"] or settings["overclock"]))
        self.gate.set_visible(not settings["expert"])
        self.body.set_visible(settings["expert"])
        self.keep.set_active(bool(settings["fixed"]))
        for kind, khz in settings["fixed"].items():
            if kind in self.pickers and khz in self.pickers[kind].choices:
                self.pickers[kind].set_chosen(khz)
        if self.offer and not self.test:
            self._show_sliders(settings["overclock"])

    def on_snapshot(self, snapshot):
        self.snapshot = snapshot
        speeds, kinds = snapshot["sample"]["core_khz"], self.facts.get("kinds", {})
        for kind, picker in self.pickers.items():
            own = [khz for cpu, khz in speeds.items() if kinds.get(cpu, "") == kind]
            if own:
                picker.show(speed=sum(own) / len(own))
        if self.test:
            self.test.add(snapshot)
        expert = snapshot["expert"]
        pause = {
            "battery": _("Paused on battery"), "hot": _("Paused, too hot"),
            "guard-off": _("Needs the thermal guard to be on"),
            "no-sensor": _("No temperature sensor"),
        }.get(expert["pause"])
        self.in_force.value.set_label(pause or self._words(expert["overclock"]))
        self.in_force.set_subtitle(_(
            "The computer stopped while it was overclocked, so overclocking was "
            "switched off.") if expert["recovered"] else "")
