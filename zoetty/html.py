"""Render a clip as an HTML fragment (a <div> and a <style>) for pages you control."""

from html import escape
from typing import NamedTuple

from zoetty.clip import Clip
from zoetty.timeline import Playback, Timeline, percent

FONTS = 'ui-monospace,"JetBrains Mono","SF Mono",Menlo,Consolas,monospace'
BAR_CSS = (
    ".{n}-bar{{display:flex;align-items:center;gap:.45em;padding:.6em .9em;background:var(--bar)}}\n"
    ".{n}-bar span{{width:.8em;height:.8em;border-radius:50%;background:var(--fg);opacity:.3}}\n"
    ".{n}-bar b{{flex:1;text-align:center;font-weight:400;opacity:.5;margin-right:3em}}"
)


class Controls(NamedTuple):
    """Where a clip's image role goes, and its replay button and the CSS for pausing and replaying."""

    outer: str  # attributes of the clip's outer <div>
    screen: str  # attributes of its screen
    replay: str  # the replay button
    css: str
    still: str  # CSS for reduced motion


def window(clip: Clip, playback: Playback, n: str) -> tuple[str, Controls]:
    """The window bar, and the controls around the screen, that every HTML clip shares."""
    bar = ""
    if clip.chrome:
        bar = f'<div class="{n}-bar"><span></span><span></span><span></span><b>{escape(clip.title)}</b></div>\n'
    image = f' role="img" aria-label="{escape(clip.label)}"'
    outer, screen, replay, extra, still = image, "", "", "", ""
    if clip.pause_on_hover or playback.plays is not None:
        # The screen is the image, so a focusable screen or a replay button beside it stays reachable.
        outer, screen = "", image
    if clip.pause_on_hover:  # everything pauses, the replay button's timer included
        screen += ' tabindex="0"'
        extra += f"\n.{n}:has(.{n}-screen:hover) *,.{n}:has(.{n}-screen:focus) *{{animation-play-state:paused}}"
    if playback.plays is not None:
        # Shown once every play is done. Holding it removes every animation; letting go restarts them all.
        done = round(playback.plays * playback.duration, 3)
        replay = f'\n<button type="button" class="{n}-replay"><span aria-hidden="true">↻</span> Replay</button>'
        extra += (
            f"\n.{n}{{position:relative}}"
            f".{n}-replay{{visibility:hidden;animation:{n}-done 0s {done:g}s forwards;"
            "position:absolute;top:.3em;right:.6em;font:inherit;font-size:.85em;color:var(--fg);"
            "background:var(--bg);border:0;border-radius:.4em;padding:.15em .6em;cursor:pointer;opacity:.75}"
            f".{n}-replay:hover,.{n}-replay:focus-visible{{opacity:1}}.{n}-replay:focus-visible{{visibility:visible}}"
            f"\n@keyframes {n}-done{{to{{visibility:visible}}}}"
            f"\n.{n}:has(.{n}-replay:active) *{{animation-name:none!important}}"
        )
        still = f".{n}-replay{{display:none}}"
    return bar, Controls(outer, screen, replay, extra, still)


def render(clip: Clip, timeline: Timeline, name: str) -> str:
    """The clip as an HTML fragment.

    Text is real, selectable text. Every class and keyframe is prefixed with `name`, so
    several clips can share a page.
    """
    total = timeline.duration
    css: list[str] = []
    body: list[str] = []
    n = name

    held = False
    for index, line in enumerate(timeline.lines):
        css.append(timeline.shown(f"{n}-l{index}", line.at))
        parts = []
        clock = line.at
        caret = ""
        if line.caret_until is not None:
            caret = f'<span class="{n}-caret" style="animation-name:{n}-k{index}"><i></i></span>'
        for position, segment in enumerate(line.segments):
            classes = " ".join(f"{n}-{style}" for style in segment.styles)
            text = escape(segment.text)
            if segment.typing is not None:
                length = len(segment.text)
                typed = ""
                if length:
                    animation = f"{n}-t{index}-{position}"
                    start = clock + segment.delay
                    end = start + segment.typing
                    css.append(
                        f"@keyframes {animation}{{0%,{percent(start, total)}"
                        f"{{width:0;animation-timing-function:steps({length},end)}}"
                        f"{percent(end, total)},100%{{width:{length}ch}}}}"
                    )
                    typed = f'<span class="{n}-type {classes}" style="animation-name:{animation}">{text}</span>'
                    clock = end
                if line.followed(position):  # held at its full width, so the text after it stays put
                    inside = position == line.caret_after  # the caret follows the typing, inside the hold
                    parts.append(
                        f'<span class="{n}-hold" style="width:{length}ch">{typed}{caret if inside else ""}</span>'
                    )
                    caret = "" if inside else caret
                    held = True
                else:
                    parts.append(typed)
            elif classes:
                parts.append(f'<span class="{classes}">{text}</span>')
            else:
                parts.append(text)
        if line.caret_until is not None:
            css.append(timeline.caret(n, index, line.caret_until))
            parts.append(caret)
        body.append(f'<div class="{n}-ln" style="animation-name:{n}-l{index}">{"".join(parts) or "&nbsp;"}</div>')

    stops = "".join(
        f"{percent(at, total)}{{transform:translateY(-{rows * 1.5:g}em)}}" for at, rows in timeline.scroll()
    )
    last = max(len(timeline.lines) - timeline.rows, 0) * 1.5
    css.append(
        f"@keyframes {n}-scroll{{0%{{transform:translateY(0)}}{stops}100%{{transform:translateY(-{last:g}em)}}}}"
    )
    css.append(timeline.fades(n))
    if held:
        css.append(f".{n}-hold{{display:inline-block;vertical-align:bottom}}")

    theme = "".join(f"--{key}:{value};" for key, value in clip.theme.items())
    colours = "".join(f".{n}-{c}{{color:var(--{c})}}" for c in ("blue", "green", "yellow", "red", "cyan", "magenta"))
    bar, (outer, screen, replay, extra, still) = window(clip, timeline, n)
    newline = "\n"
    return f"""<div class="{n}"{outer}>
{bar}<div class="{n}-screen"{screen} style="{timeline.fading(n)}"><div class="{n}-view"><div class="{n}-body" style="animation-name:{n}-scroll">{"".join(body)}</div></div></div>{replay}
</div>
<style>
.{n}{{{theme}font:clamp(9px,1.6vw,14px)/1.5 {FONTS};background:var(--bg);color:var(--fg);border-radius:10px;overflow:hidden;width:min(100%,calc({clip.cols}ch + 3em));box-shadow:0 10px 30px #0006;text-align:left;margin:1.5em 0}}
{BAR_CSS.format(n=n)}
.{n}-screen{{padding:1em 1.5em 1.2em}}
.{n}-view{{height:{timeline.rows * 1.5:g}em;overflow:hidden}}
.{n}-screen,.{n}-body,.{n}-ln,.{n}-type,.{n}-caret{{animation-duration:{total}s;animation-iteration-count:{timeline.iterations};animation-timing-function:step-end}}
.{n}-ln{{white-space:pre;opacity:0}}
.{n}-type{{display:inline-block;vertical-align:bottom;overflow:hidden;width:0}}
.{n}-caret{{opacity:0}}
.{n}-caret i{{display:inline-block;width:.6em;height:1.15em;vertical-align:-.2em;background:var(--fg);animation:{n}-blink 1s step-end infinite}}
@keyframes {n}-blink{{50%{{opacity:0}}}}
.{n}-dim{{opacity:.55}}.{n}-bold{{font-weight:700}}.{n}-italic{{font-style:italic}}{colours}
{newline.join(css)}{extra}
@media (prefers-reduced-motion:reduce){{.{n} *{{animation:none!important}}.{n}-ln{{opacity:1}}.{n}-type{{width:auto}}.{n}-caret{{display:none}}.{n}-body{{transform:translateY(-{last:g}em)}}{still}}}
</style>
"""
