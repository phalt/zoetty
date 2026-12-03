from pathlib import Path

import pytest

from zoetty import metrics, timeline
from zoetty.clip import load
from zoetty.markup import Segment, plain


def text(line: timeline.Line) -> str:
    return plain(line.segments)


def test_runs_become_typed_commands_output_and_a_final_prompt(spec):
    clip = load(
        spec(
            """
            label = "x"
            hold = 2
            [[run]]
            cmd = "echo hi"
            lines = ["hi", "[green]there[/]"]
            [[run]]
            cmd = "true"
            """
        )
    )
    built = timeline.build(clip)
    assert [text(line) for line in built.lines] == ["$ echo hi", "hi", "there", "$ true", "$ "]
    command = built.lines[0]
    assert command.at == timeline.START
    assert command.segments[-1] == Segment("echo hi", (), timeline.MIN_TYPING, 0.15)
    # The caret stays on a command line until the next line appears.
    assert command.caret_until == built.lines[1].at
    assert built.lines[1].caret_until is None
    assert built.lines[2].at - built.lines[1].at == pytest.approx(0.07)
    # The last prompt keeps its caret to the end, and the clip holds before looping.
    assert built.lines[-1].caret_until == built.duration
    assert built.duration == pytest.approx(built.lines[-1].at + 2)
    assert built.fade == pytest.approx(built.duration - timeline.FADE)
    assert built.rows == 5 and built.scroll() == []


def test_typing_time_is_clamped(spec):
    long = "x" * 500
    clip = load(spec(f'label = "x"\ntyping_speed = 10\n[[run]]\ncmd = "{long}"\n'))
    assert timeline.build(clip).lines[0].segments[-1].typing == timeline.MAX_TYPING


def test_command_text_is_shown_literally(spec):
    clip = load(spec('label = "x"\n[[run]]\ncmd = "echo [bold]"\n'))
    assert text(timeline.build(clip).lines[0]) == "$ echo [bold]"


def test_per_run_settings_and_prompts(spec):
    clip = load(
        spec(
            """
            label = "x"
            final_prompt = "[bold magenta]>>>[/] "
            line_gap = 1
            [[run]]
            cmd = "python"
            prompt = "% "
            think = 0
            pause = 0
            line_gap = 0.5
            lines = ["a", "b"]
            """
        )
    )
    lines = timeline.build(clip).lines
    assert text(lines[0]) == "% python" and text(lines[-1]) == ">>> "
    assert lines[2].at - lines[1].at == pytest.approx(0.5)
    assert lines[3].at == pytest.approx(lines[2].at + 0.5)


def test_captured_output_is_converted(spec, tmp_path):
    (tmp_path / "out.ansi").write_bytes(b"\x1b[32mok\x1b[0m\r\n\xff\r\n")
    clip = load(spec('label = "x"\n[[run]]\ncmd = "go"\noutput = "out.ansi"\n'))
    lines = timeline.build(clip).lines
    assert lines[1].segments == [Segment("ok", ("green",))]
    assert text(lines[2]) == "�"


def test_missing_capture(spec, tmp_path):
    clip = load(spec('label = "x"\n[[run]]\ncmd = "go"\noutput = "out.ansi"\n'))
    with pytest.raises(timeline.MissingCapture, match="run `zoetty record` first") as error:
        timeline.build(clip)
    assert error.value.path == tmp_path / "out.ansi"


def test_explicit_duration_wins(spec):
    clip = load(spec('label = "x"\nduration = 99\n[[run]]\ncmd = "ls"\n'))
    assert timeline.build(clip).duration == 99


def test_steps_are_sorted_and_carets_last_until_the_next_step(spec):
    clip = load(
        spec(
            """
            label = "x"
            hold = 1
            [[step]]
            at = 3
            lines = ["later"]
            caret = true
            [[step]]
            at = 1
            lines = ["first", "[type 0.5]typed[/]"]
            caret = true
            """
        )
    )
    built = timeline.build(clip)
    assert [(line.at, text(line), line.caret_until) for line in built.lines] == [
        (1, "first", None),
        (1, "typed", 3),
        (3, "later", 4),
    ]
    assert built.duration == 4


def test_rows_scroll(spec):
    lines = ", ".join(f'"{n}"' for n in range(6))
    clip = load(spec(f'label = "x"\nrows = 4\n[[run]]\ncmd = "seq"\nlines = [{lines}]\n'))
    built = timeline.build(clip)
    # 8 lines (command, 6 output, prompt) in 4 rows: scrolls once for each of the last 4.
    assert built.rows == 4
    assert [rows for _, rows in built.scroll()] == [1, 2, 3, 4]
    assert built.scroll()[0][0] == built.lines[4].at


def test_percent_and_name():
    assert timeline.percent(5, 10) == "50.000%"
    assert timeline.percent(20, 10) == "100.000%"
    assert timeline.name(Path("docs/clips/Start API.v2.svg")) == "zt-start-api-v2"
    assert timeline.Line(0, [Segment("ab"), Segment("c")]).columns == 3


def test_lines_wider_than_the_terminal_wrap(spec):
    clip = load(spec('label = "x"\ncols = 4\n[[run]]\ncmd = "x"\nlines = ["ab[green]cdefg[/]h", "abcd"]\n'))
    lines = timeline.build(clip).lines
    assert [line.segments for line in lines[1:4]] == [
        [Segment("ab"), Segment("cd", ("green",))],
        [Segment("efg", ("green",)), Segment("h")],
        [Segment("abcd")],
    ]
    assert lines[1].at < lines[2].at < lines[3].at


def test_wrap_keeps_empty_lines():
    assert timeline.wrap([], 10) == [[]]


def test_fill_wraps_by_measured_width_when_given_one():
    line = [Segment("iiii iiii iiii "), Segment("WWWW WWWW", ("bold",))]
    assert timeline.fill(line, 60) == [line]  # 24 characters fit in 60
    # In pixels of 14px sans, narrow i's share a row and wide bold W's don't: "WWWW" alone is 52.9px.
    rows = timeline.fill(line, 60, lambda char, styles: metrics.width(char, 14, "bold" in styles))
    assert rows == [[Segment("iiii iiii iiii")], [Segment("WWWW", ("bold",))], [Segment("WWWW", ("bold",))]]


USER = 'label = "x"\ncols = 20\nhold = 1\n[[message]]\nrole = "user"\ntext = "Add a demo clip to the README please"\n'


def test_a_user_message_is_typed_into_a_prompt_box(spec):
    built = timeline.build(load(spec(USER)))
    top, *rows, bottom, gap = built.lines[:6]
    assert [text(line) for line in built.lines] == [
        "╭──────────────────╮",
        "│ > Add a demo     │",
        "│   clip to the    │",
        "│   README please  │",
        "╰──────────────────╯",
        "",
        "╭──────────────────╮",
        "│ >                │",
        "╰──────────────────╯",
    ]
    assert top.segments == [Segment("╭" + "─" * 18 + "╮", ("dim",))] and top.at == bottom.at == rows[0].at
    first = rows[0].segments
    assert first[:2] == [Segment("│ ", ("dim",)), Segment("> ", ("bold",))] and first[-1] == Segment("     │", ("dim",))
    # Typed like a command: 36 characters at 28 a second, shared out by length, one row after the other.
    typed = [row.segments[2] for row in rows]
    assert sum(segment.typing or 0 for segment in typed) == pytest.approx(36 / 28, abs=0.003)
    assert [segment.delay for segment in typed] == [0.15, 0, 0]
    assert rows[1].at == pytest.approx(rows[0].at + 0.15 + (typed[0].typing or 0))
    # The caret follows the typed text, inside the box, moving down as each row is typed.
    assert all(row.caret_after == 2 for row in rows)
    assert [row.caret_until for row in rows] == [rows[1].at, rows[2].at, gap.at]
    assert gap.at == pytest.approx(rows[2].at + (typed[2].typing or 0) + 0.6)
    # It waits in the empty box at the end, after the prompt.
    final = built.lines[7]
    assert final.caret_until == built.duration == pytest.approx(gap.at + 1, abs=0.01)
    assert final.caret_after is not None and plain(final.segments[: final.caret_after + 1]) == "│ > "


def test_a_prompt_box_drawn_before_its_rows_are_typed_scrolls_once(spec):
    built = timeline.build(load(spec("rows = 2\n" + USER)))
    # Its bottom edge (line 3) shows with the box, before the second row (line 2) is typed.
    box, final = built.lines[0].at, built.lines[5].at
    assert built.scroll() == [(box, 3), (final, 4), (final, 5), (final, 6), (final, 7)]


def test_an_assistant_thinks_then_streams_its_markdown_a_character_at_a_time(spec):
    clip = load(
        spec(
            """
            label = "x"
            cols = 30
            stream_speed = 10
            [[message]]
            role = "user"
            text = "hi"
            [[message]]
            role = "assistant"
            think = 2
            text = \"\"\"
            Run `zoetty check` in **CI**.

            ## Steps
            - record it
            - build *it*

            ```sh
            zoetty build
            ```
            \"\"\"
            """
        )
    )
    _, prompt, _, thinking, *reply = timeline.build(clip).lines[:12]
    assert [text(line) for line in reply] == [
        "● Run zoetty check in CI.",
        "  ",
        "  Steps",
        "  ",
        "  - record it",
        "  - build it",
        "  ",
        "    zoetty build",
    ]
    # Each run of text is typed at stream_speed, straight after the one before.
    assert reply[0].segments == [
        Segment("● ", ("magenta",)),
        Segment("Run ", (), 0.4, 0),
        Segment("zoetty check", ("cyan",), 1.2, 0),
        Segment(" in ", (), 0.4, 0),
        Segment("CI", ("bold",), 0.2, 0),
        Segment(".", (), 0.1, 0),
    ]
    assert reply[2].segments[-1] == Segment("Steps", ("bold",), 0.5, 0)
    assert reply[5].segments[-1] == Segment("it", ("italic",), 0.2, 0)
    assert [segment.typing for segment in reply[1].segments] == [None]  # a blank row has nothing to type
    # The caret blinks on an empty row while the assistant thinks, then rows stream in at stream_speed.
    assert text(thinking) == "" and thinking.at == prompt.caret_until
    assert thinking.caret_until == reply[0].at == pytest.approx(thinking.at + 2)
    assert reply[2].at == pytest.approx(reply[0].at + len("Run zoetty check in CI.") / 10)
    assert reply[1].at == reply[2].at and all(line.caret_until is None for line in reply)
    assert [line.at for line in reply] == sorted(line.at for line in reply)


def test_a_tool_shows_its_header_then_its_output(spec):
    clip = load(
        spec(
            """
            label = "x"
            cols = 12
            line_gap = 0.1
            [[message]]
            role = "tool"
            name = "Bash"
            cmd = "ls"
            lines = ["[green]ok[/] 12345678901"]
            run = 1
            pause = 0.5
            [[message]]
            role = "tool"
            name = "Read"
            status = "error"
            """
        )
    )
    header, first, second, gap, failed, *_ = timeline.build(clip).lines
    assert header.segments == [Segment("● ", ("green",)), Segment("Bash", ("bold",)), Segment("(ls)", ("dim",))]
    assert first.segments == [Segment("  ⎿ ", ("dim",)), Segment("ok", ("green",)), Segment(" 12345")]
    assert second.segments == [Segment("    "), Segment("678901")]
    assert (first.at, second.at, gap.at) == pytest.approx((header.at + 1, header.at + 1.1, header.at + 1.7))
    assert failed.segments == [Segment("● ", ("red",)), Segment("Read", ("bold",))] and failed.at == gap.at
    assert gap.caret_until is None


def test_captures_are_read_for_tools_and_assistants(spec, tmp_path):
    (tmp_path / "ls.ansi").write_bytes(b"\x1b[34mdocs\x1b[0m\r\n")
    (tmp_path / "reply.md").write_text("It's **done**.\n")
    clip = load(
        spec(
            """
            label = "x"
            [[message]]
            role = "tool"
            name = "Bash"
            cmd = "ls"
            output = "ls.ansi"
            [[message]]
            role = "assistant"
            exec = "claude -p"
            output = "reply.md"
            """
        )
    )
    lines = timeline.build(clip).lines
    assert lines[1].segments[1:] == [Segment("docs", ("blue",))]
    assert [(segment.text, segment.styles) for segment in lines[3].segments[1:]] == [
        ("It's ", ()),
        ("done", ("bold",)),
        (".", ()),
    ]
    (tmp_path / "reply.md").unlink()
    with pytest.raises(timeline.MissingCapture) as error:
        timeline.build(clip)
    assert error.value.path == tmp_path / "reply.md"


def test_an_assistant_that_does_not_think_has_no_caret(spec):
    message = '[[message]]\nrole = "assistant"\ntext = "{}"\nthink = 0\n'
    clip = load(spec('label = "x"\n' + message.format("One") + message.format("")))
    one, gap, empty, *_ = timeline.build(clip).lines
    assert one.at == timeline.START and text(one) == "● One"
    assert gap.caret_until is None and text(empty) == "● " and empty.at == gap.at


def test_long_words_break_and_tiny_terminals_still_build(spec):
    clip = load(spec('label = "x"\ncols = 12\n[[message]]\nrole = "user"\ntext = "  a  supercalifragilistic\\n\\nb"\n'))
    rows = ["> a ", "  superc", "  alifra", "  gilist", "  ic", "  ", "  b"]
    assert [text(line) for line in timeline.build(clip).lines[1:8]] == [f"│ {row:<8} │" for row in rows]
    tiny = load(spec('label = "x"\ncols = 1\n[[message]]\nrole = "assistant"\ntext = "- ab"\n', "tiny.toml"))
    assert [text(line) for line in timeline.build(tiny).lines[:3]] == ["● - a", "    b", ""]


def test_missing_lists_the_expected_phrases_a_message_does_not_show(spec, tmp_path):
    (tmp_path / "check.ansi").write_bytes(b"\x1b[32m\xe2\x9c\x93 docs/clips/demo.toml\x1b[0m\r\n")
    clip = load(
        spec(
            """
            label = "x"
            [[message]]
            role = "user"
            text = "Is it fresh?"
            [[message]]
            role = "assistant"
            text = "Run `zoetty check`\\nin **CI**."
            expect = ["zoetty check in CI", "Run `zoetty", "fresh"]
            [[message]]
            role = "tool"
            name = "Bash"
            cmd = "zoetty check"
            output = "check.ansi"
            expect = ["✓ docs/clips/demo.toml", "zoetty check"]
            [[message]]
            role = "tool"
            name = "Edit"
            lines = ["[green]+ step[/]"]
            expect = ["+ step"]
            """
        )
    )
    user, assistant, check, edit = clip.messages
    assert timeline.missing(user) == []
    assert timeline.missing(assistant) == ["Run `zoetty", "fresh"]
    assert timeline.missing(check) == ["zoetty check"]
    assert timeline.missing(edit) == []
