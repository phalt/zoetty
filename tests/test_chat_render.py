"""Tests for the chat renderers, which draw panel and bubbles threads, and for choosing a renderer."""

import re
import xml.etree.ElementTree as ElementTree

import pytest

from zoetty import chat_html, chat_svg, layout, render, svg
from zoetty.clip import load
from zoetty.themes import PRESETS, surfaces

SVG = "{http://www.w3.org/2000/svg}"
SPEC = """
title = "Agent <&>"
label = "An agent & <its> tools"
style = "panel"
cols = 48
theme = "catppuccin-mocha"
stream_speed = 30

[[message]]
role = "user"
text = "Add a demo clip of our CLI to the README."

[[message]]
role = "assistant"
text = "I'll write one, then **check** it with `zoetty check`."

[[message]]
role = "tool"
name = "Bash"
cmd = "zoetty check docs/clips/demo.toml"
lines = ["[green]✓[/] docs/clips/demo.toml <ok>"]
"""
THEME = PRESETS["catppuccin-mocha"]
BUBBLES = SPEC.replace('style = "panel"', 'style = "bubbles"')


@pytest.fixture
def clip(spec):
    return load(spec(SPEC))


def drawn(clip, renderer, name: str = "zt-x") -> str:
    return renderer.render(clip, layout.build(clip), name)


def group(out: str, block: int) -> str:
    """A block's group in an SVG, from its opening tag to the next block's."""
    start = out.index(f'style="animation-name:zt-x-b{block}"')
    end = out.find('style="animation-name:zt-x-b', start + 1)
    return out[start : end if end > 0 else len(out)]


def test_svg_is_a_valid_standalone_image(clip):
    out = drawn(clip, chat_svg)
    root = ElementTree.fromstring(out)
    assert root.tag == f"{SVG}svg" and root.get("role") == "img"
    assert root.get("aria-label") == root.findtext(f"{SVG}title") == "An agent & <its> tools"
    assert "<script" not in out and "foreignObject" not in out and "@import" not in out and "url(http" not in out
    assert "Agent &lt;&amp;&gt;" in out
    thread = layout.build(clip)
    assert root.get("width") == str(thread.width) and root.get("height") == str(round(thread.height + svg.BAR))


def test_svg_pins_every_row_to_its_measured_width(clip):
    root = ElementTree.fromstring(drawn(clip, chat_svg))
    texts = {text.text: text for text in root.iter(f"{SVG}text")}
    user = texts["Add a demo clip of our CLI to the README."]
    assert user.get("class") == "s" and user.get("lengthAdjust") == "spacing"
    assert float(user.get("textLength") or 0) == pytest.approx(
        sum(piece.width for piece in layout.build(clip).blocks[0].rows[0].texts), abs=0.1
    )
    code = texts["zoetty check"]
    assert code.get("class") == "m" and code.get("fill") == THEME["cyan"]
    assert texts["check"].get("font-weight") == "700"
    assert texts[" docs/clips/demo.toml <ok>"].get("class") == "m"  # escaped, and back out


def test_svg_colours_come_from_the_theme(clip):
    out = drawn(clip, chat_svg)
    derived = surfaces(THEME)
    # The user's box and the tool card are the bar colour, edged with a line mixed from bg and fg.
    assert out.count(f'fill="{THEME["bar"]}" stroke="{derived["line"]}"') == 2
    assert '<circle cx="29" cy="' in out and f'fill="{THEME["magenta"]}"/>' in out  # the reply's mark
    assert re.search(rf'fill="{THEME["blue"]}"[^>]*font-weight="700">Bash</text>', out)
    assert f'fill="{THEME["green"]}">✓</text>' in out
    assert 'class="blink" cx="' in out and f'fill="{THEME["yellow"]}"' in out  # the running dot


def test_svg_covers_hide_a_reply_until_it_streams_and_live_inside_its_message(clip):
    out = drawn(clip, chat_svg)
    # Block 1 is the thinking dots, which go when the reply, block 2, comes.
    assert '<g class="a transient" style="animation-name:zt-x-b1">' in out
    reply = group(out, 2)
    covers = re.findall(r'<g class="a cover" style="animation-name:(zt-x-c[\d-]+)"><rect [^>]*fill="([^"]+)"', reply)
    assert covers and all(fill == THEME["bg"] for _, fill in covers)
    # Each cover is clipped to its row, so it never covers anything beside the text once it has slid past.
    assert re.search(r'<clipPath id="zt-x-clip2"><rect [^/]*/></clipPath><g clip-path="url\(#zt-x-clip2\)">', reply)
    # It slides right a word at a time.
    name = covers[0][0]
    steps = re.search(rf"@keyframes {name}\{{([^\n]*)\}}", out)
    assert steps and steps[1].count("translateX(") >= 5


def test_svg_shows_the_final_frame_without_motion(clip):
    out = drawn(clip, chat_svg)
    still = re.search(r"@media \(prefers-reduced-motion:reduce\)\{([^\n]*)\}", out)
    assert still and ".cover,.transient{display:none}" in still[1] and "animation:none!important" in still[1]


def test_svg_scrolls_in_pixels(spec):
    clip = load(spec("rows = 4\n" + SPEC))
    out = drawn(clip, chat_svg)
    thread = layout.build(clip)
    assert thread.scroll and f'height="{4 * 21}"/></clipPath>' in out
    last = thread.scroll[-1][1]
    shift = f"translateY(-{round(last, 1):g}px)"  # pixels, to a tenth
    assert shift + "}" in out and f".scroll{{transform:{shift}}}" in out
    # Each move eases over a moment, as a chat app's does, rather than jumping.
    moves = re.search(r"@keyframes zt-x-scroll\{([^\n]*)\}", out)
    assert moves and moves[1].count("animation-timing-function:ease-out") == len(thread.scroll)


@pytest.mark.parametrize("renderer", [chat_svg, chat_html])
def test_rendering_is_deterministic(clip, renderer):
    assert drawn(clip, renderer) == drawn(clip, renderer)


@pytest.mark.parametrize("renderer", [chat_svg, chat_html])
def test_loops_fades_and_stops_like_terminal_clips(spec, renderer):
    looping = drawn(load(spec(SPEC)), renderer)
    assert "animation-iteration-count:infinite;" in looping and "@keyframes zt-x-fade{" in looping
    once = drawn(load(spec("loop = 2\n" + SPEC, "once.toml")), renderer)
    assert "animation-iteration-count:2;animation-fill-mode:forwards;" in once
    assert "animation-name:zt-x-fade;animation-iteration-count:1;animation-fill-mode:none" in once


def test_svg_pauses_on_hover(spec):
    out = drawn(load(spec("pause_on_hover = true\n" + SPEC)), chat_svg)
    assert re.search(r'<svg [^>]*tabindex="0"', out) and "svg:hover .a,svg:focus .a{animation-play-state:paused}" in out


def test_html_is_a_fragment_of_selectable_text_with_prefixed_names(clip):
    out = drawn(clip, chat_html)
    assert out.startswith('<div class="zt-x" role="img" aria-label="An agent &amp; &lt;its&gt; tools">')
    assert "<html" not in out and "<script" not in out and "Agent &lt;&amp;&gt;" in out
    for name in re.findall(r"@keyframes ([\w-]+)", out):
        assert name.startswith("zt-x-")
    for name in re.findall(r'class="([^"]+)"', out):
        assert all(part.startswith("zt-x") for part in name.split())
    # Real text: each row in order, inline code and bold in spans.
    assert ">Add a demo clip of our CLI to the README.</div>" in out
    assert '<span class="zt-x-m zt-x-cyan">zoetty check</span>' in out and '<span class="zt-x-bold">check</span>' in out
    assert "docs/clips/demo.toml &lt;ok&gt;" in out
    # Theme colours, and the surfaces derived from them, are custom properties like a terminal clip's.
    assert "--bar:#181825;" in out and f"--line:{surfaces(THEME)['line']};" in out


def test_html_streams_rows_by_clipping_them(clip):
    out = drawn(clip, chat_html)
    reveal = re.findall(r"@keyframes (zt-x-r[\d-]+)\{0%\{clip-path:inset\(0 100% 0 0\)\}([^\n]*)\}", out)
    assert reveal and all(steps.endswith(",100%{clip-path:none}") for _, steps in reveal)
    assert all(f"animation-name:{name}" in out for name, _ in reveal)
    still = re.search(r"@media \(prefers-reduced-motion:reduce\)\{([^\n]*)\}", out)
    assert still and ".zt-x-transient{display:none}" in still[1]


def test_html_clips_that_stop_get_a_replay_button(spec):
    out = drawn(load(spec("loop = false\npause_on_hover = true\n" + SPEC)), chat_html)
    assert out.startswith('<div class="zt-x">') and 'role="img"' in out and 'tabindex="0"' in out
    assert '<button type="button" class="zt-x-replay">' in out and ".zt-x-replay{display:none}" in out


def test_two_html_clips_on_one_page_share_no_names(clip):
    first = set(re.findall(r"zt-[\w-]+", drawn(clip, chat_html, "zt-one")))
    second = set(re.findall(r"zt-[\w-]+", drawn(clip, chat_html, "zt-two")))
    assert first and second and not first & second


def test_bubbles_keep_the_composer_still_below_the_scrolling_thread(spec):
    clip = load(spec("rows = 4\n" + BUBBLES))
    thread = layout.build(clip)
    typed = len(thread.blocks) + 1  # the composer's frame, then the message typed into it
    out = drawn(clip, chat_svg)
    end = out.index("</g></g></g>")  # the end of the scrolling thread
    scrolling, composer = out[out.index('class="a scroll"') : end], out[end:]
    assert f"zt-x-b{typed}" in composer and f"zt-x-b{typed}" not in scrolling
    assert ">Message…</text>" in composer and f'fill="{THEME["blue"]}"/>' in composer  # the field and its button
    # It's typed behind covers the colour of the field, then goes when the bubble, the colour of the button, comes.
    assert '<g class="a transient" style="animation-name:zt-x-b' + str(typed) in composer
    assert re.search(rf'<clipPath id="zt-x-clip{typed}">.*fill="{THEME["bg"]}"/></g>', composer)
    assert re.search(rf'fill="{THEME["blue"]}"/><text [^>]*fill="{THEME["bg"]}">Add a demo', scrolling)
    page = drawn(clip, chat_html)
    screen = ElementTree.fromstring(page[: page.index("<style>")]).find("div[@class='zt-x-screen']")
    assert screen is not None
    view, *rest = screen
    names = [block.get("style") for block in rest]
    assert view.get("class") == "zt-x-view" and names == [
        f"animation-name:zt-x-b{typed - 1}",
        f"animation-name:zt-x-b{typed}",
    ]


def test_each_style_has_its_renderer_and_each_suffix_its_format(spec):
    panel = load(spec('out = ["a.svg", "b.html"]\n' + SPEC))
    outputs = render.outputs(panel)
    assert outputs == {
        panel.out[0]: chat_svg.render(panel, layout.build(panel), "zt-a"),
        panel.out[1]: chat_html.render(panel, layout.build(panel), "zt-b"),
    }
    bubbles = load(spec(BUBBLES, "bubbles.toml"))
    (built,) = render.outputs(bubbles).values()
    assert built == chat_svg.render(bubbles, layout.build(bubbles), "zt-bubbles")
    terminal = load(spec(SPEC.replace('style = "panel"', ""), "terminal.toml"))
    (built,) = render.outputs(terminal).values()
    assert 'lengthAdjust="spacingAndGlyphs"' in built and 'class="s"' not in built
