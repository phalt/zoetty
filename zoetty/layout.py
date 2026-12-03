"""Lay out a chat clip as a thread of blocks placed in pixels, for the panel and bubbles styles.

The terminal style puts messages on the character grid (timeline.py). These styles draw sans
text, so they're laid out here with widths from metrics.py: each message becomes blocks that
appear at set times, holding the boxes, dots and rows of text the renderers draw as they are.
What differs between styles is one table, LOOKS, rather than a branch per style.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from itertools import accumulate
from typing import Literal, NamedTuple

from zoetty import markdown, metrics
from zoetty.clip import Clip, Message
from zoetty.markup import COLOURS, DEFAULT_TYPING_DELAY, Segment, parse, plain
from zoetty.timeline import MAX_TYPING, MIN_TYPING, START, Playback, fill, output, percent, reply, wrap

Font = Literal["sans", "mono"]
# A theme colour, or one of the surfaces themes.surfaces derives from them.
Colour = str

SIZE: dict[Font, float] = {"sans": 14, "mono": 13}
LINE: dict[Font, float] = {"sans": 21, "mono": 19}  # row heights
MONO = SIZE["mono"] * metrics.MONO  # every monospace character's width
COLUMN = 8.4  # a terminal clip's column, so a chat clip `cols` wide is as wide as a terminal one
PAD_X, PAD_Y = 24, 18
PARAGRAPH = 8  # between the paragraphs, lists and code blocks of a reply
EASE = 0.3  # seconds the thread takes to scroll
DOT = 3.5  # thinking dots: radius, and how far apart
DOTS = 12
STYLES = ("bold", "italic", "dim")
_TOKEN = re.compile(r"\s*(?:\w+|[^\w\s]+)")  # what a reply streams in at a time: a word, or a run of punctuation
_CHARACTER = re.compile(r"\s*\S")  # what the composer types at a time
SEND = 0.35  # between the last character typed and the message being sent
BUTTON = 13  # the send button's radius
PLACEHOLDER = "Message…"


@dataclass(frozen=True)
class Text:
    """A run of text in one font and style, placed where it was measured to go."""

    x: float
    width: float
    text: str
    font: Font
    colour: Colour
    styles: tuple[str, ...] = ()  # bold, italic and dim


@dataclass(frozen=True)
class Row:
    """A line of text, and how it streams in.

    `reveal` lists (time, x) steps: from each time the row shows up to x. Until the first, a cover
    in the colour of the surface under the row hides it. A row with no steps shows with its block.
    """

    y: float  # top
    font: Font  # sets its height, though inline code in a sans row is monospace
    texts: list[Text]
    cover: Colour
    reveal: list[tuple[float, float]] = field(default_factory=list)

    @property
    def height(self) -> float:
        return LINE[self.font]


@dataclass(frozen=True)
class Box:
    x: float
    y: float
    width: float
    height: float
    fill: Colour | None
    stroke: Colour | None = None
    radius: float = 0


@dataclass(frozen=True)
class Dot:
    """A circle: a reply's mark, a thinking dot that pulses, or a running tool's dot that blinks."""

    x: float
    y: float
    radius: float
    colour: Colour
    motion: Literal["pulse", "blink"] | None = None
    delay: float = 0  # seconds into its motion, so thinking dots pulse one after another


@dataclass(frozen=True)
class Block:
    """Everything one moment adds to the thread: shown from `at`, and gone again at `until` if set."""

    at: float
    boxes: list[Box] = field(default_factory=list)
    dots: list[Dot] = field(default_factory=list)
    rows: list[Row] = field(default_factory=list)
    until: float | None = None


@dataclass(frozen=True, kw_only=True)
class Thread(Playback):
    """A chat clip laid out: the window under its bar, `width` by `height`.

    `blocks` scroll inside the view, which is `view` tall from `top`. `composer` blocks stay put
    below it. `scroll` lists (time, pixels scrolled) each time the thread moves up.
    """

    width: float
    height: float
    top: float
    view: float
    blocks: list[Block]
    composer: list[Block]
    scroll: list[tuple[float, float]]

    @property
    def last(self) -> float:
        """How far the thread has scrolled at the end."""
        return self.scroll[-1][1] if self.scroll else 0

    def scrolls(self, name: str, length: Callable[[float], str]) -> str:
        """Keyframes that scroll the thread up, easing into each new place over EASE seconds, as chat apps do."""
        frames, before = [], 0.0
        for (at, shift), (after, _) in zip(self.scroll, [*self.scroll[1:], (self.duration, 0)]):
            frames.append(
                f"{percent(at, self.duration)}{{transform:translateY(-{length(before)});"
                "animation-timing-function:ease-out}"
                f"{percent(min(at + EASE, after), self.duration)}{{transform:translateY(-{length(shift)})}}"
            )
            before = shift
        return (
            f"@keyframes {name}-scroll{{0%{{transform:translateY(0)}}{''.join(frames)}"
            f"100%{{transform:translateY(-{length(self.last)})}}}}"
        )


@dataclass(frozen=True)
class Surface:
    """Where a kind of message sits in the column, and what's behind its text."""

    fill: Colour | None = None  # None: the text sits straight on the window
    text: Colour = "fg"
    stroke: Colour | None = None
    radius: float = 0
    pad: tuple[float, float] = (0, 0)  # inside the fill, x and y
    indent: float = 0  # from the column's left edge
    right: bool = False  # against the column's right edge
    fit: bool = False  # as wide as its text, rather than the whole column
    widest: float = 1  # the most of the column it may take


@dataclass(frozen=True)
class Look:
    """How a style draws a thread."""

    user: Surface
    assistant: Surface
    tool: Surface
    code: Surface  # a code block in a reply
    thinking: Surface  # behind the thinking dots
    gap: float  # between messages
    mark: Colour | None = None  # a dot before each reply
    composer: bool = False  # the user's messages are typed into a box at the bottom, then sent


LOOKS = {
    "panel": Look(
        user=Surface(fill="bar", stroke="line", radius=8, pad=(14, 9)),
        assistant=Surface(indent=18),
        tool=Surface(fill="bar", stroke="line", radius=8, pad=(14, 6), indent=18),
        code=Surface(fill="bar", stroke="line", radius=6, pad=(12, 6)),
        thinking=Surface(indent=18),
        gap=12,
        mark="magenta",
    ),
    "bubbles": Look(
        user=Surface(fill="blue", text="bg", radius=16, pad=(14, 8), right=True, fit=True, widest=0.75),
        assistant=Surface(fill="surface", radius=16, pad=(14, 8), fit=True, widest=0.85),
        tool=Surface(fill="bar", stroke="line", radius=10, pad=(12, 6), fit=True, widest=0.85),
        code=Surface(fill="inset", text="inset-fg", radius=8, pad=(10, 6)),
        thinking=Surface(fill="surface", radius=16, pad=(14, 8), fit=True),
        gap=10,
        composer=True,
    ),
}


class _Laid(NamedTuple):
    """A message laid out: its blocks, when each part of it comes into view, when it ends and how low it reaches."""

    blocks: list[Block]
    seen: list[tuple[float, float]]
    end: float
    bottom: float


class _Lines(NamedTuple):
    """Rows of a reply before they're placed: (indent, segments) each."""

    kind: markdown.Kind
    font: Font
    rows: list[tuple[float, list[Segment]]]


def _advance(char: str, font: Font, styles: tuple[str, ...]) -> float:
    """A character's width. Inline code is monospace."""
    if font == "mono" or "code" in styles:
        return MONO
    return metrics.width(char, SIZE["sans"], "bold" in styles)


def _sans(char: str, styles: tuple[str, ...]) -> float:
    return _advance(char, "sans", styles)


def _width(segments: list[Segment], font: Font) -> float:
    return sum(_advance(char, font, segment.styles) for segment in segments for char in segment.text)


def _texts(segments: list[Segment], x: float, font: Font, colour: Colour) -> list[Text]:
    """Segments placed one after another from x. Inline code is cyan monospace."""
    texts = []
    for segment in segments:
        code = "code" in segment.styles
        colours = [style for style in segment.styles if style in COLOURS]
        width = _width([segment], font)
        texts.append(
            Text(
                x,
                width,
                segment.text,
                "mono" if code else font,
                colours[-1] if colours else "cyan" if code else colour,
                tuple(style for style in segment.styles if style in STYLES),
            )
        )
        x += width
    return texts


def _span(surface: Surface, width: float) -> float:
    """The widest a surface's text may be, in a window `width` wide."""
    return (width - 2 * PAD_X - surface.indent) * surface.widest - 2 * surface.pad[0]


def _box(surface: Surface, width: float, content: float, y: float, height: float) -> Box:
    """The box a surface puts around content `content` wide and `height` tall, from y down."""
    inside = min(content, _span(surface, width)) if surface.fit else _span(surface, width)
    across = inside + 2 * surface.pad[0]
    x = width - PAD_X - across if surface.right else PAD_X + surface.indent
    return Box(x, y, across, height + 2 * surface.pad[1], surface.fill, surface.stroke, surface.radius)


def _stream(row: Row, start: float, speed: float, token: re.Pattern[str] = _TOKEN) -> tuple[Row, float]:
    """The row revealed a token (a word, say) at a time from `start`, at `speed` characters a second,
    and when it's done."""
    line = "".join(text.text for text in row.texts)
    if not line.strip():
        return row, start
    widths = (_advance(char, text.font, text.styles) for text in row.texts for char in text.text)
    edges = list(accumulate(widths, initial=row.texts[0].x))
    reveal = [(round(start + match.start() / speed, 3), edges[match.end()]) for match in token.finditer(line)]
    return replace(row, reveal=reveal), round(start + len(line) / speed, 3)


def _typing(clip: Clip, text: str) -> float:
    """How long a user's message takes to type, as in a terminal clip."""
    return min(max(len(text) / clip.typing_speed, MIN_TYPING), MAX_TYPING)


def _thinking(look: Look, width: float, at: float, until: float, y: float) -> Block:
    """Three dots that pulse one after another where the reply will be."""
    surface = look.thinking
    box = _box(surface, width, 2 * (DOT + DOTS), y, LINE["sans"])
    x, middle = box.x + surface.pad[0] + DOT, box.y + box.height / 2
    dots = [Dot(x + DOTS * index, middle, DOT, "fg", "pulse", 0.2 * index) for index in range(3)]
    return Block(at, [box] if surface.fill else [], dots, until=until)


def _user(look: Look, clip: Clip, message: Message, t: float, y: float, width: float) -> _Laid:
    """The user's message in its box, all at once: straight away, or once it's typed into the composer and sent."""
    surface = look.user
    text = (message.text or "").strip()
    if look.composer:
        t = round(t + DEFAULT_TYPING_DELAY + _typing(clip, text) + SEND, 3)
    lines = [row for line in text.split("\n") for row in fill([Segment(line)], _span(surface, width), _sans)]
    box = _box(surface, width, max(_width(line, "sans") for line in lines), y, len(lines) * LINE["sans"])
    x, top = box.x + surface.pad[0], box.y + surface.pad[1]
    cover = surface.fill or "bg"
    rows = [
        Row(top + index * LINE["sans"], "sans", _texts(line, x, "sans", surface.text), cover)
        for index, line in enumerate(lines)
    ]
    bottom = box.y + box.height
    return _Laid([Block(t, [box] if surface.fill else [], rows=rows)], [(t, bottom)], t, bottom)


def _parts(blocks: list[markdown.Block], inner: float, code: Surface) -> list[_Lines]:
    """A reply's paragraphs, headings, items and code blocks, wrapped to `inner` but not placed yet."""
    parts = []
    for block in blocks:
        if block.kind == "code":
            columns = max(int((inner - 2 * code.pad[0]) // MONO), 1)
            lines = plain(block.segments).split("\n")
            parts.append(_Lines("code", "mono", [(0, row) for line in lines for row in wrap([Segment(line)], columns)]))
            continue
        bold = ("bold",) if block.kind == "heading" else ()
        segments = [Segment(part.text, tuple(dict.fromkeys((*bold, *part.styles)))) for part in block.segments]
        marker = block.marker.replace("-", "•", 1)
        hang = metrics.width(marker, SIZE["sans"])
        rows = fill(segments, inner - hang, _sans)
        placed = [(hang, row) for row in rows]
        if marker:
            placed[0] = (0, [Segment(marker), *rows[0]])
        parts.append(_Lines(block.kind, "sans", placed))
    return parts or [_Lines("paragraph", "sans", [(0, [])])]


def _assistant(look: Look, clip: Clip, message: Message, t: float, y: float, width: float) -> _Laid:
    """Thinking dots for `think` seconds, then the reply, streamed a word at a time."""
    surface, code = look.assistant, look.code
    parts = _parts(reply(message), _span(surface, width), code)
    gaps = [0 if part.kind == before.kind == "item" else PARAGRAPH for before, part in zip(parts, parts[1:])]
    inset = 2 * code.pad[1]  # around a code block's rows
    height = sum(len(part.rows) * LINE[part.font] + (inset if part.font == "mono" else 0) for part in parts) + sum(gaps)
    widest = max(
        indent + _width(row, part.font) + (2 * code.pad[0] if part.font == "mono" else 0)
        for part in parts
        for indent, row in part.rows
    )
    box = _box(surface, width, widest, y, height)
    x, cursor = box.x + surface.pad[0], box.y + surface.pad[1]
    start = round(t + message.think, 3)
    boxes = [box] if surface.fill else []
    rows: list[Row] = []
    for part, gap in zip(parts, [0, *gaps]):
        cursor += gap
        left, colour, cover = x, surface.text, surface.fill or "bg"
        if part.font == "mono":
            boxes.append(
                Box(
                    x,
                    cursor,
                    box.width - 2 * surface.pad[0],
                    len(part.rows) * LINE["mono"] + inset,
                    code.fill,
                    code.stroke,
                    code.radius,
                )
            )
            left, colour, cover = x + code.pad[0], code.text, code.fill or cover
            cursor += code.pad[1]
        for indent, segments in part.rows:
            rows.append(Row(cursor, part.font, _texts(segments, left + indent, part.font, colour), cover))
            cursor += LINE[part.font]
        cursor += code.pad[1] if part.font == "mono" else 0
    clock, streamed, seen = start, [], []
    for row in rows:
        row, end = _stream(row, clock, clip.stream_speed)
        streamed.append(row)
        seen.append((clock, row.y + row.height))
        clock = end
    bottom = box.y + box.height
    seen.append((clock, bottom))
    dots = [Dot(PAD_X + 5, rows[0].y + rows[0].height / 2, 4, look.mark)] if look.mark else []
    blocks = [Block(start, boxes, dots, streamed)]
    if message.think > 0:
        blocks.insert(0, _thinking(look, width, t, start, y))
        seen.insert(0, (t, blocks[0].dots[0].y + DOT))
    return _Laid(blocks, seen, clock, bottom)


def _tool(look: Look, clip: Clip, message: Message, t: float, y: float, width: float) -> _Laid:
    """A card with the tool's name and command and a running dot. After `run` seconds its output lands,
    and the dot turns into a check, or a cross if it failed."""
    surface = look.tool
    columns = max(int(_span(surface, width) // MONO), 3)
    header = [Segment(message.name or "", ("bold", "blue"))]
    if message.cmd is not None:
        header += [Segment(" "), Segment(message.cmd, ("dim",))]
    heads = wrap(header, columns - 2)  # room for the dot
    outs = [row for line in output(message) for row in wrap(parse(line), columns)]
    content = max([len(plain(row)) + 2 for row in heads] + [len(plain(row)) for row in outs]) * MONO
    pad_x, pad_y = surface.pad
    below = 1 + 2 * pad_y + len(outs) * LINE["mono"] if outs else 0
    box = _box(surface, width, content, y, len(heads) * LINE["mono"] + below)
    x, top, cover = box.x + pad_x, box.y + pad_y, surface.fill or "bg"
    rows = [
        Row(top + index * LINE["mono"], "mono", _texts(row, x, "mono", surface.text), cover)
        for index, row in enumerate(heads)
    ]
    boxes = [box]
    done = round(t + message.run, 3)
    mark = box.x + box.width - pad_x - MONO
    error = message.status == "error"
    finished = [Row(top, "mono", [Text(mark, MONO, "✗" if error else "✓", "mono", "red" if error else "green")], cover)]
    if outs:
        divider = top + len(heads) * LINE["mono"] + pad_y
        boxes.append(Box(box.x, divider, box.width, 1, surface.stroke or surface.text))
        finished += [
            Row(divider + 1 + pad_y + index * LINE["mono"], "mono", _texts(row, x, "mono", surface.text), cover)
            for index, row in enumerate(outs)
        ]
    blocks = [Block(t, boxes, rows=rows)]
    if message.run > 0:
        blocks.append(Block(t, dots=[Dot(mark + MONO / 2, top + LINE["mono"] / 2, 4, "yellow", "blink")], until=done))
    blocks.append(Block(done, rows=finished))
    bottom = box.y + box.height
    return _Laid(blocks, [(t, bottom)], done, bottom)


_LAYOUTS = {"user": _user, "assistant": _assistant, "tool": _tool}


def _composer(clip: Clip, sent: list[tuple[float, float, str]], width: float, y: float) -> tuple[list[Block], float]:
    """The box at the bottom of a chat app, from y down, and how tall it is.

    Each of `sent`'s (start, sent at, text) is typed into it a character at a time from its start,
    and cleared when it's sent.
    """
    field_y = y + 1 + PAD_Y / 2
    x, button = PAD_X + 16, width - PAD_X - 6 - BUTTON  # the text, and the send button's centre
    span = button - BUTTON - 8 - x
    typed = [[row for line in text.split("\n") for row in fill([Segment(line)], span, _sans)] for *_, text in sent]
    height = max([1, *map(len, typed)]) * LINE["sans"] + 16
    field = Box(PAD_X, field_y, width - 2 * PAD_X, height, "bg", "line", min(height / 2, 18))
    top, middle = field_y + 8, field_y + height - 6 - BUTTON  # the first row's top, and the button's middle
    hint = Text(x, metrics.width(PLACEHOLDER, SIZE["sans"]), PLACEHOLDER, "sans", "fg", ("dim",))
    across = metrics.width("↑", SIZE["sans"], bold=True)
    arrow = Text(button - across / 2, across, "↑", "sans", "bg", ("bold",))
    rows = [Row(top, "sans", [hint], "bg"), Row(middle - LINE["sans"] / 2, "sans", [arrow], "blue")]
    blocks = [Block(0, [Box(0, y, width, 1, "line"), field], [Dot(button, middle, BUTTON, "blue")], rows)]
    for (start, until, text), lines in zip(sent, typed):
        speed = sum(len(plain(line)) for line in lines) / _typing(clip, text)
        clock, streamed = round(start + DEFAULT_TYPING_DELAY, 3), []
        for index, line in enumerate(lines):
            row = Row(top + index * LINE["sans"], "sans", _texts(line, x, "sans", "fg"), "bg")
            row, clock = _stream(row, clock, speed, _CHARACTER)
            streamed.append(row)
        hide = Box(x - 4, field_y + 2, span + 8, height - 4, "bg")
        blocks.append(Block(start, [hide], rows=streamed, until=until))
    return blocks, field_y + height + 12 - y


def _scroll(seen: list[tuple[float, float]], top: float, view: float) -> list[tuple[float, float]]:
    """(time, pixels scrolled) each time something comes into view below the bottom of the view."""
    stops: list[tuple[float, float]] = []
    offset = 0.0
    for at, bottom in sorted(seen):
        if bottom > top + offset + view:
            offset = bottom - top - view
            stops = [*stops[:-1]] if stops and stops[-1][0] == at else stops
            stops.append((at, offset))
    return stops


def build(clip: Clip) -> Thread:
    """A chat clip laid out in its style, with times in seconds. Raises MissingCapture."""
    look = LOOKS[clip.style]
    width = round(clip.cols * COLUMN + 2 * PAD_X)
    t, y = START, PAD_Y
    blocks: list[Block] = []
    seen: list[tuple[float, float]] = []
    sent: list[tuple[float, float, str]] = []  # what's typed into the composer: (start, sent at, text)
    for message in clip.messages:
        laid = _LAYOUTS[message.role](look, clip, message, t, y, width)
        if message.role == "user" and look.composer:
            sent.append((t, laid.end, (message.text or "").strip()))
        blocks += laid.blocks
        seen += laid.seen
        t, y = round(laid.end + message.pause, 3), laid.bottom + look.gap
    view = clip.rows * LINE["sans"] if clip.rows else y - look.gap - PAD_Y
    composer, below = _composer(clip, sent, width, view + 2 * PAD_Y) if look.composer else ([], 0)
    return Thread(
        duration=clip.duration or round(t + clip.hold, 2),
        plays=clip.plays,
        width=width,
        height=view + 2 * PAD_Y + below,
        top=PAD_Y,
        view=view,
        blocks=blocks,
        composer=composer,
        scroll=_scroll(seen, PAD_Y, view),
    )
