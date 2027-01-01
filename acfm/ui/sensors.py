"""All sensors of the computer, and the search for those that Ubuntu leaves asleep."""
from gettext import gettext as _

from gi.repository import Adw, Gio, GLib, Gtk

from . import labels
from .pages import Page, fact_row
from .scenes import SearchPicture
from .sensor_art import ComputerMap, SensorLanes, split_parts


def action_row(label, run):
    row = Adw.ActionRow()
    row.button = Gtk.Button(label=label, valign=Gtk.Align.CENTER)
    row.button.connect("clicked", lambda _button: run())
    row.add_suffix(row.button)
    return row


COLD = 15  # Degrees. Some BIOSes fill a zone with a fixed number.


class DiskHeat:
    """The temperatures that Ubuntu itself knows from the self-test of SATA disks
    (UDisks2). It asks a disk every ten minutes and never wakes it up for that."""

    NAME, EVERY = "org.freedesktop.UDisks2", 60_000_000

    def __init__(self):
        self.found, self._asked = {}, None

    def ask(self):
        now = GLib.get_monotonic_time()
        if self._asked is None or now - self._asked >= self.EVERY:
            self._asked = now
            Gio.bus_get(Gio.BusType.SYSTEM, None, self._connected)

    def _connected(self, _source, result):
        try:
            bus = Gio.bus_get_finish(result)
        except GLib.Error:
            return
        bus.call(self.NAME, "/org/freedesktop/UDisks2", "org.freedesktop.DBus.ObjectManager",
                 "GetManagedObjects", None, None, Gio.DBusCallFlags.NONE, 10_000, None,
                 self._got)

    def _got(self, bus, result):
        try:
            self.found = self.read(bus.call_finish(result).unpack()[0])
        except GLib.Error:
            self.found = {}

    def read(self, objects):
        """{"sda": degrees}. UDisks2 counts in kelvin, and 0 means unknown."""
        found = {}
        for path, sides in objects.items():
            drive = sides.get(f"{self.NAME}.Block", {}).get("Drive")
            kelvin = objects.get(drive, {}).get(f"{self.NAME}.Drive.Ata", {}).get(
                "SmartTemperature", 0)
            if 250 < kelvin < 400:
                found[path.rsplit("/", 1)[1]] = kelvin - 273.15
        return found


def with_disks(sensors, disks, heat):
    """Adds what Ubuntu knows about disks that have no sensor of their own."""
    known = {s["disk"] for s in sensors}
    return sensors + [
        {"chip": "udisks2", "kind": "temp", "value": heat[disk["name"]], "label": "udisks2",
         "meaning": "", "main": False, "critical": None, "disk": disk["name"]}
        for disk in disks if disk["name"] not in known and disk["name"] in heat]


def prepared(sensors):
    """The same sensors with a name in the user's language; those without one apart."""
    named, nameless, count = [], [], {}
    plain = [(s["chip"], s["kind"], s["disk"]) for s in sensors if not (s["label"] or s["meaning"])]
    for index, sensor in enumerate(sensors):
        kind = sensor["chip"], sensor["kind"], sensor["disk"]
        known = labels.sensor_meaning(sensor["meaning"])
        if known or sensor["label"]:
            title, words = known or labels.sensor_label(sensor["label"])
        else:
            count[kind] = count.get(kind, 0) + 1
            title, words = labels.sensor_kind(sensor["kind"]), ""
            if plain.count(kind) > 1:
                title += f" {count[kind]}"
        if sensor["chip"] == "acpitz":
            title = _("Zone of the BIOS {number}").format(number=count.get(kind, 1))
            words = _("its maker does not tell where it is")
            if sensor["value"] < COLD:
                words = _("colder than any room: not a real measurement")
        if sensor["critical"]:
            words = _("critical {value}").format(value=labels.degrees(sensor["critical"]))
        found = {**sensor, "title": title, "words": words,
                 "doubtful": sensor["chip"] == "acpitz" and sensor["value"] < COLD,
                 "id": f"{sensor['chip']}|{index}|{sensor['label']}"}
        hidden = sensor["kind"] == "in" and not (sensor["label"] or sensor["meaning"])
        (nameless if hidden else named).append(found)
    return named, nameless


class SensorsPage(Page):
    def __init__(self, client):
        super().__init__(client)
        self.settings, self.facts, self.on_ac = None, {}, True
        self.parts, self.shape, self.values = {}, None, []
        self.disks, self.heat, self.charge = [], DiskHeat(), 100
        self.heading(_("All sensors"), _(
            "Press a part to see only its sensors. The light band on a scale shows the "
            "lowest and highest value since the window was opened."))
        self.map = self.add(ComputerMap(self._on_part))
        self.lanes = self.add(SensorLanes())
        self.nameless = self.add(self.group())
        self.nameless.set_visible(False)
        self.hidden = None
        self._build_search()

    # ---- the readings ---------------------------------------------------------

    def on_snapshot(self, snapshot):
        self.on_ac = snapshot["sample"]["on_ac"]
        batteries = snapshot["sample"]["batteries"]
        self.charge = (batteries[0]["percent"] or 0) if batteries else 100
        self._show_search(snapshot["search"])

    def on_details(self, details):
        self.disks = details.get("disks") or []
        self.heat.ask()
        named, nameless = prepared(with_disks(
            details.get("sensors") or [], self.disks, self.heat.found))
        self.parts = split_parts(named, self.disks)
        for widget in (self.map, self.lanes):
            widget.set_visible(bool(self.parts))
        if self.parts:
            self.map.update(self.parts, self.on_ac, bool(self.facts.get("laptop")),
                            self.disks, self.charge)
            self._show_lanes()
        self._show_nameless(nameless, any(s["kind"] == "in" and s["meaning"] for s in named))

    def _on_part(self, _part):
        self._show_lanes()

    def _show_lanes(self):
        part = self.map.part
        self.lanes.update({part: self.parts[part]} if part in self.parts else self.parts,
                          self.disks)

    def _show_nameless(self, sensors, some_known):
        """Numbers that nobody can explain stay folded away."""
        shape = [s["id"] for s in sensors], some_known
        self.nameless.set_visible(bool(sensors))
        if shape != self.shape:
            self.shape, self.values = shape, []
            if self.hidden:
                self.nameless.remove(self.hidden)
            self.hidden = Adw.ExpanderRow(
                title=_("Voltages without a name"),
                subtitle=_("The maker of the board does not tell what they are, and "
                           "their numbers can be far from the real voltage.")
                if some_known else
                _("This board is not in the list yet. Send a problem report from the "
                  "menu, and the names can be added."))
            for sensor in sensors:
                row = fact_row(GLib.markup_escape_text(sensor["title"]))
                self.hidden.add_row(row)
                self.values.append(row.value)
            self.nameless.add(self.hidden)
        for value, sensor in zip(self.values, sensors):
            value.set_label(labels.reading(sensor["kind"], sensor["value"]))

    # ---- the search -------------------------------------------------------------

    def _build_search(self):
        self.look = action_row(_("Find"), self._ask_search)
        self.look.set_title(_("Find all sensors"))
        self.board = action_row(_("Undo"), lambda: self.client.update(board_drivers=[]))
        self.board.set_title(_("Added sensors"))
        self.left_out = action_row(
            _("Allow again"), lambda: self.client.update(blocked_drivers=[]))
        self.board_group = self.add(self.group())
        for row in (self.look, self.board, self.left_out):
            self.board_group.add(row)
        self.searching, self.searched = 0, False  # While this window is open
        self.picture = self.add(SearchPicture())
        self.picture.set_visible(False)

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
        elif self.facts.get("has_fan"):
            words = _("Nothing more found. All that Linux can read here is shown already.")
        else:
            words = _("Nothing found. Linux has no driver for this computer, or its "
                      "firmware does not let go of the sensors.")
        self.look.set_subtitle(words)

    def _show_board(self):
        """The search, what it has found, and what had to be left out."""
        settings, facts = self.settings or {}, self.facts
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

    def on_settings(self, settings):
        if self.settings and self.settings["board_drivers"] != settings["board_drivers"]:
            self.client.load_capabilities()  # There are other sensors now.
        self.settings = settings
        self._show_board()

    def on_capabilities(self, facts):
        self.facts = facts
        self._show_board()
