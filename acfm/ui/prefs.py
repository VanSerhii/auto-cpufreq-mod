"""Preferences of the window itself, stored for the current user."""
import json
import os
import tempfile
from pathlib import Path

from gi.repository import GLib

DEFAULTS = {"palette": "system", "scheme": "system", "interval": 2,
            "language": "system", "battery_look": "auto",
            "window_opacity": 100,
            "check_updates": False, "checked_at": 0,
            # Read by the GNOME widget.
            "panel": True, "panel_freq": True, "panel_temp": True,
            "panel_power": False, "panel_load": False,
            "panel_battery": False,
            "panel_position": "right", "widget_opacity": 100}


class UiPrefs:
    def __init__(self):
        self.path = Path(GLib.get_user_config_dir(), "auto-cpufreq-mod", "ui.json")
        self.values = dict(DEFAULTS)
        try:
            saved = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if isinstance(saved, dict):
            self.values.update({
                k: v for k, v in saved.items()
                if k in DEFAULTS and type(v) is type(DEFAULTS[k])})

    def reset(self):
        self.path.unlink(missing_ok=True)
        self.values = dict(DEFAULTS)

    def __getitem__(self, key):
        return self.values[key]

    def __setitem__(self, key, value):
        self.values[key] = value
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(dir=self.path.parent)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(self.values, stream)
        os.replace(name, self.path)
