import pytest

from zoetty.markdown import Block, parse
from zoetty.markup import Segment


def test_paragraphs_join_their_lines_and_split_on_blank_lines():
    assert parse("One line\nand the next.\n\n  Second paragraph.  \n") == [
        Block("paragraph", [Segment("One line and the next.")]),
        Block("paragraph", [Segment("Second paragraph.")]),
    ]


def test_bold_italic_and_inline_code():
    assert parse("Run **zoetty check**, *then* `git push`.") == [
        Block(
            "paragraph",
            [
                Segment("Run "),
                Segment("zoetty check", ("bold",)),
                Segment(", "),
                Segment("then", ("italic",)),
                Segment(" "),
                Segment("git push", ("code",)),
                Segment("."),
            ],
        )
    ]


def test_styles_nest():
    [block] = parse("**run `zoetty build` *now***")
    assert block.segments == [
        Segment("run ", ("bold",)),
        Segment("zoetty build", ("bold", "code")),
        Segment(" ", ("bold",)),
        Segment("now", ("bold", "italic")),
    ]


def test_inline_code_keeps_its_text_exactly():
    [block] = parse("`**not bold**  *or*  [dim]this[/]`")
    assert block.segments == [Segment("**not bold**  *or*  [dim]this[/]", ("code",))]


def test_headings():
    assert parse("# Title\n### A **bold** part") == [
        Block("heading", [Segment("Title")]),
        Block("heading", [Segment("A "), Segment("bold", ("bold",)), Segment(" part")]),
    ]


def test_list_items_keep_their_markers_and_join_continuation_lines():
    assert parse("Steps:\n- record\n  the output\n1. build it\n  - nested `x`\n\nDone.") == [
        Block("paragraph", [Segment("Steps:")]),
        Block("item", [Segment("record the output")], "- "),
        Block("item", [Segment("build it")], "1. "),
        Block("item", [Segment("nested "), Segment("x", ("code",))], "  - "),
        Block("paragraph", [Segment("Done.")]),
    ]


def test_code_blocks_keep_their_text_exactly_and_drop_the_language():
    text = 'Run:\n```toml\n[[run]]\ncmd = "ls"  # **not bold**\n\n  indented\n```\nAfter.'
    assert parse(text) == [
        Block("paragraph", [Segment("Run:")]),
        Block("code", [Segment('[[run]]\ncmd = "ls"  # **not bold**\n\n  indented')]),
        Block("paragraph", [Segment("After.")]),
    ]


def test_an_unclosed_code_block_runs_to_the_end():
    assert parse("  ```\nls\n") == [Block("code", [Segment("ls")])]
    assert parse("```\n```") == [Block("code", [Segment("")])]


@pytest.mark.parametrize(
    "text", ["* star", "> quote", "[link](https://x.y)", "5 * 3 * 2", "a*b", "__u__", "** x**", "#tag", "-5 degrees"]
)
def test_anything_else_is_shown_as_written(text):
    assert parse(text) == [Block("paragraph", [Segment(text)])]


def test_bold_and_italic_together():
    assert parse("***both***")[0].segments == [Segment("both", ("bold", "italic"))]


def test_nothing():
    assert parse("") == [] and parse("\n\n") == []
