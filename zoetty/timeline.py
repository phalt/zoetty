"""Turn a clip into timed lines: what appears on screen, and when."""

import re
from collections.abc import Callable
from dataclasses import dataclass
from itertools import dropwhile, groupby
from operator import itemgetter
from pathlib import Path

from zoetty import ansi, markdown
from zoetty.clip import Clip, Message, Run
from zoetty.markup import DEFAULT_TYPING_DELAY, Segment, escape, parse, plain

START = 0.4
FADE = 0.6
MIN_TYPING, MAX_TYPING = 0.4, 2.2
RULE = "─"
PROMPT = Segment("> ", ("bold",))
SIDE = "│ "  # a prompt box's left side, and backwards its right
BULLET = "● "
RESULT = Segment("  ⎿ ", ("dim",))

# How wide a character is, given its styles.
Measure = Callable[[str, tuple[str, ...]], float]
# (time, segments, has caret): a line before `_lines` works out when its caret ends.
_Step = tuple[float, list[Segment], bool]


class MissingCapture(Exception):
    """A run's output file hasn't been recorded yet."""

    def __init__(self, path: Path) -> None:
        self.path = path
        super().__init__(f"{path} doesn't exist yet: run `zoetty record` first")


@dataclass(frozen=True)
class Line:
    """One line of the screen: shown from `at`, with a caret until `caret_until` if set."""

    at: float
    segments: list[Segment]
    caret_until: float | None = None

    @property
    def columns(self) -> int:
        return sum(len(segment.text) for segment in self.segments)

    @property
    def caret_after(self) -> int | None:
        """The segment the caret follows: the last typed one, which may be empty to mark the spot.

        None puts it at the end of the line.
        """
        typed = [index for index, segment in enumerate(self.segments) if segment.typing is not None]
        return typed[-1] if typed else None

    def followed(self, index: int) -> bool:
        """Whether text follows segment `index`, which typing it mustn't hide or push along."""
        return any(segment.text.strip() for segment in self.segments[index + 1 :])


@dataclass(frozen=True, kw_only=True)
class Playback:
    """How long a clip runs and how often it plays: the timing every renderer's animations share."""

    duration: float
    plays: int | None = None  # None loops for ever

    @property
    def iterations(self) -> str:
        """CSS for how often the clip's animations play. Clips that stop hold their last frame."""
        return "infinite" if self.plays is None else f"{self.plays};animation-fill-mode:forwards"

    def fading(self, name: str) -> str:
        """Inline style for the fade-out, which runs before each replay but never after the last play."""
        if self.plays is None:
            return f"animation-name:{name}-fade"
        return f"animation-name:{name}-fade;animation-iteration-count:{self.plays - 1};animation-fill-mode:none"

    @property
    def fade(self) -> float:
        """When the screen starts fading out before the loop restarts."""
        return max(self.duration - FADE, 0)

    def fades(self, name: str) -> str:
        """Keyframes for the fade-out."""
        return (
            f"@keyframes {name}-fade{{0%{{opacity:1}}{percent(self.fade, self.duration)}"
            f"{{opacity:1;animation-timing-function:ease}}100%{{opacity:0}}}}"
        )

    def shown(self, animation: str, at: float, until: float | None = None) -> str:
        """Keyframes that show something from `at`, and hide it again from `until` if set."""
        on = f"@keyframes {animation}{{0%{{opacity:0}}{percent(at, self.duration)}"
        if until is None:
            return on + ",100%{opacity:1}}"
        return on + f"{{opacity:1}}{percent(until, self.duration)},100%{{opacity:0}}}}"


@dataclass(frozen=True, kw_only=True)
class Timeline(Playback):
    lines: list[Line]
    rows: int

    def caret(self, name: str, index: int, until: float) -> str:
        """Keyframes showing line `index`'s caret until `until`. A clip that stops keeps its final caret."""
        kept = until >= self.duration and self.plays is not None
        return self.shown(f"{name}-k{index}", self.lines[index].at, None if kept else until)

    def scroll(self) -> list[tuple[float, int]]:
        """(time, rows scrolled) each time a line lands below the lowest one shown so far."""
        stops: list[tuple[float, int]] = []
        lowest = self.rows - 1
        for at, index in sorted((line.at, index) for index, line in enumerate(self.lines)):
            if index > lowest:
                lowest = index
                stops.append((at, index - self.rows + 1))
        return stops


def percent(seconds: float, total: float) -> str:
    """A time as a keyframe percentage of the loop."""
    return f"{min(seconds / total * 100, 100):.3f}%"


def name(path: Path) -> str:
    """A CSS-safe name for a clip, from its output file, used to prefix its keyframes and classes."""
    return "zt-" + re.sub(r"[^a-zA-Z0-9]+", "-", path.stem).strip("-").lower()


def wrap(segments: list[Segment], cols: int) -> list[list[Segment]]:
    """Split a line into rows of at most `cols` characters, the way a terminal wraps output."""
    cols = max(cols, 1)
    rows: list[list[Segment]] = [[]]
    used = 0
    for segment in segments:
        text = segment.text
        while text:
            if used == cols:
                rows.append([])
                used = 0
            piece, text = text[: cols - used], text[cols - used :]
            rows[-1].append(Segment(piece, segment.styles, segment.typing, segment.delay))
            used += len(piece)
    return rows


def _fits(chars: list[tuple[str, tuple[str, ...]]], width: float, measure: Measure) -> int:
    """How many of the characters fit in `width`: at least one, so a row always moves on."""
    used = 0.0
    for index, (char, styles) in enumerate(chars):
        used += measure(char, styles)
        if used > width:
            return max(index, 1)
    return len(chars)


def fill(segments: list[Segment], width: float, measure: Measure = lambda char, styles: 1) -> list[list[Segment]]:
    """Word-wrap a line into rows at most `width` wide, breaking a word only if it's wider than a row.

    Width is in characters, unless `measure` gives each character (and its styles) a width.
    """
    chars = [(char, segment.styles) for segment in segments for char in segment.text]
    rows = []
    while (fits := _fits(chars, width, measure)) < len(chars):
        cut = max((index for index, (char, _) in enumerate(chars[: fits + 1]) if char == " "), default=0) or fits
        rows.append(chars[:cut])
        chars = list(dropwhile(lambda styled: styled[0] == " ", chars[cut:]))
    rows.append(chars)
    return [
        [Segment("".join(char for char, _ in run), styles) for styles, run in groupby(row, key=itemgetter(1))]
        for row in rows
    ]


def _width(segments: list[Segment]) -> int:
    return sum(len(segment.text) for segment in segments)


def _hang(rows: list[list[Segment]], first: Segment) -> list[list[Segment]]:
    """Rows with `first` before the first and as many spaces before the rest."""
    rest = Segment(" " * len(first.text))
    return [[first if index == 0 else rest, *row] for index, row in enumerate(rows)]


def _read(path: Path) -> str:
    if not path.exists():
        raise MissingCapture(path)
    return path.read_text(errors="replace")


def output(source: Run | Message) -> list[str]:
    """Markup lines of what a run or tool printed: its capture, converted, or its hand-written lines."""
    return ansi.to_markup(_read(source.output)) if source.output is not None else source.lines or []


def _from_runs(clip: Clip) -> tuple[list[Line], float]:
    steps: list[_Step] = []
    t = START
    for run in clip.runs:
        typing = min(max(len(run.cmd) / clip.typing_speed, MIN_TYPING), MAX_TYPING)
        prompt = clip.prompt if run.prompt is None else run.prompt
        steps.append((t, parse(f"{prompt}[type {typing:.2f}]{escape(run.cmd)}[/]"), True))
        t += 0.15 + typing + run.think
        gap = clip.line_gap if run.line_gap is None else run.line_gap
        for line in output(run):
            for row in wrap(parse(line), clip.cols):
                steps.append((round(t, 3), row, False))
                t += gap
        t += run.pause
    final = clip.prompt if clip.final_prompt is None else clip.final_prompt
    steps.append((round(t, 3), parse(final), True))
    duration = clip.duration or round(t + clip.hold, 2)
    return _lines(steps, duration), duration


def _from_steps(clip: Clip) -> tuple[list[Line], float]:
    ordered = sorted(clip.steps, key=lambda step: step.at)
    duration = clip.duration or round(ordered[-1].at + clip.hold, 2)
    steps = []
    for step in ordered:
        for index, line in enumerate(step.lines):
            steps.append((step.at, parse(line), step.caret and index == len(step.lines) - 1))
    return _lines(steps, duration), duration


def _edge(clip: Clip, left: str, right: str) -> list[Segment]:
    """A prompt box's top or bottom edge."""
    return [Segment(left + RULE * (clip.cols - 2) + right, ("dim",))]


def _boxed(clip: Clip, row: list[Segment]) -> list[Segment]:
    """A row inside a prompt box, between its sides."""
    pad = " " * max(clip.cols - 4 - _width(row), 0)
    return [Segment(SIDE, ("dim",)), *row, Segment(pad + SIDE[::-1], ("dim",))]


def _terminal(segment: Segment, *styles: str) -> Segment:
    """A markdown segment's styles as terminal styles: inline code is cyan."""
    styles = (*styles, *("cyan" if style == "code" else style for style in segment.styles))
    return Segment(segment.text, tuple(dict.fromkeys(styles)))


def _rows(blocks: list[markdown.Block], width: int) -> list[list[Segment]]:
    """A reply's rows: blocks with a blank row between them, list items together, code blocks indented."""
    rows: list[list[Segment]] = []
    for index, block in enumerate(blocks):
        if index and not block.kind == blocks[index - 1].kind == "item":
            rows.append([])
        if block.kind == "code":
            code = [row for line in plain(block.segments).split("\n") for row in wrap([Segment(line)], width - 2)]
            rows += _hang(code, Segment("  "))
        elif block.kind == "item":
            text = [_terminal(segment) for segment in block.segments]
            rows += _hang(fill(text, width - len(block.marker)), Segment(block.marker))
        else:
            bold = ("bold",) if block.kind == "heading" else ()
            rows += fill([_terminal(segment, *bold) for segment in block.segments], width)
    return rows


def _user(clip: Clip, message: Message, t: float) -> tuple[list[_Step], float]:
    """A prompt box the message is typed into, row by row, like a command."""
    text = (message.text or "").strip()
    rows = [row for line in text.split("\n") for row in fill([Segment(line)], max(clip.cols - 6, 1))]
    typing = min(max(len(text) / clip.typing_speed, MIN_TYPING), MAX_TYPING)
    per_character = typing / max(sum(map(_width, rows)), 1)
    steps: list[_Step] = [(t, _edge(clip, "╭", "╮"), False)]
    clock = t
    for index, (prompt, *row) in enumerate(_hang(rows, PROMPT)):
        seconds = round(_width(row) * per_character, 3)
        delay = DEFAULT_TYPING_DELAY if index == 0 else 0
        typed = [Segment(segment.text, segment.styles, seconds, delay) for segment in row]
        steps.append((round(clock, 3), _boxed(clip, [prompt, *typed]), bool(row)))
        clock += delay + seconds
    steps.append((t, _edge(clip, "╰", "╯"), False))
    return steps, clock


def _assistant(clip: Clip, message: Message, t: float) -> tuple[list[_Step], float]:
    """The reply after `think` seconds, typed a character at a time as fast as it streams."""
    rows = _rows(reply(message), clip.cols - 2) or [[]]
    clock = t + message.think
    steps: list[_Step] = []
    for bullet, *row in _hang(rows, Segment(BULLET, ("magenta",))):
        typed = [Segment(part.text, part.styles, round(len(part.text) / clip.stream_speed, 3), 0) for part in row]
        steps.append((round(clock, 3), [bullet, *typed], False))
        clock += _width(row) / clip.stream_speed
    return steps, clock


def _tool(clip: Clip, message: Message, t: float) -> tuple[list[_Step], float]:
    """The tool's name and command, then its output after `run` seconds, a line at a time."""
    header = [Segment(message.name or "", ("bold",))]
    if message.cmd is not None:
        header.append(Segment(f"({message.cmd})", ("dim",)))
    bullet = Segment(BULLET, ("red" if message.status == "error" else "green",))
    steps: list[_Step] = [(t, row, False) for row in _hang(wrap(header, clip.cols - 2), bullet)]
    clock = t + message.run
    rows = [row for line in output(message) for row in wrap(parse(line), clip.cols - 4)]
    for row in _hang(rows, RESULT):
        steps.append((round(clock, 3), row, False))
        clock += clip.line_gap
    return steps, clock


_LAYOUTS = {"user": _user, "assistant": _assistant, "tool": _tool}


def reply(message: Message) -> list[markdown.Block]:
    """An assistant's reply as markdown blocks, from its text or its capture. Raises MissingCapture."""
    return markdown.parse(_read(message.output) if message.output is not None else message.text or "")


def missing(message: Message) -> list[str]:
    """The phrases in a message's `expect` that it doesn't show, ignoring markdown and colours.

    Raises MissingCapture.
    """
    if message.role == "assistant":
        shown = "\n".join(plain(block.segments) for block in reply(message))
    else:
        shown = "\n".join(plain(parse(line)) for line in output(message))
    return [phrase for phrase in message.expect if phrase not in shown]


def _from_messages(clip: Clip) -> tuple[list[Line], float]:
    """A terminal coding agent: messages one after another, a blank row between them, ending on an empty prompt.

    An assistant thinks with the caret on that blank row.
    """
    steps: list[_Step] = []
    t = START
    for index, message in enumerate(clip.messages):
        if index:
            steps.append((t, [], message.role == "assistant" and message.think > 0))
        laid_out, t = _LAYOUTS[message.role](clip, message, t)
        steps += laid_out
        t = round(t + message.pause, 3)
    empty = _boxed(clip, [PROMPT, Segment("", typing=0, delay=0)])  # an empty typed run marks the caret's spot
    steps += [(t, [], False), (t, _edge(clip, "╭", "╮"), False), (t, empty, True), (t, _edge(clip, "╰", "╯"), False)]
    duration = clip.duration or round(t + clip.hold, 2)
    return _lines(steps, duration), duration


def _lines(steps: list[_Step], duration: float) -> list[Line]:
    """Lines from (time, segments, has caret) steps. A caret lasts until the next line appears."""
    lines = []
    for index, (at, segments, caret) in enumerate(steps):
        later = [time for time, _, _ in steps[index + 1 :] if time > at]
        until = (later[0] if later else duration) if caret else None
        lines.append(Line(at, segments, until))
    return lines


def build(clip: Clip) -> Timeline:
    """Everything shown in the clip, with times in seconds. Raises MissingCapture."""
    layout = _from_runs if clip.runs else _from_steps if clip.steps else _from_messages
    lines, duration = layout(clip)
    return Timeline(lines=lines, duration=duration, rows=clip.rows or len(lines), plays=clip.plays)
