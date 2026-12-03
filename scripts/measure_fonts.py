"""Measure the reference sans font in Chromium and rewrite the advance widths in zoetty/metrics.py.

    uv run python scripts/measure_fonts.py

Needs Node with Playwright and its Chromium (`npm install -g playwright && npx playwright install chromium`),
and the reference font installed. Each character is measured on a canvas at 1000px, so the widths are the
ones Chromium lays text out with, fallback glyphs included.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

FONT = "Liberation Sans"
EXTRA = "•✓✗…─│●⎿‘’“”–—→↑"
CHARACTERS = "".join(map(chr, range(32, 127))) + EXTRA
METRICS = Path(__file__).parent.parent / "zoetty" / "metrics.py"
TABLE = re.compile(r"(# measured: start\n).*?(\s*# measured: end)", re.DOTALL)

# Prints each string's width in em, regular then bold. A missing font would fall back to monospace,
# where "i" and "W" are as wide as each other, so that's an error rather than a table of 0.6s.
_SCRIPT = """
const { chromium } = require("playwright");
const strings = JSON.parse(require("fs").readFileSync(0, "utf8"));
(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage();
  const widths = await page.evaluate(([family, strings]) => {
    const context = document.createElement("canvas").getContext("2d");
    const measure = (weight) => {
      context.font = `${weight} 1000px "${family}", monospace`;
      return strings.map((text) => context.measureText(text).width / 1000);
    };
    context.font = `1000px "${family}", monospace`;
    if (context.measureText("i").width === context.measureText("W").width) throw new Error(`${family} isn't installed`);
    return [measure(400), measure(700)];
  }, [%s, strings]);
  console.log(JSON.stringify(widths));
  await browser.close();
})().catch((error) => { console.error(error.message); process.exit(1); });
"""


def measure(strings: list[str]) -> tuple[list[float], list[float]]:
    """Each string's width in em as Chromium draws it in the reference font: regular, then bold."""
    result = subprocess.run(
        ["node", "-e", _SCRIPT % json.dumps(FONT)], input=json.dumps(strings), capture_output=True, text=True
    )
    if result.returncode:
        sys.exit(f"measuring failed: {result.stderr.strip()}")
    regular, bold = json.loads(result.stdout)
    return regular, bold


def main() -> None:
    regular, bold = measure(list(CHARACTERS))
    rows = "".join(
        f"    {char!r}: ({normal:.3f}, {heavy:.3f}),\n" for char, normal, heavy in zip(CHARACTERS, regular, bold)
    )
    table = f"SANS = {{\n{rows}}}"
    METRICS.write_text(TABLE.sub(lambda match: match[1] + table + match[2], METRICS.read_text(), count=1))
    subprocess.run(["ruff", "format", "--quiet", str(METRICS)], check=True)
    print(f"wrote {len(CHARACTERS)} widths of {FONT} to {METRICS}")


if __name__ == "__main__":
    main()
