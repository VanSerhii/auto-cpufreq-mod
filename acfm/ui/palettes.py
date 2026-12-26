"""Colour palettes. "system" keeps the desktop's own accent colour."""
from gi.repository import Adw, Gtk

# name: (label, accent, accent text on light, accent text on dark,
#        light window, light card, dark window, dark card)
PALETTES = {
    "system": None,
    "aurora": ("#0b7fab", "#066488", "#5ccbf5", "#f1f7fa", "#ffffff", "#0f1a24", "#182733"),
    "ruby": ("#c0243c", "#a11a30", "#ff8f9d", "#fbf4f5", "#ffffff", "#211519", "#302025"),
    "emerald": ("#128057", "#0c6846", "#5fdba6", "#f1f8f5", "#ffffff", "#0f1d18", "#192c25"),
    "amber": ("#a45a00", "#874900", "#ffbf66", "#fbf7f0", "#ffffff", "#201910", "#30261a"),
}

LOWEST_OPACITY = 40  # Below this, text is lost in what lies behind the window.

STYLE = """
.numeric { font-feature-settings: "tnum"; }
.mode-bar button { border-radius: 99px; background: none; font-weight: 600; min-height: 44px;
  margin: 4px 0; padding: 0 6px; transition: color 300ms; }
.mode-bar button:hover:not(:checked) { background: alpha(currentColor, 0.07); }
.mode-bar button:checked { color: @accent_fg_color; }
levelbar.share > trough { min-height: 5px; border-radius: 9px; padding: 0; }
levelbar.share block { min-height: 5px; border-radius: 9px; border: none; }
levelbar.share block.filled { background: @accent_color; }
.about-banner { padding: 18px; border-radius: 18px; color: white;
  background: linear-gradient(120deg, #101a3c, #1b3f6b 60%, #57307a); }
.about-banner .dim-label { opacity: 0.8; }
.help-tip { padding: 14px 16px; border-radius: 12px; border-left: 4px solid @accent_color;
  background: alpha(@accent_color, 0.12); }
.acfm-badge { padding: 2px 8px; border-radius: 99px; }
.acfm-own { background: alpha(currentColor, 0.1); }
.acfm-foreign { background: alpha(#e5a50a, 0.28); }
.acfm-active { color: @accent_color; font-weight: 700; }
.acfm-note { padding: 14px 16px; border-radius: 12px; }
.acfm-info { background: alpha(@accent_color, 0.12); }
.acfm-warn { background: alpha(#e5a50a, 0.16); }
.acfm-warn image { color: #e5a50a; }
.acfm-day { padding: 4px 7px; min-height: 22px; }
.acfm-day:checked { background: alpha(@accent_color, 0.3); }
.acfm-rail { padding: 10px 18px 10px 14px; border-radius: 12px; }
.acfm-rail.acfm-flat { padding: 8px 10px; }
.acfm-rail:checked { background: alpha(@accent_color, 0.18); }
.acfm-rail:checked image { color: @accent_color; }
.acfm-found { background: alpha(@accent_color, 0.2); transition: background 300ms; }
.swatch { min-width: 28px; min-height: 28px; padding: 0; border-radius: 99px;
  border: 1px solid alpha(currentColor, 0.25); }
.swatch-aurora { background: #0b7fab; } .swatch-ruby { background: #c0243c; }
.swatch-emerald { background: #128057; } .swatch-amber { background: #a45a00; }
.swatch-system { background: linear-gradient(135deg, #ffffff 50%, #2e2e32 50%); }
.swatch:checked { outline: 3px solid @accent_color; outline-offset: 1px; }
"""


class PaletteManager:
    def __init__(self, display):
        self.name, self.opacity = "system", 100
        self.manager = Adw.StyleManager.get_for_display(display)
        self._provider = Gtk.CssProvider()
        base = Gtk.CssProvider()
        base.load_from_data(STYLE, -1)
        for provider in (base, self._provider):
            Gtk.StyleContext.add_provider_for_display(
                display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.manager.connect("notify::dark", lambda *_: self._load())

    def set_palette(self, name):
        self.name = name if name in PALETTES else "system"
        self._load()

    def set_scheme(self, name):
        self.manager.set_color_scheme({
            "light": Adw.ColorScheme.FORCE_LIGHT,
            "dark": Adw.ColorScheme.FORCE_DARK,
        }.get(name, Adw.ColorScheme.DEFAULT))

    def set_opacity(self, percent):
        self.opacity = max(LOWEST_OPACITY, min(100, percent))
        self._load()

    def _load(self):
        css = palette_css(self.name, self.manager.get_dark())
        if self.opacity < 100:
            css += ("\nwindow.acfm-main { background-color: "
                    f"alpha(@window_bg_color, {self.opacity / 100}); }}")
        self._provider.load_from_data(css, -1)


def palette_css(name, dark):
    palette = PALETTES[name]
    if palette is None:
        return ""
    accent, on_light, on_dark, *surfaces = palette
    window, card = surfaces[2:] if dark else surfaces[:2]
    colors = {
        "accent_bg_color": accent,
        "accent_fg_color": "#ffffff",
        "accent_color": on_dark if dark else on_light,
        "window_bg_color": window,
        "view_bg_color": card,
        "headerbar_bg_color": window,
        "sidebar_bg_color": card if dark else window,
        "sidebar_backdrop_color": window,
        "card_bg_color": card,
        "dialog_bg_color": window,
        "popover_bg_color": card,
    }
    css = "".join(f"@define-color {key} {value};\n" for key, value in colors.items())
    # libadwaita 1.6 and newer reads CSS variables, older versions named colours.
    if (Adw.MAJOR_VERSION, Adw.MINOR_VERSION) >= (1, 6):
        css += ":root {" + "".join(
            f"--{key.replace('_', '-')}: {value};" for key, value in colors.items()) + "}"
    return css
