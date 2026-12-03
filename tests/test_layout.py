import pytest

from zoetty import layout, timeline
from zoetty.clip import load

PANEL = """
label = "x"
style = "panel"
cols = 40
stream_speed = 10
[[message]]
role = "user"
text = "Add a demo clip of our CLI to the README, and make sure it can't go stale."
[[message]]
role = "assistant"
think = 2
text = "Run `zoetty check` in **CI**."
[[message]]
role = "tool"
name = "Bash"
cmd = "zoetty check"
lines = ["[green]✓[/] demo.toml", "a very long line of output that is wider than the card it is shown in"]
run = 1
"""


def text(row: layout.Row) -> str:
    return "".join(piece.text for piece in row.texts)


def right(row: layout.Row) -> float:
    return row.texts[-1].x + row.texts[-1].width


@pytest.fixture
def thread(spec) -> layout.Thread:
    return layout.build(load(spec(PANEL)))


def test_the_window_is_as_wide_as_a_terminal_clip_of_the_same_cols(thread):
    assert thread.width == round(40 * 8.4 + 2 * 24)
    assert thread.top == 18 and thread.composer == []


def test_a_user_message_shows_at_once_in_a_box_across_the_column(thread):
    user = thread.blocks[0]
    box = user.boxes[0]
    assert user.at == timeline.START and user.until is None
    assert (box.x, box.y, box.width) == (24, thread.top, thread.width - 48)
    assert (box.fill, box.stroke) == ("bar", "line")
    # Word-wrapped by measured width, every row inside the box's padding.
    assert " ".join(map(text, user.rows)) == (
        "Add a demo clip of our CLI to the README, and make sure it can't go stale."
    )
    assert len(user.rows) == 2
    assert all(row.texts[0].x >= box.x + 10 and right(row) <= box.x + box.width - 10 for row in user.rows)
    assert all(piece.font == "sans" and piece.colour == "fg" for row in user.rows for piece in row.texts)
    assert box.y + box.height == user.rows[-1].y + user.rows[-1].height + 9


def test_an_assistant_thinks_with_three_pulsing_dots_then_streams_its_reply(thread):
    user, thinking, reply = thread.blocks[:3]
    assert thinking.at == pytest.approx(timeline.START + 0.6) and thinking.until == pytest.approx(thinking.at + 2)
    assert [dot.motion for dot in thinking.dots] == ["pulse"] * 3
    assert [dot.delay for dot in thinking.dots] == [0, 0.2, 0.4]
    assert thinking.dots[0].y > user.boxes[0].y + user.boxes[0].height
    assert reply.at == thinking.until and reply.boxes == []
    # A magenta dot marks the reply, whose text sits on the window, so it's hidden by covers in the background colour.
    assert [(dot.colour, dot.motion) for dot in reply.dots] == [("magenta", None)]
    (row,) = reply.rows
    assert row.cover == "bg" and row.texts[0].x > reply.dots[0].x
    assert [(piece.text, piece.font, piece.colour, piece.styles) for piece in row.texts] == [
        ("Run ", "sans", "fg", ()),
        ("zoetty check", "mono", "cyan", ()),
        (" in ", "sans", "fg", ()),
        ("CI", "sans", "fg", ("bold",)),
        (".", "sans", "fg", ()),
    ]
    # It streams a word or so at a time, at 10 characters a second.
    times, edges = zip(*row.reveal)
    assert times[0] == reply.at and list(times) == sorted(times) and len(times) >= 5
    assert times[1] == pytest.approx(reply.at + len("Run") / 10)
    assert list(edges) == sorted(edges) and edges[-1] == pytest.approx(right(row))


def test_a_tool_card_runs_then_shows_its_output_and_a_check(thread):
    reply, card, running, done = thread.blocks[2:]
    streamed = len("Run zoetty check in CI.") / 10
    assert card.at == pytest.approx(reply.at + streamed + 0.6)
    box = card.boxes[0]
    assert (box.fill, box.stroke) == ("bar", "line") and box.x > 24
    assert [(piece.text, piece.font, piece.colour, piece.styles) for piece in card.rows[0].texts] == [
        ("Bash", "mono", "blue", ("bold",)),
        (" ", "mono", "fg", ()),
        ("zoetty check", "mono", "fg", ("dim",)),
    ]
    assert (running.at, running.until) == (card.at, pytest.approx(card.at + 1))
    assert [(dot.colour, dot.motion) for dot in running.dots] == [("yellow", "blink")]
    assert done.at == running.until and done.until is None
    mark, *output = done.rows
    assert text(mark) == "✓" and mark.texts[0].colour == "green"
    assert text(output[0]) == "✓ demo.toml" and output[0].texts[0].colour == "green"
    # Output wraps to the card, which grows to hold it.
    assert len(output) == 3 and all(right(row) <= box.x + box.width - 10 for row in output)
    assert box.y + box.height >= output[-1].y + output[-1].height
    assert all(row.reveal == [] for row in [*card.rows, *done.rows])


def test_a_tool_that_failed_shows_a_red_cross(spec):
    clip = load(spec(PANEL.replace("run = 1", 'run = 1\nstatus = "error"')))
    mark = layout.build(clip).blocks[-1].rows[0]
    assert text(mark) == "✗" and mark.texts[0].colour == "red"


def test_markdown_in_a_reply(spec):
    clip = load(
        spec(
            """
            label = "x"
            style = "panel"
            cols = 30
            [[message]]
            role = "assistant"
            think = 0
            text = \"\"\"
            ## Steps
            - record the clip, then build it and check it
            - done

            ```sh
            zoetty build docs/clips/a-very-long-name-for-a-clip.toml
            ```
            \"\"\"
            """
        )
    )
    (reply,) = layout.build(clip).blocks  # no thinking dots without think
    heading, item, rest, done, *code = reply.rows
    assert text(heading) == "Steps" and heading.texts[0].styles == ("bold",)
    # A bullet for "-", and the item's next row hangs past it.
    assert text(item).startswith("• record") and rest.texts[0].x == pytest.approx(item.texts[1].x)
    assert text(done) == "• done" and done.y == rest.y + rest.height
    # A code block sits in its own box, in monospace, and is hidden by covers of the box's colour.
    (inset,) = reply.boxes
    assert inset.fill == "bar" and len(code) == 3  # 56 characters, 26 to a row
    assert all(row.cover == "bar" and row.texts[0].font == "mono" for row in code)
    assert "".join(map(text, code)) == "zoetty build docs/clips/a-very-long-name-for-a-clip.toml"
    assert all(inset.x < row.texts[0].x and right(row) < inset.x + inset.width for row in code)
    # The code streams on after the prose.
    assert code[0].reveal[0][0] > done.reveal[-1][0]


def test_the_thread_scrolls_in_pixels_once_it_is_taller_than_rows(spec, thread):
    card = thread.blocks[-3].boxes[0]
    assert thread.scroll == [] and thread.view == card.y + card.height - thread.top
    short = layout.build(load(spec("rows = 3\n" + PANEL, "short.toml")))
    assert short.view == 3 * 21 and short.height == short.top + short.view + 18
    times, offsets = zip(*short.scroll)
    assert list(times) == sorted(times) and list(offsets) == sorted(offsets)
    # It ends with the bottom of the last card at the bottom of the view.
    card = short.blocks[-3].boxes[0]
    assert short.top + offsets[-1] + short.view == pytest.approx(card.y + card.height)


def test_duration_holds_after_the_last_message_and_clips_can_stop(spec, thread):
    done = thread.blocks[-1].at
    assert thread.duration == pytest.approx(done + 0.6 + 4.0) and thread.plays is None
    timed = layout.build(load(spec("duration = 30\nloop = 2\n" + PANEL, "timed.toml")))
    assert timed.duration == 30 and timed.plays == 2


def test_a_reply_or_output_that_has_not_been_recorded(spec, tmp_path):
    clip = load(spec('label = "x"\nstyle = "panel"\n[[message]]\nrole = "assistant"\nexec = "x"\noutput = "a.md"\n'))
    with pytest.raises(timeline.MissingCapture):
        layout.build(clip)


def test_a_tool_with_nothing_to_show_and_an_empty_reply(spec):
    clip = load(
        spec(
            """
            label = "x"
            style = "panel"
            [[message]]
            role = "tool"
            name = "Read"
            run = 0
            [[message]]
            role = "assistant"
            think = 0
            text = ""
            """
        )
    )
    card, done, reply = layout.build(clip).blocks
    assert list(map(text, card.rows)) == ["Read"] and len(card.boxes) == 1  # no divider with no output
    assert done.at == card.at and list(map(text, done.rows)) == ["✓"]  # no running dot when it doesn't run
    assert reply.rows[0].texts == [] and reply.rows[0].reveal == [] and len(reply.dots) == 1
    assert reply.at == pytest.approx(card.at + 0.6)
