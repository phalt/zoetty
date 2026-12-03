"""How wide sans text is, without a browser to measure it in.

An SVG shown as an image can't load a font, so zoetty can't measure text where it's drawn.
Instead it keeps the advance widths of one reference font, Liberation Sans, which has the same
widths as Arial and Helvetica, and lays text out with those. Renderers pin each row to the
width measured here, so whatever font a viewer falls back to fits.

Monospace text needs no table: every character is `MONO` em wide.
"""

MONO = 0.6
FONT = "Liberation Sans"
# The fonts with these widths, first, for renderers to ask for.
STACK = 'Arial,"Liberation Sans","Helvetica Neue",Helvetica,sans-serif'

# Each character's advance in em, (regular, bold). Written by scripts/measure_fonts.py: rerun it to change them.
# measured: start
SANS = {
    " ": (0.278, 0.278),
    "!": (0.278, 0.333),
    '"': (0.355, 0.474),
    "#": (0.556, 0.556),
    "$": (0.556, 0.556),
    "%": (0.889, 0.889),
    "&": (0.667, 0.722),
    "'": (0.191, 0.238),
    "(": (0.333, 0.333),
    ")": (0.333, 0.333),
    "*": (0.389, 0.389),
    "+": (0.584, 0.584),
    ",": (0.278, 0.278),
    "-": (0.333, 0.333),
    ".": (0.278, 0.278),
    "/": (0.278, 0.278),
    "0": (0.556, 0.556),
    "1": (0.556, 0.556),
    "2": (0.556, 0.556),
    "3": (0.556, 0.556),
    "4": (0.556, 0.556),
    "5": (0.556, 0.556),
    "6": (0.556, 0.556),
    "7": (0.556, 0.556),
    "8": (0.556, 0.556),
    "9": (0.556, 0.556),
    ":": (0.278, 0.333),
    ";": (0.278, 0.333),
    "<": (0.584, 0.584),
    "=": (0.584, 0.584),
    ">": (0.584, 0.584),
    "?": (0.556, 0.611),
    "@": (1.015, 0.975),
    "A": (0.667, 0.722),
    "B": (0.667, 0.722),
    "C": (0.722, 0.722),
    "D": (0.722, 0.722),
    "E": (0.667, 0.667),
    "F": (0.611, 0.611),
    "G": (0.778, 0.778),
    "H": (0.722, 0.722),
    "I": (0.278, 0.278),
    "J": (0.500, 0.556),
    "K": (0.667, 0.722),
    "L": (0.556, 0.611),
    "M": (0.833, 0.833),
    "N": (0.722, 0.722),
    "O": (0.778, 0.778),
    "P": (0.667, 0.667),
    "Q": (0.778, 0.778),
    "R": (0.722, 0.722),
    "S": (0.667, 0.667),
    "T": (0.611, 0.611),
    "U": (0.722, 0.722),
    "V": (0.667, 0.667),
    "W": (0.944, 0.944),
    "X": (0.667, 0.667),
    "Y": (0.667, 0.667),
    "Z": (0.611, 0.611),
    "[": (0.278, 0.333),
    "\\": (0.278, 0.278),
    "]": (0.278, 0.333),
    "^": (0.469, 0.584),
    "_": (0.556, 0.556),
    "`": (0.333, 0.333),
    "a": (0.556, 0.556),
    "b": (0.556, 0.611),
    "c": (0.500, 0.556),
    "d": (0.556, 0.611),
    "e": (0.556, 0.556),
    "f": (0.278, 0.333),
    "g": (0.556, 0.611),
    "h": (0.556, 0.611),
    "i": (0.222, 0.278),
    "j": (0.222, 0.278),
    "k": (0.500, 0.556),
    "l": (0.222, 0.278),
    "m": (0.833, 0.889),
    "n": (0.556, 0.611),
    "o": (0.556, 0.611),
    "p": (0.556, 0.611),
    "q": (0.556, 0.611),
    "r": (0.333, 0.389),
    "s": (0.500, 0.556),
    "t": (0.278, 0.333),
    "u": (0.556, 0.611),
    "v": (0.500, 0.556),
    "w": (0.722, 0.778),
    "x": (0.500, 0.556),
    "y": (0.500, 0.556),
    "z": (0.500, 0.500),
    "{": (0.334, 0.389),
    "|": (0.260, 0.280),
    "}": (0.334, 0.389),
    "~": (0.584, 0.584),
    "•": (0.350, 0.350),
    "✓": (0.602, 0.602),
    "✗": (0.602, 0.602),
    "…": (1.000, 1.000),
    "─": (0.708, 0.708),
    "│": (0.625, 0.625),
    "●": (0.604, 0.604),
    "⎿": (1.000, 1.000),
    "‘": (0.222, 0.278),
    "’": (0.222, 0.278),
    "“": (0.333, 0.500),
    "”": (0.333, 0.500),
    "–": (0.556, 0.556),
    "—": (1.000, 1.000),
    "→": (1.000, 1.000),
    "↑": (0.500, 0.500),
}
# measured: end

_WIDEST = max((width for widths in SANS.values() for width in widths), default=1.0)


def width(text: str, size: float, bold: bool = False) -> float:
    """How many pixels wide `text` is in the reference sans font at `size` pixels.

    Characters the table doesn't have take its widest advance, so they can't overflow.
    """
    return size * sum(SANS[char][bold] if char in SANS else _WIDEST for char in text)
