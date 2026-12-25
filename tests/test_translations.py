import re
import subprocess
from pathlib import Path

import pytest

PO = Path(__file__).parent.parent / "po"


@pytest.mark.parametrize("language", (PO / "LINGUAS").read_text().split())
def test_complete_and_same_placeholders(language):
    """A lost {value} would crash the window in that language only."""
    text = subprocess.run(["msgcat", "--no-wrap", PO / f"{language}.po"],
                          stdout=subprocess.PIPE, text=True, check=True).stdout
    pairs = re.findall(r'^msgid "(.+)"\nmsgstr "(.*)"$', text, re.M)
    assert len(pairs) > 150
    for source, translated in pairs:
        assert translated, source
        fields = [sorted(re.findall(r"\{\w+\}", s)) for s in (source, translated)]
        assert fields[0] == fields[1], source


def test_no_text_is_overlooked():
    """xgettext skips texts inside of f-strings, so they must stand elsewhere too."""
    known = (PO / "auto-cpufreq-mod.pot").read_text(encoding="utf-8")
    for path in (PO.parent / "acfm").rglob("*.py"):
        for text in re.findall(r"_\('([^']+)'\)", path.read_text(encoding="utf-8")):
            assert f'msgid "{text}"' in known, (path.name, text)
