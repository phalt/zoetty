import tomllib
from pathlib import Path

import pytest

from zoetty.clip import DEFAULT_PROMPT, ClipError, load
from zoetty.themes import DEFAULT as THEME
from zoetty.themes import PRESETS

MINIMAL = """
label = "A clip"

[[run]]
cmd = "ls"
"""


def problems(path: Path) -> list[str]:
    with pytest.raises(ClipError) as error:
        load(path)
    assert str(path) in str(error.value)
    return error.value.problems


def test_minimal_spec_gets_defaults(spec, tmp_path):
    clip = load(spec(MINIMAL))
    assert clip.label == "A clip"
    assert clip.out == [tmp_path / "clip.svg"]
    assert (clip.cols, clip.rows, clip.title, clip.chrome) == (80, None, "", True)
    assert clip.loop is True and clip.pause_on_hover is False
    assert clip.prompt == DEFAULT_PROMPT and clip.final_prompt is None
    assert clip.theme == THEME
    assert clip.record.cwd == tmp_path and clip.record.setup == [] and clip.record.env == {}
    assert clip.record.timeout == 60
    [run] = clip.runs
    assert run.command == "ls" and not run.recordable and run.lines is None


def test_every_key(spec, tmp_path):
    clip = load(
        spec(
            """
            title = "~/x"
            label = "Everything"
            cols = 72
            rows = 10
            out = ["a.svg", "web/a.html"]
            prompt = "[bold]>[/] "
            final_prompt = "> "
            typing_speed = 40
            line_gap = 0.1
            hold = 2
            duration = 30
            chrome = false
            loop = 2
            pause_on_hover = true

            [record]
            cwd = "work"
            setup = ["rm -rf out"]
            env = { NAME = "Paul" }
            timeout = 5

            [theme]
            bg = "#282c34"
            red = "#e06"

            [[run]]
            cmd = "tool go"
            exec = ".venv/bin/tool go"
            output = "captures/go.ansi"
            input = "y\\n"
            prompt = ">>> "
            think = 0
            pause = 1.5
            line_gap = 0.2

            [[run]]
            cmd = "tool stop"
            output = "captures/stop.ansi"
            record = false

            [[run]]
            cmd = "echo hi"
            lines = ["[green]hi[/]"]
            """
        )
    )
    assert clip.out == [tmp_path / "a.svg", tmp_path / "web/a.html"]
    assert (clip.cols, clip.rows, clip.typing_speed, clip.line_gap, clip.hold, clip.duration) == (
        72,
        10,
        40,
        0.1,
        2,
        30,
    )
    assert clip.loop == 2 and clip.plays == 2 and clip.pause_on_hover is True
    assert clip.chrome is False and clip.final_prompt == "> " and clip.title == "~/x"
    assert clip.record.cwd == tmp_path / "work" and clip.record.env == {"NAME": "Paul"} and clip.record.timeout == 5
    assert clip.theme["bg"] == "#282c34" and clip.theme["red"] == "#e06" and clip.theme["fg"] == THEME["fg"]
    go, stop, echo = clip.runs
    assert go.command == ".venv/bin/tool go" and go.output == tmp_path / "captures/go.ansi" and go.recordable
    assert (go.input, go.prompt, go.think, go.pause, go.line_gap) == ("y\n", ">>> ", 0, 1.5, 0.2)
    assert not stop.recordable
    assert echo.lines == ["[green]hi[/]"] and not echo.recordable


def test_steps(spec):
    clip = load(
        spec(
            """
            label = "Steps"
            [[step]]
            at = 0.5
            lines = ["one", "two"]
            caret = true
            [[step]]
            at = 2
            lines = ["three"]
            """
        )
    )
    assert [(step.at, step.lines, step.caret) for step in clip.steps] == [
        (0.5, ["one", "two"], True),
        (2, ["three"], False),
    ]
    assert clip.runs == []


def test_unreadable_and_invalid_files(tmp_path):
    assert problems(tmp_path / "missing.toml") == ["can't read it: No such file or directory"]
    bad = tmp_path / "bad.toml"
    bad.write_text("label = ")
    assert problems(bad)[0].startswith("isn't valid TOML")


def test_every_problem_is_reported_at_once(spec):
    found = problems(
        spec(
            """
            cols = 0
            rows = true
            out = ["a.png"]
            prompt = "[blink]$[/]"
            hold = -1
            chrome = "yes"
            surprise = 1

            [record]
            setup = "not a list"
            env = { A = 1 }
            nope = 1

            [theme]
            pink = "#fff"
            bg = "black"

            [[run]]
            output = "a.ansi"
            lines = ["x"]

            [[run]]
            cmd = 3
            lines = ["[wobble]x"]
            """
        )
    )
    expected = [
        "cols should be a positive int, got 0",
        "rows should be a positive int, got True",
        "prompt unknown style '[blink]'",
        "hold should be a number, 0 or more, got -1",
        "chrome should be a bool, got 'yes'",
        "unknown key 'surprise'",
        "label is required",
        "record.setup should be a list of str",
        "record.env should be a table of str",
        "record.unknown key 'nope'",
        "theme.pink isn't a theme colour",
        "theme.bg should be a colour like '#282c34', got 'black'",
        "run 1: cmd is required",
        "run 1: give output or lines, not both",
        "run 2: cmd should be a str",
        "run 2: lines unknown style '[wobble]'",
        "out: 'a.png' should end in .svg or .html",
    ]
    for problem in expected:
        assert any(found_problem.startswith(problem) for found_problem in found), problem
    assert len(found) == len(expected)


def test_wrongly_shaped_tables_are_reported_not_crashed_on(spec):
    found = problems(spec('label = "x"\nrecord = 1\ntheme = 2\nrun = 3\nout = "a.svg"'))
    assert "record should be a table, got 1" in found
    assert "theme should be a preset name or a table, got 2" in found
    assert "run should be a list of tables, got 3" in found
    assert "out should be a list of str, got 'a.svg'" in found


def test_step_problems(spec):
    found = problems(
        spec(
            """
            label = "x"
            [[step]]
            caret = 1
            """
        )
    )
    assert found == ["step 1: caret should be a bool, got 1", "step 1: at is required", "step 1: lines is required"]


def test_list_of_markup_must_be_a_list_of_strings(spec):
    found = problems(spec('label = "x"\n[[run]]\ncmd = "ls"\nlines = "hi"\n'))
    assert found == ["run 1: lines should be a list of markup, got 'hi'"]


@pytest.mark.parametrize(("value", "plays"), [("true", None), ("false", 1), ("1", 1), ("3", 3)])
def test_loop(spec, value, plays):
    clip = load(spec(f"loop = {value}\n" + MINIMAL))
    assert clip.plays == plays


def test_loop_defaults_to_for_ever(spec):
    assert load(spec(MINIMAL)).plays is None


@pytest.mark.parametrize("value", ["0", "-2", "1.5", '"once"'])
def test_loop_must_be_a_bool_or_a_positive_int(spec, value):
    assert problems(spec(f"loop = {value}\n" + MINIMAL)) == [
        f"loop should be true, false or a number of plays (1 or more), got {tomllib.loads(f'v = {value}')['v']!r}"
    ]


def test_theme_picks_a_preset_by_name(spec):
    clip = load(spec('theme = "dracula"\n' + MINIMAL))
    assert clip.theme == PRESETS["dracula"]


def test_theme_table_name_picks_a_preset_and_colours_override_it(spec):
    clip = load(spec(MINIMAL + '\n[theme]\nname = "nord"\nbg = "#000"\n'))
    assert clip.theme == PRESETS["nord"] | {"bg": "#000"}


@pytest.mark.parametrize("theme", ['theme = "pink"', '[theme]\nname = "pink"', "[theme]\nname = 3"])
def test_unknown_theme_names_list_the_presets(spec, theme):
    top = theme.startswith("theme")
    [problem] = problems(spec(theme + "\n" + MINIMAL if top else MINIMAL + "\n" + theme))
    where = "theme" if top else "theme.name"
    assert problem.startswith(f"{where} should be one of catppuccin-latte, catppuccin-mocha, dracula,")
    assert problem.endswith(f"tokyo-night, got {'3' if '3' in theme else repr('pink')}")


CHAT = """
label = "A chat"

[[message]]
role = "user"
text = "How do I keep a demo fresh?"

[[message]]
role = "assistant"
text = "Run **zoetty check** in CI."

[[message]]
role = "tool"
name = "Bash"
cmd = "zoetty check docs/clips/*.toml"
output = "captures/check.ansi"
"""


def test_messages_get_defaults(spec, tmp_path):
    clip = load(spec(CHAT))
    assert (clip.style, clip.stream_speed) == ("terminal", 90)
    assert clip.runs == [] and clip.steps == []
    user, assistant, tool = clip.messages
    assert (user.role, user.text, user.pause) == ("user", "How do I keep a demo fresh?", 0.6)
    assert (assistant.role, assistant.text, assistant.think, assistant.expect) == (
        "assistant",
        "Run **zoetty check** in CI.",
        1.0,
        [],
    )
    assert not assistant.recordable and assistant.command is None
    assert (tool.name, tool.cmd, tool.status, tool.run, tool.record) == (
        "Bash",
        "zoetty check docs/clips/*.toml",
        "ok",
        0.8,
        True,
    )
    assert tool.output == tmp_path / "captures/check.ansi" and tool.recordable
    assert tool.command == "zoetty check docs/clips/*.toml"


def test_every_message_key(spec, tmp_path):
    clip = load(
        spec(
            """
            label = "Everything"
            style = "panel"
            stream_speed = 40

            [[message]]
            role = "user"
            text = "Hi"
            pause = 0

            [[message]]
            role = "assistant"
            exec = "claude -p"
            output = "captures/answer.md"
            expect = ["zoetty check"]
            think = 2
            pause = 1

            [[message]]
            role = "tool"
            name = "Bash"
            cmd = "tool go"
            exec = ".venv/bin/tool go"
            output = "captures/go.ansi"
            input = "y\\n"
            record = false
            status = "error"
            expect = ["done"]
            run = 0.2
            pause = 0.3

            [[message]]
            role = "tool"
            name = "Edit"
            cmd = "README.md"
            lines = ["[green]+ added[/]"]
            """
        )
    )
    assert (clip.style, clip.stream_speed) == ("panel", 40)
    user, assistant, go, edit = clip.messages
    assert user.pause == 0
    assert assistant.command == "claude -p" and assistant.output == tmp_path / "captures/answer.md"
    assert (assistant.expect, assistant.think, assistant.pause, assistant.recordable) == (["zoetty check"], 2, 1, True)
    assert go.command == ".venv/bin/tool go" and not go.recordable
    assert (go.input, go.status, go.expect, go.run, go.pause) == ("y\n", "error", ["done"], 0.2, 0.3)
    assert edit.lines == ["[green]+ added[/]"] and edit.output is None and not edit.recordable


def test_every_message_problem_is_reported_at_once(spec):
    found = problems(
        spec(
            """
            label = "x"
            style = "chat"
            stream_speed = 0

            [[message]]
            text = "no role"

            [[message]]
            role = "robot"

            [[message]]
            role = "user"
            output = "a.md"

            [[message]]
            role = "assistant"
            text = "Hi"
            output = "a.md"
            exec = "claude -p"
            think = -1

            [[message]]
            role = "assistant"

            [[message]]
            role = "assistant"
            output = "a.md"

            [[message]]
            role = "assistant"
            text = "Hi"
            exec = "claude -p"
            expect = "Hi"

            [[message]]
            role = "tool"
            output = "a.ansi"
            lines = ["[wobble]x"]
            status = "broken"

            [[message]]
            role = "tool"
            name = "Read"
            output = "a.ansi"
            """
        )
    )
    assert found == [
        "style should be one of terminal, panel, bubbles, got 'chat'",
        "stream_speed should be a positive number, got 0",
        "message 1: role is required: user, assistant or tool",
        "message 2: role should be one of user, assistant, tool, got 'robot'",
        "message 3: unknown key 'output'",
        "message 3: text is required",
        "message 4: think should be a number, 0 or more, got -1",
        "message 4: give text or output, not both",
        "message 5: give text or output, not both",
        "message 6: give exec with output: record runs it and saves its reply there",
        "message 7: expect should be a list of str, got 'Hi'",
        "message 7: give exec with output: record runs it and saves its reply there",
        "message 8: lines unknown style '[wobble]' in '[wobble]x': styles are bold, dim, italic, blue, green,"
        " yellow, red, cyan, magenta. Write \\[ for a literal [",
        "message 8: status should be one of ok, error, got 'broken'",
        "message 8: name is required",
        "message 8: give output or lines, not both",
        "message 8: output needs cmd or exec, the command record runs",
        "message 9: output needs cmd or exec, the command record runs",
    ]


def test_style_is_only_for_messages(spec):
    assert problems(spec('style = "terminal"\n' + MINIMAL)) == ["style only applies to [[message]] clips"]


@pytest.mark.parametrize(
    "entries",
    [
        "",
        '[[run]]\ncmd = "ls"\n[[step]]\nat = 1\nlines = ["x"]',
        '[[run]]\ncmd = "ls"\n[[message]]\nrole = "user"\ntext = "x"',
        '[[step]]\nat = 1\nlines = ["x"]\n[[message]]\nrole = "user"\ntext = "x"',
    ],
)
def test_runs_steps_or_messages_one_kind_only(spec, entries):
    assert problems(spec('label = "x"\n' + entries)) == [
        "give [[run]], [[step]] or [[message]] entries: one or more, all of one kind"
    ]
