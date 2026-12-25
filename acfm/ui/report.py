"""Window for a problem report. The user sees all of it and sends it himself."""
from gettext import gettext as _

from gi.repository import Adw, GLib, Gio, Gtk

from ..core import report


def text_box(height, text="", mono=False):
    view = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, monospace=mono, top_margin=8,
                        bottom_margin=8, left_margin=10, right_margin=10)
    view.get_buffer().set_text(text)
    frame = Gtk.ScrolledWindow(child=view, min_content_height=height,
                               css_classes=["card"], hscrollbar_policy=Gtk.PolicyType.NEVER)
    return frame, view


def content(view):
    buffer = view.get_buffer()
    return buffer.get_text(*buffer.get_bounds(), False)


class ReportDialog(Adw.Dialog):
    def __init__(self, window):
        super().__init__(title=_("Report a problem"), content_width=680, content_height=760)
        self.window = window
        tools = window.pages["tools"]
        language = window.prefs["language"]
        version = f"{Gtk.get_major_version()}.{Gtk.get_minor_version()}"
        snapshot = tools.snapshot and {"conflicts": [], **tools.snapshot}
        text = report.collect(tools.facts, snapshot, (
            f"GTK {version}, libadwaita {Adw.get_major_version()}.{Adw.get_minor_version()}",
            f"Language of the window: {language}"))

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin_top=4,
                      margin_bottom=18, margin_start=20, margin_end=20)
        for words in (
            _("The report holds only technical facts: versions, the processor, its "
              "limits and the last errors. Names, addresses and folders are replaced."),
            _("Nothing is sent by itself. The button opens a new issue on GitHub, and "
              "you send it there. Issues are public and need a free account."),
        ):
            box.append(Gtk.Label(label=words, wrap=True, xalign=0))
        box.append(Gtk.Label(label=_("What happened? (you may leave it empty)"), xalign=0,
                             css_classes=["heading"], margin_top=8))
        frame, self.note = text_box(80)
        box.append(frame)
        box.append(Gtk.Label(label=_("The whole report, you can change it"), xalign=0,
                             css_classes=["heading"], margin_top=8))
        frame, self.text = text_box(240, text, mono=True)
        frame.set_vexpand(True)
        box.append(frame)
        buttons = Gtk.Box(spacing=8, margin_top=6)
        for label, action, style in (
            (_("Save…"), self._save, []), (_("Copy"), self._copy, []),
            (_("Open on GitHub"), self._open, ["suggested-action"]),
        ):
            button = Gtk.Button(label=label, css_classes=["pill", *style])
            button.connect("clicked", action)
            if style:
                button.set_hexpand(True)
                button.set_halign(Gtk.Align.END)
            buttons.append(button)
        box.append(buttons)
        self.toasts = Adw.ToastOverlay(child=box)
        view = Adw.ToolbarView(content=self.toasts)
        view.add_top_bar(Adw.HeaderBar())
        self.set_child(view)

    def _full(self):
        note = content(self.note).strip()
        return (note + "\n\n" if note else "") + content(self.text)

    def _say(self, text):
        self.toasts.add_toast(Adw.Toast(title=GLib.markup_escape_text(text)))

    def _copy(self, _button):
        self.get_clipboard().set(self._full())
        self._say(_("Copied"))

    def _save(self, _button):
        dialog = Gtk.FileDialog(initial_name="auto-cpufreq-problem.txt")

        def chosen(source, result):
            try:
                file = source.save_finish(result)
                file.replace_contents(self._full().encode(), None, False,
                                      Gio.FileCreateFlags.NONE, None)
            except GLib.Error as error:
                if not error.matches(Gtk.dialog_error_quark(), Gtk.DialogError.DISMISSED):
                    self._say(error.message)
                return
            self._say(_("Saved"))

        dialog.save(self.window, None, chosen)

    def _open(self, _button):
        url, cut = report.issue_url(content(self.text), content(self.note))
        if cut:
            self.get_clipboard().set(self._full())
            self._say(_("The page holds only the beginning. The whole report is copied: "
                        "paste it there with Ctrl+V."))
        Gtk.UriLauncher(uri=url).launch(self.window, None, None)
