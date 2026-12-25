"""Who decides about the speed: the kernel, or this program. With a comparison
that is measured on this very computer."""
import json
import os
import subprocess
import time
from gettext import gettext as _

from gi.repository import GLib, Gtk

from .. import burn
from ..core.compare import Result, average, better, percent
from . import labels
from .pages import Page
from .scenes import CompareChart, MethodPicture, TurboTrace

SECONDS = 24        # Load for each run.
SETTLE_SECONDS = 4  # Before it, so that the first is not still at work.
METHODS = ("kernel", "watch")
# Twice and crosswise, so that a computer getting warmer favours neither.
ORDER = ("kernel", "watch", "watch", "kernel")


def method_name(name):
    return {"kernel": _("The processor decides itself"),
            "watch": _("The program watches turbo")}[name]


class ControlPage(Page):
    def __init__(self, client):
        super().__init__(client)
        self.facts, self.settings = {}, None
        self.timer, self.workers, self.results = None, [], {}
        self.denied = False
        client.connect("refused", lambda _c: setattr(self, "denied", True))
        self.heading(_("Who controls the speed"), _(
            "Both ways use the same processor driver. They differ in who decides when "
            "turbo goes on."))
        self.cards, first = {}, None
        cards = []
        for name, lead, good, bad in (
            ("kernel",
             _("The processor and the Linux kernel choose the speed themselves. The "
               "program only sets the mode and the limits."),
             [_("Reacts within thousandths of a second"),
              _("No extra work for the processor"),
              _("Best for most computers, above all newer ones")],
             [_("Uses turbo even for tiny tasks")]),
            ("watch",
             _("The program looks at load and temperature every two seconds and switches "
               "turbo on and off. The idea is that of Adnan Hodzic."),
             [_("No turbo without real work: cooler and quieter at rest"),
              _("Turbo pauses before it gets hot"),
              _("Can help older laptops")],
             [_("Turbo comes up to two seconds late")]),
        ):
            card, first = self._card(name, lead, good, bad, first)
            cards.append(card)
        self.split(*cards)
        for card in cards:
            card.set_valign(Gtk.Align.FILL)

        self.heading(_("Turbo in the last minutes"))
        self.trace = self.add(TurboTrace())
        self.state = Gtk.Label(xalign=0, wrap=True, margin_start=14, css_classes=["dim-label"])
        self.add(self.state)

        self.heading(_("Which is better here?"), _(
            "Both ways get the same work, and the program measures speed, power and heat. "
            "It takes two minutes. Close heavy programs first."))
        self.chart = self.add(CompareChart())
        self.chart.set_visible(False)
        self.verdict = Gtk.Label(wrap=True, justify=Gtk.Justification.CENTER, visible=False,
                                 css_classes=["heading"])
        self.add(self.verdict)
        self.button = Gtk.Button(halign=Gtk.Align.CENTER)
        self.button.connect("clicked", lambda _b: self.stop(_("Stopped by you"))
                            if self.timer else self._compare())
        self.add(self.button)
        self._show_button()

    def _card(self, name, lead, good, bad, first):
        choice = Gtk.CheckButton(label=method_name(name), group=first,
                                 css_classes=["title-3"])
        choice.connect("toggled", lambda b: b.get_active() and self.save(method=name))
        self.cards[name] = choice
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin_top=16,
                      margin_bottom=16, margin_start=16, margin_end=16)
        box.append(choice)
        box.append(Gtk.Label(
            label={"kernel": _("Standard in Ubuntu, recommended"),
                   "watch": _("The idea of auto-cpufreq")}[name],
            xalign=0, css_classes=["dim-label"], margin_start=30, margin_top=0))
        box.append(MethodPicture(name))
        box.append(Gtk.Label(label=lead, wrap=True, xalign=0))
        for words, sign, style in ((good, "+", "success"), (bad, "−", "warning")):
            for text in words:
                line = Gtk.Box(spacing=10)
                line.append(Gtk.Label(label=sign, css_classes=["heading", style],
                                      valign=Gtk.Align.START, width_chars=2))
                line.append(Gtk.Label(label=text, wrap=True, xalign=0, hexpand=True))
                box.append(line)
        card = Gtk.Box(css_classes=["card"])
        card.append(box)
        click = Gtk.GestureClick()
        click.connect("released", lambda *_a: choice.get_sensitive()
                      and choice.set_active(True))
        card.add_controller(click)
        return card, first or choice

    # ---- comparison ----------------------------------------------------

    def _show_button(self):
        running = self.timer is not None
        self.button.set_label(_("Stop") if running else _("Compare on this computer"))
        self.button.set_css_classes(
            ["pill", "destructive-action" if running else "suggested-action"])
        for choice in self.cards.values():
            choice.set_sensitive(not running and bool(self.facts.get("has_turbo")))

    def _say(self, text):
        self.verdict.set_label(text)
        self.verdict.set_visible(bool(text))

    def _compare(self):
        self.before = self.settings["method"]
        self.results, self.queue, self.phase = {}, list(ORDER), None
        self.denied = False
        self.chart.set_visible(True)
        self._say("")
        self.timer = GLib.timeout_add(500, self._step)
        self._show_button()
        self._next()

    def _next(self):
        self.now = self.queue.pop(0)
        self.phase, self.samples = "wait", []
        self.since = time.monotonic()
        if self.settings["method"] != self.now:
            self.client.update(method=self.now)

    def _step(self):
        now = time.monotonic()
        spent = now - self.since
        if self.phase == "wait":
            if self.settings["method"] != self.now:
                if spent > 125 or self.denied:  # No password was given.
                    self.stop()
            elif spent >= SETTLE_SECONDS:
                self._start()
        elif self.phase == "work":
            self.client.refresh()
            if all(w.poll() is not None for w in self.workers):
                self._collect()
            elif spent > SECONDS + 10:
                self.stop(_("Stopped, because the readings stopped coming"))
        if self.timer:
            part = min(1, spent / SECONDS) if self.phase == "work" else 0
            done = 4 - len(self.queue) - 1
            self._chart(self.now, (done + part) / 4)
        return self.timer is not None

    def _start(self):
        self.phase, self.since = "work", time.monotonic()
        command = ["/usr/bin/python3", "-I", burn.__file__, str(SECONDS), str(os.getpid()),
                   "bench"]
        # Half of the threads: with all of them busy both ways are the same.
        self.workers = [subprocess.Popen(command, stdin=subprocess.DEVNULL,
                                         stdout=subprocess.PIPE, text=True)
                        for _index in range(max(1, self.facts["threads"] // 2))]

    def _collect(self):
        try:
            rows = [json.loads(w.communicate()[0]) for w in self.workers]
        except ValueError:
            self.stop(_("Stopped, because the readings stopped coming"))
            return
        self.workers = []
        mean = lambda values: sum(values) / len(values) if values else None
        power = [p for p, _t in self.samples if p is not None]
        heat = [t for _p, t in self.samples if t is not None]
        self.results.setdefault(self.now, []).append(Result(
            mean([r["ms"] for r in rows]), sum(r["work"] for r in rows), mean(power),
            max(heat, default=None)))
        if self.queue:
            self._next()
            return
        self._end()
        self._say(self._words())

    def _chart(self, running, part):
        self.chart.update({m: average(r) for m, r in self.results.items()}, running, part)

    def _words(self):
        parts = []
        for less, key, text in (
            (True, "answer_ms", _("{name} answers short tasks {percent} faster.")),
            (False, "work", _("{name} does {percent} more long work.")),
            (True, "joules", _("{name} needs {percent} less energy for the same work.")),
        ):
            a, b = ([getattr(r, key) for r in self.results[m]] for m in METHODS)
            winner = better(a, b, less)
            if winner:
                parts.append(text.format(name=method_name(METHODS[winner > 0]),
                                         percent=labels.percent(percent(sum(a), sum(b)))))
        return " ".join(parts) or _(
            "No real difference on this computer. Let the processor decide: it is simpler.")

    def _end(self):
        GLib.source_remove(self.timer) if self.timer else None
        self.timer = None
        for worker in self.workers:
            worker.kill()
            worker.communicate()
        self.workers = []
        if self.settings["method"] != self.before:
            self.client.update(method=self.before)
        self._chart(None, 0)
        self._show_button()

    def stop(self, reason=""):
        if self.timer:
            self._end()
            self._say(reason)

    # ---- values from the service ---------------------------------------

    def on_capabilities(self, facts):
        self.facts = facts
        self._show_button()
        self.button.set_sensitive(facts["has_turbo"])

    def on_history(self, rows):
        self.trace.replace(rows)

    def on_settings(self, settings):
        self.settings = settings
        self.cards[settings["method"]].set_active(True)

    def on_snapshot(self, snapshot):
        sample = snapshot["sample"]
        free = bool(self.settings) and self.settings["turbo"] == "auto" and (
            snapshot["mode"] != "performance" and snapshot["profile"] != "power-saver"
            and snapshot["reason"] != "fixed")
        self.button.set_sensitive(bool(self.facts.get("has_turbo")) and (
            free or self.timer is not None))
        self.trace.watching = bool(snapshot["watcher"])
        self.trace.add(sample)
        if self.timer and self.phase == "work":
            self.samples.append((sample["power"], sample["temperature"]))
        if not self.facts.get("has_turbo"):
            text = _("This processor has no turbo that can be switched, so there is nothing "
                     "to choose.")
        elif not snapshot["watcher"] and free:
            text = _("Turbo is allowed or forbidden by the mode. The processor uses it "
                     "when it needs it.")
        elif not free:
            text = _("Your mode or your turbo setting decides now, so the watcher rests.")
        else:
            text = {"load": _("Turbo is on, because there is work."),
                    "idle": _("Turbo is off, because there is little work."),
                    "warm": _("Turbo pauses until the processor is cooler.")}[
                        snapshot["watcher"]]
        self.state.set_label(text)
