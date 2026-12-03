"""Load and validate clip spec files (TOML)."""

import re
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from zoetty import themes
from zoetty.markup import COLOURS, MarkupError, parse

DEFAULT_PROMPT = "[dim]$[/] "

THEME = themes.DEFAULT
assert set(THEME) == {"bg", "fg", "bar", *COLOURS}

FORMATS = (".svg", ".html")
_HEX = re.compile(r"#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?")


class ClipError(Exception):
    """A spec file that can't be used, with every problem found in it."""

    def __init__(self, path: Path, problems: list[str]) -> None:
        self.path = path
        self.problems = problems
        super().__init__(f"{path}: " + "; ".join(problems))


@dataclass(frozen=True)
class Record:
    """How `zoetty record` runs a clip's commands."""

    cwd: Path
    setup: list[str] = field(default_factory=list)
    env: dict[str, str] = field(default_factory=dict)
    timeout: float = 60


@dataclass(frozen=True)
class Run:
    """A command typed at the prompt, and what it printed."""

    cmd: str
    exec: str | None = None
    output: Path | None = None
    lines: list[str] | None = None
    input: str | None = None
    record: bool = True
    prompt: str | None = None
    think: float = 0.5
    pause: float = 0.9
    line_gap: float | None = None

    @property
    def command(self) -> str:
        """What `record` actually runs."""
        return self.exec or self.cmd

    @property
    def recordable(self) -> bool:
        return self.output is not None and self.record


@dataclass(frozen=True)
class Step:
    """Lines that appear together at a set time, for clips that aren't command sessions."""

    at: float
    lines: list[str]
    caret: bool = False


Role = Literal["user", "assistant", "tool"]
Style = Literal["terminal", "panel", "bubbles"]


@dataclass(frozen=True)
class Message:
    """One turn of a chat clip: what the user typed, the assistant replied, or a tool printed."""

    role: Role
    text: str | None = None
    output: Path | None = None
    lines: list[str] | None = None
    exec: str | None = None
    name: str | None = None
    cmd: str | None = None
    input: str | None = None
    record: bool = True
    status: Literal["ok", "error"] = "ok"
    expect: list[str] = field(default_factory=list)
    think: float = 1.0
    run: float = 0.8
    pause: float = 0.6

    @property
    def command(self) -> str | None:
        """What `record` runs: an assistant's exec, or a tool's exec or cmd."""
        return self.exec or self.cmd

    @property
    def recordable(self) -> bool:
        return self.output is not None and self.record


@dataclass(frozen=True)
class Clip:
    path: Path
    label: str
    out: list[Path]
    record: Record
    theme: dict[str, str]
    title: str = ""
    cols: int = 80
    rows: int | None = None
    prompt: str = DEFAULT_PROMPT
    final_prompt: str | None = None
    typing_speed: float = 28
    line_gap: float = 0.07
    hold: float = 4.0
    duration: float | None = None
    chrome: bool = True
    loop: bool | int = True
    pause_on_hover: bool = False
    runs: list[Run] = field(default_factory=list)
    steps: list[Step] = field(default_factory=list)
    messages: list[Message] = field(default_factory=list)
    style: Style = "terminal"
    stream_speed: float = 90

    @property
    def plays(self) -> int | None:
        """How many times the clip plays before it stops, or None to loop for ever."""
        if self.loop is True:
            return None
        return 1 if self.loop is False else self.loop


# Each key's type and check. `number` allows ints and floats, never bools. A tuple lists the values allowed.
_Kind = str | tuple[str, ...]
_TOP = {
    "title": "str",
    "label": "str",
    "cols": "positive int",
    "rows": "positive int",
    "out": "list of str",
    "prompt": "markup",
    "final_prompt": "markup",
    "typing_speed": "positive number",
    "line_gap": "number",
    "hold": "number",
    "duration": "positive number",
    "chrome": "bool",
    "loop": "loop",
    "pause_on_hover": "bool",
    "record": "table",
    "theme": "theme",
    "run": "list of tables",
    "step": "list of tables",
    "message": "list of tables",
    "style": ("terminal", "panel", "bubbles"),
    "stream_speed": "positive number",
}
_RECORD = {"cwd": "str", "setup": "list of str", "env": "table of str", "timeout": "positive number"}
_RUN = {
    "cmd": "str",
    "exec": "str",
    "output": "str",
    "lines": "list of markup",
    "input": "str",
    "record": "bool",
    "prompt": "markup",
    "think": "number",
    "pause": "number",
    "line_gap": "number",
}
_STEP = {"at": "number", "lines": "list of markup", "caret": "bool"}
_MESSAGE: dict[str, _Kind] = {"role": ("user", "assistant", "tool"), "pause": "number"}
# The keys each role allows, and the ones it needs.
_ROLES: dict[str, dict[str, _Kind]] = {
    "user": _MESSAGE | {"text": "str"},
    "assistant": _MESSAGE | {"text": "str", "output": "str", "exec": "str", "expect": "list of str", "think": "number"},
    "tool": _MESSAGE
    | {
        "name": "str",
        "cmd": "str",
        "output": "str",
        "lines": "list of markup",
        "exec": "str",
        "input": "str",
        "record": "bool",
        "status": ("ok", "error"),
        "expect": "list of str",
        "run": "number",
    },
}
_REQUIRED = {"user": ["text"], "assistant": [], "tool": ["name"]}


def _number(value: Any) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def _problem(kind: _Kind, value: Any) -> str | None:
    """Why a value isn't of a kind, or None if it is."""
    match kind:
        case tuple():
            return None if value in kind else f"should be one of {', '.join(kind)}, got {value!r}"
        case "str":
            ok = isinstance(value, str)
        case "bool":
            ok = isinstance(value, bool)
        case "positive int":
            ok = isinstance(value, int) and not isinstance(value, bool) and value > 0
        case "number":
            ok = _number(value) and value >= 0
            kind = "number, 0 or more"
        case "loop":
            if isinstance(value, bool) or (isinstance(value, int) and value > 0):
                return None
            return f"should be true, false or a number of plays (1 or more), got {value!r}"
        case "positive number":
            ok = _number(value) and value > 0
        case "theme":
            ok = isinstance(value, str | dict)
            kind = "preset name or a table"
        case "table":
            ok = isinstance(value, dict)
        case "table of str":
            ok = isinstance(value, dict) and all(isinstance(item, str) for item in value.values())
        case "list of tables":
            ok = isinstance(value, list) and all(isinstance(item, dict) for item in value)
        case "markup" | "list of markup" | "list of str":
            items = [value] if kind == "markup" else value
            ok = (kind == "markup" or isinstance(value, list)) and all(isinstance(item, str) for item in items)
            if ok and kind != "list of str":
                for item in items:
                    try:
                        parse(item)
                    except MarkupError as error:
                        return str(error)
        case _:  # pragma: no cover
            raise AssertionError(kind)
    return None if ok else f"should be a {kind}, got {value!r}"


def _check(table: dict[str, Any], keys: Mapping[str, _Kind], where: str, problems: list[str]) -> None:
    for key, value in table.items():
        if key not in keys:
            problems.append(f"{where}unknown key {key!r}")
        elif problem := _problem(keys[key], value):
            problems.append(f"{where}{key} {problem}")


def load(path: Path) -> Clip:
    """Read a spec file. Raises ClipError listing every problem in it."""
    try:
        data = tomllib.loads(path.read_text())
    except OSError as error:
        raise ClipError(path, [f"can't read it: {error.strerror}"]) from None
    except tomllib.TOMLDecodeError as error:
        raise ClipError(path, [f"isn't valid TOML: {error}"]) from None

    problems: list[str] = []
    _check(data, _TOP, "", problems)
    if "label" not in data:
        problems.append("label is required: it's the alt text people without the animation get")
    record = data.get("record", {}) if isinstance(data.get("record"), dict) else {}
    _check(record, _RECORD, "record.", problems)
    theme = data.get("theme", {})
    where = "theme"
    if isinstance(theme, str):
        theme = {"name": theme}
    elif isinstance(theme, dict):
        theme, where = dict(theme), "theme.name"
    else:
        theme = {}
    preset = THEME
    if "name" in theme:
        name = theme.pop("name")
        if name in themes.PRESETS:
            preset = themes.PRESETS[name]
        else:
            problems.append(f"{where} should be one of {', '.join(themes.PRESETS)}, got {name!r}")
    for key, value in theme.items():
        if key not in THEME:
            problems.append(f"theme.{key} isn't a theme colour: use {', '.join(THEME)}")
        elif not isinstance(value, str) or not _HEX.fullmatch(value):
            problems.append(f"theme.{key} should be a colour like '#282c34', got {value!r}")

    runs, steps, messages = (
        data.get(key, []) if _problem("list of tables", data.get(key, [])) is None else []
        for key in ("run", "step", "message")
    )
    if [bool(runs), bool(steps), bool(messages)].count(True) != 1:
        problems.append("give [[run]], [[step]] or [[message]] entries: one or more, all of one kind")
    if "style" in data and not messages:
        problems.append("style only applies to [[message]] clips")
    for number, run in enumerate(runs, 1):
        where = f"run {number}: "
        _check(run, _RUN, where, problems)
        if "cmd" not in run:
            problems.append(f"{where}cmd is required")
        if "output" in run and "lines" in run:
            problems.append(f"{where}give output or lines, not both")
    for number, step in enumerate(steps, 1):
        where = f"step {number}: "
        _check(step, _STEP, where, problems)
        for key in ("at", "lines"):
            if key not in step:
                problems.append(f"{where}{key} is required")
    for number, message in enumerate(messages, 1):
        where = f"message {number}: "
        if "role" not in message:
            problems.append(f"{where}role is required: user, assistant or tool")
            continue
        if problem := _problem(_MESSAGE["role"], message["role"]):
            problems.append(f"{where}role {problem}")
            continue
        role = message["role"]
        _check(message, _ROLES[role], where, problems)
        problems.extend(f"{where}{key} is required" for key in _REQUIRED[role] if key not in message)
        if role == "assistant" and ("text" in message) == ("output" in message):
            problems.append(f"{where}give text or output, not both")
        if role == "assistant" and ("exec" in message) != ("output" in message):
            problems.append(f"{where}give exec with output: record runs it and saves its reply there")
        if role == "tool" and "output" in message and "lines" in message:
            problems.append(f"{where}give output or lines, not both")
        if role == "tool" and "output" in message and not ("cmd" in message or "exec" in message):
            problems.append(f"{where}output needs cmd or exec, the command record runs")

    out = data.get("out", [f"{path.stem}.svg"])
    if not _problem("list of str", out):
        for name in out:
            if Path(name).suffix not in FORMATS:
                problems.append(f"out: {name!r} should end in .svg or .html")
    if problems:
        raise ClipError(path, problems)

    folder = path.parent
    return Clip(
        path=path,
        label=data["label"],
        out=[folder / name for name in out],
        record=Record(
            cwd=folder / record.get("cwd", "."),
            setup=record.get("setup", []),
            env=record.get("env", {}),
            timeout=record.get("timeout", 60),
        ),
        theme=preset | theme,
        title=data.get("title", ""),
        cols=data.get("cols", 80),
        rows=data.get("rows"),
        prompt=data.get("prompt", DEFAULT_PROMPT),
        final_prompt=data.get("final_prompt"),
        typing_speed=data.get("typing_speed", 28),
        line_gap=data.get("line_gap", 0.07),
        hold=data.get("hold", 4.0),
        duration=data.get("duration"),
        chrome=data.get("chrome", True),
        loop=data.get("loop", True),
        pause_on_hover=data.get("pause_on_hover", False),
        runs=[
            Run(
                cmd=run["cmd"],
                exec=run.get("exec"),
                output=folder / run["output"] if "output" in run else None,
                lines=run.get("lines"),
                input=run.get("input"),
                record=run.get("record", True),
                prompt=run.get("prompt"),
                think=run.get("think", 0.5),
                pause=run.get("pause", 0.9),
                line_gap=run.get("line_gap"),
            )
            for run in runs
        ],
        steps=[Step(at=step["at"], lines=step["lines"], caret=step.get("caret", False)) for step in steps],
        messages=[
            Message(**message | ({"output": folder / message["output"]} if "output" in message else {}))
            for message in messages
        ],
        style=data.get("style", "terminal"),
        stream_speed=data.get("stream_speed", 90),
    )
