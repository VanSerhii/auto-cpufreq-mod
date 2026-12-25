"""Profiles in the window: the list, saving, files, and the comparison before one is
used. Nothing changes until the user has seen what is and what will be."""
from gettext import gettext as _
from pathlib import Path

from gi.repository import Adw, Gio, GLib, Gtk, Pango

from ..core import profiles
from ..core.profiles import SUFFIX, Entry, Library, Profile, ProfileError
from . import profile_words
from .profile_art import BeforeAfter, ChangePicture, Legend, ProfilePicture

FOLDER = Path(GLib.get_user_config_dir(), "auto-cpufreq-mod", "profiles")
CARD = 262


def wrapped(text, *classes, **options):
    return Gtk.Label(label=text, wrap=True, xalign=0, css_classes=list(classes),
                     wrap_mode=Pango.WrapMode.WORD_CHAR, **options)


def column(spacing=12, margin=0, **options):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=spacing, margin_top=margin,
                   margin_bottom=margin, margin_start=margin, margin_end=margin, **options)


def ready_entries():
    found = []
    for name, values in profiles.ready_made().items():
        title, note = profile_words.ready_made(name)
        found.append(Entry(Profile(title, values, note), None, "ready", True, name))
    return found


class ProfileCard(Gtk.Box):
    def __init__(self, section, entry):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, css_classes=["card"],
                         width_request=CARD)
        self.section, self.entry = section, entry
        inside = column(8, 14)
        self.append(inside)
        top = Gtk.Box(spacing=6)
        top.append(Gtk.Label(label=entry.profile.name, xalign=0, hexpand=True, max_width_chars=14,
                             ellipsize=Pango.EllipsizeMode.END, css_classes=["heading"],
                             tooltip_text=entry.profile.name))
        words = {"foreign": _("From someone else"), "changed": _("Changed by hand"),
                 "ready": _("Ready-made"), "own": _("Yours")}[entry.origin]
        top.append(Gtk.Label(label=words, css_classes=[
            "caption", "acfm-badge", "acfm-foreign" if entry.origin in ("foreign", "changed")
            else "acfm-own"]))
        inside.append(top)
        self.picture = ProfilePicture()
        inside.append(self.picture)
        inside.append(Gtk.Label(
            label=entry.profile.note, xalign=0, wrap=True, lines=2, vexpand=True, yalign=0,
            ellipsize=Pango.EllipsizeMode.END, max_width_chars=30,
            css_classes=["dim-label", "caption"],
            tooltip_text=entry.profile.note or None))
        row = Gtk.Box(spacing=6)
        self.use = Gtk.Button(hexpand=True)
        self.use.connect("clicked", lambda _b: section.open(entry))
        row.append(self.use)
        actions = [("document-save-as-symbolic", _("Save as a file"), section.export)]
        if entry.path:
            actions.append(("user-trash-symbolic", _("Remove this profile"), section.remove))
        for icon, text, action in actions:
            button = Gtk.Button(icon_name=icon, tooltip_text=text, css_classes=["flat"])
            button.connect("clicked", lambda _b, a=action: a(entry))
            row.append(button)
        inside.append(row)

    def update(self, settings, facts):
        found = profiles.compare(settings, self.entry.profile, facts)
        self.picture.update(profiles.after(settings, found), facts)
        active = profiles.is_active(settings, self.entry.profile, facts)
        self.use.set_label(_("In use now") if active else _("Compare and use…"))
        self.use.set_css_classes(["flat", "acfm-active"] if active else [])


class ProfilesSection(Gtk.Box):
    """The part of the Automation page."""

    def __init__(self, client):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        self.client, self.library = client, Library(FOLDER)
        self.settings, self.facts, self.snapshot = None, {}, {}
        self.cards = []
        buttons = Adw.WrapBox(child_spacing=10, line_spacing=8, margin_start=8) if (
            hasattr(Adw, "WrapBox")) else Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.save = Gtk.Button(label=_("Save my settings as a profile…"),
                               css_classes=["suggested-action"])
        self.save.connect("clicked", lambda _b: SaveDialog(self).present(self.get_root()))
        self.load = Gtk.Button(label=_("Open a file…"))
        self.load.connect("clicked", lambda _b: self.choose_file())
        self.back = Gtk.Button(label=_("Back to the settings before…"))
        self.back.connect("clicked", lambda _b: self.go_back())
        for button in (self.save, self.load, self.back):
            button.set_halign(Gtk.Align.START)
            buttons.append(button)
        self.append(buttons)
        self.flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, column_spacing=14,
                                row_spacing=14, min_children_per_line=1,
                                max_children_per_line=3, homogeneous=True)
        self.append(self.flow)
        self.append(Legend())
        self.reload()

    def reload(self):
        self.flow.remove_all()
        self.cards = [ProfileCard(self, entry)
                      for entry in (*self.library.entries(), *ready_entries())]
        for card in self.cards:
            self.flow.append(card)
            card.get_parent().set_focusable(False)
        self.refresh()

    def refresh(self):
        self.back.set_visible(self.library.previous_path.exists())
        ready = bool(self.settings and self.facts)
        for button in (self.save, self.load, self.back, *(card.use for card in self.cards)):
            button.set_sensitive(ready)
        if ready:
            for card in self.cards:
                card.update(self.settings, self.facts)

    def update(self, settings=None, facts=None, snapshot=None):
        self.settings = settings or self.settings
        self.facts = facts or self.facts
        self.snapshot = snapshot or self.snapshot
        if settings or facts:
            self.refresh()

    # ---- files ---------------------------------------------------------

    def _files(self, dialog):
        kind = Gtk.FileFilter(name=_("Profiles"))
        for suffix in (SUFFIX[1:], "conf", "toml"):
            kind.add_suffix(suffix)
        everything = Gtk.FileFilter(name=_("All files"))
        everything.add_pattern("*")
        kinds = Gio.ListStore.new(Gtk.FileFilter)
        kinds.append(kind)
        kinds.append(everything)
        dialog.set_filters(kinds)
        return dialog

    def choose_file(self):
        def chosen(source, result):
            try:
                file = source.open_finish(result)
            except GLib.Error:
                return  # Cancelled.
            self.open_file(file)

        self._files(Gtk.FileDialog(title=_("Open a profile"))).open(self.get_root(), None, chosen)

    def open_file(self, file):
        """Also for a file that was opened from the file manager."""
        try:
            stream = file.read(None)
            data = stream.read_bytes(profiles.LARGEST + 1, None).get_data()
            stream.close(None)
            name = Path(file.get_basename()).stem
            profile = profiles.adapt(profiles.parse(data, name), self.facts)
        except GLib.Error as error:
            self.client.emit("failed", error.message)
            return
        except ProfileError as problem:
            self._explain(problem)
            return
        self.open(Entry(profile, None, "foreign", False))

    def _explain(self, problem):
        dialog = Adw.AlertDialog(heading=_("This file cannot be used"),
                                 body=profile_words.error(problem))
        dialog.add_response("close", _("Close"))
        dialog.present(self.get_root())
        self.problem = dialog

    def export(self, entry):
        dialog = self._files(Gtk.FileDialog(
            title=_("Save as a file"),
            initial_name=profiles.file_name(entry.profile.name) + SUFFIX))
        folder = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOCUMENTS)
        if folder:
            dialog.set_initial_folder(Gio.File.new_for_path(folder))

        def chosen(source, result):
            try:
                file = source.save_finish(result)
            except GLib.Error:
                return  # Cancelled.
            self.write(entry, file.get_path())

        dialog.save(self.get_root(), None, chosen)

    def write(self, entry, path):
        try:
            profiles.write_whole(Path(path), profiles.dump(entry.profile).encode())
        except (OSError, TypeError) as error:
            self.client.emit("failed", str(error))
        else:
            self.client.emit("failed", _("Saved"))

    # ---- the list ------------------------------------------------------

    def open(self, entry):
        self.dialog = CompareDialog(self, entry)
        self.dialog.present(self.get_root())

    def remove(self, entry):
        dialog = Adw.AlertDialog(
            heading=_("Remove “{name}”?").format(name=entry.profile.name),
            body=_("The present settings stay as they are."))
        dialog.add_response("cancel", _("Cancel"))
        dialog.add_response("remove", _("Remove"))
        dialog.set_response_appearance("remove", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.connect("response", lambda _d, answer: answer == "remove" and (
            self.library.remove(entry), self.reload()))
        dialog.present(self.get_root())

    def add(self, profile, own):
        try:
            entry = self.library.add(profile, own)
        except OSError as error:
            self.client.emit("failed", str(error))
            return None
        self.reload()
        return entry

    def go_back(self):
        previous = self.library.previous()
        if previous:
            previous.name = _("Settings before the last profile")
            self.open(Entry(previous, None, "own", True, "previous"))

    def use(self, entry, changes):
        before = self.settings

        def done():
            try:
                if entry.id != "undo":
                    self.library.keep_previous(before)
            except OSError as error:
                self.client.emit("failed", str(error))
            self.refresh()
            toast = Adw.Toast(title=GLib.markup_escape_text(
                _("“{name}” is in use").format(name=entry.profile.name)),
                button_label=_("Undo"), timeout=12)
            back = {key: before[key] for key in changes}
            toast.connect("button-clicked", lambda _t: self.client.apply_profile(
                back, self.refresh))
            self.get_root().toasts.add_toast(toast)

        self.client.apply_profile(changes, done)


class SaveDialog(Adw.Dialog):
    """Name, note, and which of the settings go into the profile."""

    def __init__(self, section):
        super().__init__(title=_("Save as a profile"), content_width=560, content_height=760)
        self.section = section
        page = Adw.PreferencesPage()
        look = Adw.PreferencesGroup()
        self.picture = ProfilePicture()
        self.picture.update(section.settings, section.facts)
        look.add(Adw.Clamp(maximum_size=300, child=self.picture))
        page.add(look)
        about = Adw.PreferencesGroup()
        self.name = Adw.EntryRow(title=_("Name"))
        self.note = Adw.EntryRow(title=_("What is it for? (optional)"))
        self.name.connect("changed", lambda _r: self._check())
        about.add(self.name)
        about.add(self.note)
        page.add(about)
        parts = Adw.PreferencesGroup(title=_("What goes in"), description=_(
            "What you leave out stays unchanged when the profile is used."))
        self.parts = {}
        for name in profiles.PARTS:
            keys = profiles.PARTS[name]
            row = Adw.SwitchRow(title=profile_words.part(name), active=True, subtitle=", ".join(
                GLib.markup_escape_text(profile_words.value(k, section.settings[k]))
                for k in keys), subtitle_lines=2)
            row.connect("notify::active", lambda _r, _p: self._check())
            self.parts[name] = row
            parts.add(row)
        page.add(parts)
        page.add(Adw.PreferencesGroup(description=_(
            "The file also names the model of this computer and its processor, so that others "
            "know where the profile comes from. Overclocking, undervolting and fixed "
            "frequencies are never saved: they could harm another processor.")))
        self.button = Gtk.Button(label=_("Save"), css_classes=["suggested-action"])
        self.button.connect("clicked", lambda _b: self.save())
        header = Adw.HeaderBar(show_end_title_buttons=False, show_start_title_buttons=False)
        cancel = Gtk.Button(label=_("Cancel"))
        cancel.connect("clicked", lambda _b: self.close())
        header.pack_start(cancel)
        header.pack_end(self.button)
        view = Adw.ToolbarView(content=page)
        view.add_top_bar(header)
        self.set_child(view)
        self._check()

    def _chosen(self):
        return [name for name, row in self.parts.items() if row.get_active()]

    def _check(self):
        self.button.set_sensitive(bool(self.name.get_text().strip() and self._chosen()))

    def save(self):
        computer = " ".join(filter(None, (_read_dmi("sys_vendor"), _read_dmi("product_name"))))
        profile = profiles.of_settings(
            self.name.get_text(), self.section.settings, self._chosen(), self.note.get_text(),
            computer, self.section.facts.get("model", ""))
        if self.section.add(profile, own=True):
            self.close()


def _read_dmi(name):
    try:
        return Path("/sys/class/dmi/id", name).read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError):
        return ""


class CompareDialog(Adw.Dialog):
    """How it is, how it will be, and why. For a profile of someone else the button works
    only after the user has taken the responsibility."""

    def __init__(self, section, entry):
        super().__init__(title=entry.profile.name, content_width=860, content_height=860)
        self.section, self.entry = section, entry
        self.found = profiles.compare(section.settings, entry.profile, section.facts,
                                      section.snapshot)
        self.changes = profiles.changes(self.found)
        self.foreign = not entry.accepted
        body = column(22, 20)
        body.set_margin_top(6)
        if entry.origin in ("foreign", "changed"):
            body.append(self._origin())
        elif entry.profile.note:
            body.append(wrapped(entry.profile.note, "dim-label"))
        self.picture = BeforeAfter()
        self.picture.update(section.settings, profiles.after(section.settings, self.found),
                            section.facts, self.changes)
        body.append(self.picture)
        body.append(Legend())
        rings = _("The rings are today: midnight on top, noon below.") + " " + (
            _("Outside on mains, inside on battery.") if section.facts.get("laptop") else "")
        body.append(Gtk.Label(label=rings.strip(), wrap=True, css_classes=["dim-label", "caption"],
                              justify=Gtk.Justification.CENTER))
        for risk in dict.fromkeys(c.risk for c in self.found if c.risk):
            body.append(self._box("dialog-warning-symbolic", _("Look at this first"),
                                  profile_words.risk(risk), "acfm-warn"))
        self._sections(body)
        self.agree = None
        if self.foreign and self.changes:
            body.append(self._consent())
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, child=body)
        view = Adw.ToolbarView(content=scroll)
        view.add_top_bar(Adw.HeaderBar())
        view.add_bottom_bar(self._buttons())
        self.set_child(view)

    @staticmethod
    def _box(icon, title, text, style):
        box = Gtk.Box(spacing=14, css_classes=["acfm-note", style])
        box.append(Gtk.Image(icon_name=icon, pixel_size=24, valign=Gtk.Align.START))
        words = column(4, hexpand=True)
        words.append(wrapped(title, "heading"))
        words.append(wrapped(text))
        box.append(words)
        box.words = words
        return box

    def _origin(self):
        profile = self.entry.profile
        title = _("A profile of someone else")
        if self.entry.origin == "changed":
            title = _("This profile was changed outside of the program")
        elif profile.foreign_format:
            title = _("A configuration of auto-cpufreq")
        lines = [profile.note] if profile.note else []
        if profile.foreign_format:
            lines.append(_("Translated into the settings of this program. Frequencies are "
                           "recalculated for your processor."))
        else:
            lines.append(_("Made on: {computer}").format(computer=", ".join(filter(None, (
                profile.computer, profile.processor))) or _("unknown computer")))
        return self._box("acfm-profile-symbolic", title, "\n".join(lines), "acfm-info")

    def _sections(self, body):
        changed = [c for c in self.found if c.state == "change"]
        same = [c for c in self.found if c.state == "same"]
        skipped = [c for c in self.found if c.state == "skip"]
        self.rows = []
        if changed:
            body.append(wrapped(_("What changes: {count}").format(count=len(changed)), "title-3"))
            table = column(14)
            heads = Gtk.Box(homogeneous=True, margin_start=18, margin_end=18)
            for text in (_("Now"), _("With the profile")):
                heads.append(Gtk.Label(label=text, xalign=0 if not heads.get_first_child()
                                       else 0.12, css_classes=["dim-label", "caption-heading"]))
            table.append(heads)
            for change in changed:
                card = Gtk.Box(css_classes=["card"])
                inside = column(8, 16, hexpand=True)
                inside.append(wrapped(profile_words.title(change.key), "heading"))
                inside.append(ChangePicture(change))
                if change.khz:
                    inside.append(wrapped(profile_words.recalculated(change)))
                inside.append(wrapped(profile_words.explain(change.key), "dim-label"))
                card.append(inside)
                table.append(card)
                self.rows.append(change.key)
            body.append(table)
        else:
            body.append(wrapped(_("Nothing changes: these settings are in force already."),
                                "title-4"))
        group = Adw.PreferencesGroup()
        for title, note, items, words in (
                (_("Stays as it is: {count}").format(count=len(same)), "", same,
                 lambda c: profile_words.value(c.key, c.before)),
                (_("Does not fit this computer: {count}").format(count=len(skipped)),
                 _("These settings are skipped."), skipped,
                 lambda c: profile_words.skipped(c.reason))):
            if items:
                more = Adw.ExpanderRow(title=title, subtitle=note)
                for change in items:
                    more.add_row(Adw.ActionRow(
                        title=GLib.markup_escape_text(profile_words.title(change.key)),
                        subtitle=GLib.markup_escape_text(words(change))))
                group.add(more)
        handled, ignored = self.entry.profile.handled, self.entry.profile.ignored
        if handled:
            more = Adw.ExpanderRow(
                title=_("The program does this itself: {count}").format(count=len(handled)))
            for line, reason in handled:
                more.add_row(Adw.ActionRow(
                    title=GLib.markup_escape_text(line),
                    subtitle=GLib.markup_escape_text(profile_words.handled(reason))))
            group.add(more)
        if ignored:
            more = Adw.ExpanderRow(
                title=_("Unknown lines of the file: {count}").format(count=len(ignored)),
                subtitle=_("They have no effect."))
            for line in ignored:
                more.add_row(Adw.ActionRow(title=GLib.markup_escape_text(line)))
            group.add(more)
        if same or skipped or handled or ignored:
            body.append(group)

    def _consent(self):
        box = self._box("dialog-warning-symbolic", _("You use it at your own risk"),
                        profile_words.responsibility(), "acfm-warn")
        self.agree = Gtk.CheckButton(label=profile_words.agreement(), margin_top=8)
        self.agree.get_last_child().set_wrap(True)
        self.agree.get_last_child().add_css_class("heading")
        self.agree.connect("toggled", lambda _c: self._check())
        box.words.append(self.agree)
        return box

    def _buttons(self):
        row = Gtk.Box(spacing=10, margin_top=10, margin_bottom=10, margin_start=16,
                      margin_end=16, halign=Gtk.Align.END)
        cancel = Gtk.Button(label=_("Cancel") if self.changes else _("Close"))
        cancel.connect("clicked", lambda _b: self.close())
        self.set_focus(cancel)  # Otherwise the page opens scrolled down to a control.
        row.append(cancel)
        # A new file can go to the list without being used.
        self.keep = Gtk.Button(label=_("Only add to the list"))
        self.keep.set_visible(self.entry.origin == "foreign" and not self.entry.path)
        self.keep.connect("clicked", lambda _b: self._add() and self.close())
        row.append(self.keep)
        self.apply = Gtk.Button(label=_("Use the profile"), css_classes=["suggested-action"],
                                visible=bool(self.changes))
        self.apply.connect("clicked", lambda _b: self._use())
        row.append(self.apply)
        self._check()
        return row

    def _check(self):
        self.apply.set_sensitive(bool(self.changes) and (
            self.agree is None or self.agree.get_active()))

    def _add(self):
        entry = self.section.add(self.entry.profile, own=False)
        if entry:
            self.entry = entry
        return entry

    def _use(self):
        if self.foreign:
            if not self.agree.get_active() or not (self.entry.path or self._add()):
                return
            try:
                self.section.library.accept(self.entry)
            except OSError as error:
                self.section.client.emit("failed", str(error))
                return
        self.section.use(self.entry, self.changes)
        self.close()
