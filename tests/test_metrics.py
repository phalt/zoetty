import importlib.util
import shutil
import subprocess
from pathlib import Path

import pytest

from zoetty import metrics

SCRIPT = Path(__file__).parent.parent / "scripts" / "measure_fonts.py"
ASCII = [chr(code) for code in range(32, 127)]


def test_sans_text_is_as_wide_as_its_characters_at_the_size_asked_for():
    assert metrics.width("", 14) == 0
    assert metrics.width("Add a demo", 14) == pytest.approx(metrics.width("Add a ", 14) + metrics.width("demo", 14))
    assert metrics.width("Add a demo", 28) == pytest.approx(2 * metrics.width("Add a demo", 14))
    # Proportional, not monospace: a row of i's is far narrower than a row of W's.
    assert metrics.width("iiii", 14) < metrics.width("WWWW", 14) / 2


def test_bold_text_is_wider():
    assert metrics.width("Steps", 14, bold=True) > metrics.width("Steps", 14)


def test_the_symbols_layouts_draw_are_measured():
    for symbol in "•✓✗…─‘’“”–—→↑":
        assert 0 < metrics.width(symbol, 10) < max(metrics.width(char, 10) for char in ASCII), symbol


def test_characters_it_has_not_measured_take_the_widest_advance_so_they_never_overflow():
    widest = max(metrics.width(char, 10) for char in [*ASCII, *"•✓✗…─‘’“”–—→↑"])
    assert metrics.width("漢", 10) == widest and metrics.width("🎞", 10, bold=True) >= widest


def _chromium() -> bool:
    if shutil.which("node") is None:
        return False
    return subprocess.run(["node", "-e", "require('playwright')"], capture_output=True).returncode == 0


@pytest.mark.skipif(not _chromium(), reason="needs Node with Playwright and Chromium, as scripts/measure_fonts.py does")
def test_widths_match_what_chromium_draws_in_the_reference_font():
    """The committed table is still the font: Chromium's widths for whole strings, kerning and all, agree."""
    loaded = importlib.util.spec_from_file_location("measure_fonts", SCRIPT)
    assert loaded is not None and loaded.loader is not None
    script = importlib.util.module_from_spec(loaded)
    loaded.loader.exec_module(script)
    samples = [
        "Add a demo of our CLI to the README, and make sure it can't go stale.",
        "I'll write a zoetty clip, build it, and check it the way CI will.",
        "Done. The README shows docs/clips/demo.svg, built from real output.",
        "WAVE To Ta Yo 1234567890 !@#$%^&*()_+-=[]{};:'\",.<>/?\\|`~",
        "• ✓ ✗ … ─ ‘quotes’ “quotes” – —",
    ]
    regular, bold = script.measure(samples)
    # The table has no kerning, which only ever tightens Chromium's text, so it never measures a row too
    # narrow. Within 2%, even for a string made of kerning pairs.
    for heavy, widths in ((False, regular), (True, bold)):
        for text, measured in zip(samples, widths):
            assert measured * 0.999 <= metrics.width(text, 1, bold=heavy) <= measured * 1.02, text
