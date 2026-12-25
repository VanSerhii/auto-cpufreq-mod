"""The language of the window. It can differ from the language of the system."""
import gettext
import locale
import os

DOMAIN = "auto-cpufreq-mod"
FOLDER = os.environ.get("ACFM_LOCALE", "/usr/share/locale")
SYSTEM = os.environ.get("LANGUAGE")
# Each language in its own words, so that everybody finds the way back.
NAMES = {"en": "English", "de": "Deutsch", "es": "Español", "fr": "Français",
         "it": "Italiano", "pl": "Polski", "pt": "Português", "ru": "Русский",
         "uk": "Українська", "ja": "日本語", "zh_CN": "简体中文"}


def use(name):
    """Switch gettext, and with it GTK. Texts already on screen do not change."""
    if name in NAMES:
        os.environ["LANGUAGE"] = name
    elif SYSTEM is None:
        os.environ.pop("LANGUAGE", None)
    else:
        os.environ["LANGUAGE"] = SYSTEM
    try:
        locale.setlocale(locale.LC_ALL, "")
    except locale.Error:
        pass  # A missing system locale must not stop the program.
    gettext.bindtextdomain(DOMAIN, FOLDER)
    gettext.textdomain(DOMAIN)
