"""Render a chat thread as an HTML fragment (a <div> and a <style>) for pages you control."""

from html import escape

from zoetty import html, metrics, themes
from zoetty.clip import Clip
from zoetty.layout import LINE, SIZE, Block, Row, Thread
from zoetty.timeline import percent


def em(pixels: float, size: float = SIZE["sans"]) -> str:
    """A length in em of text `size` pixels high, so the whole clip scales with its font size."""
    return f"{round(pixels / size, 4):g}em"


def _row(row: Row, index: int, number: int, thread: Thread, n: str, css: list[str]) -> str:
    """A row of real, selectable text. A streamed row is clipped from the right, a word at a time."""
    classes = [f"{n}-r", *([f"{n}-m"] if row.font == "mono" else [])]
    size = SIZE[row.font]  # a monospace row's em is its own, smaller, font size
    style = f"left:{em(row.texts[0].x, size)};top:{em(row.y, size)}"
    if row.reveal:
        left, right = row.texts[0].x, row.texts[-1].x + row.texts[-1].width
        animation = f"{n}-r{index}-{number}"
        *steps, (end, _) = row.reveal
        clips = "".join(
            f"{percent(at, thread.duration)}{{clip-path:inset(0 {round((right - x) / (right - left) * 100, 2):g}% 0 0)}}"
            for at, x in steps
        )
        css.append(
            f"@keyframes {animation}{{0%{{clip-path:inset(0 100% 0 0)}}{clips}"
            f"{percent(end, thread.duration)},100%{{clip-path:none}}}}"
        )
        classes.append(f"{n}-s")
        style += f";width:{em(right - left, size)};animation-name:{animation}"
    spans = []
    for text in row.texts:
        names = [
            *([f"{n}-m"] if text.font == "mono" and row.font == "sans" else []),
            *([f"{n}-{text.colour}"] if text.colour != "fg" else []),
            *(f"{n}-{style}" for style in text.styles),
        ]
        spans.append(f'<span class="{" ".join(names)}">{escape(text.text)}</span>' if names else escape(text.text))
    return f'<div class="{" ".join(classes)}" style="{style}">{"".join(spans)}</div>'


def _block(block: Block, index: int, thread: Thread, n: str, css: list[str]) -> str:
    """A block shown from its time: its boxes, dots and rows placed in em."""
    css.append(thread.shown(f"{n}-b{index}", block.at, block.until))
    parts = []
    for box in block.boxes:
        fill = f";background:var(--{box.fill})" if box.fill else ""
        stroke = f";border:1px solid var(--{box.stroke})" if box.stroke else ""
        parts.append(
            f'<i class="{n}-x" style="left:{em(box.x)};top:{em(box.y)};width:{em(box.width)};height:{em(box.height)};'
            f'border-radius:{em(box.radius)}{fill}{stroke}"></i>'
        )
    for dot in block.dots:
        motion = f" {n}-{dot.motion}" if dot.motion else ""
        delay = f";animation-delay:{dot.delay:g}s" if dot.delay else ""
        parts.append(
            f'<i class="{n}-d{motion}" style="left:{em(dot.x - dot.radius)};top:{em(dot.y - dot.radius)};'
            f'width:{em(2 * dot.radius)};height:{em(2 * dot.radius)};background:var(--{dot.colour}){delay}"></i>'
        )
    parts += [_row(row, index, number, thread, n, css) for number, row in enumerate(block.rows) if row.texts]
    transient = f" {n}-transient" if block.until is not None else ""
    return f'<div class="{n}-b{transient}" style="animation-name:{n}-b{index}">{"".join(parts)}</div>'


def render(clip: Clip, thread: Thread, name: str) -> str:
    """The thread as an HTML fragment.

    Text is real, selectable text, laid out where zoetty measured it. Every class and keyframe is
    prefixed with `name`, so several clips can share a page.
    """
    n = name
    total = thread.duration
    colours = clip.theme | themes.surfaces(clip.theme)
    css: list[str] = []
    blocks = [_block(block, index, thread, n, css) for index, block in enumerate(thread.blocks)]
    composer = [_block(block, index, thread, n, css) for index, block in enumerate(thread.composer, len(blocks))]
    stops = "".join(f"{percent(at, total)}{{transform:translateY(-{em(shift)})}}" for at, shift in thread.scroll)
    last = em(thread.scroll[-1][1] if thread.scroll else 0)
    css.append(f"@keyframes {n}-scroll{{0%{{transform:translateY(0)}}{stops}100%{{transform:translateY(-{last})}}}}")
    css.append(thread.fades(n))
    used = {text.colour for block in [*thread.blocks, *thread.composer] for row in block.rows for text in row.texts}
    theme = "".join(f"--{key}:{value};" for key, value in colours.items())
    texts = "".join(f".{n}-{colour}{{color:var(--{colour})}}" for colour in colours if colour in used - {"fg"})
    bar, (outer, screen, replay, extra, still) = html.window(clip, thread, n)
    newline = "\n"
    return f"""<div class="{n}"{outer}>
{bar}<div class="{n}-screen"{screen} style="{thread.fading(n)}"><div class="{n}-view"><div class="{n}-body" style="animation-name:{n}-scroll">{"".join(blocks)}</div></div>{"".join(composer)}</div>{replay}
</div>
<style>
.{n}{{{theme}font:clamp(9px,1.6vw,14px)/{LINE["sans"] / SIZE["sans"]:g} {metrics.STACK};background:var(--bg);color:var(--fg);border-radius:10px;overflow:hidden;width:min(100%,{em(thread.width)});box-shadow:0 10px 30px #0006;text-align:left;margin:1.5em 0}}
{html.BAR_CSS.format(n=n)}
.{n}-screen{{position:relative;height:{em(thread.height)}}}
.{n}-view{{position:absolute;left:0;right:0;top:{em(thread.top)};height:{em(thread.view)};overflow:hidden}}
.{n}-body{{position:absolute;left:0;right:0;top:-{em(thread.top)}}}
.{n}-screen,.{n}-body,.{n}-b,.{n}-s{{animation-duration:{total}s;animation-iteration-count:{thread.iterations};animation-timing-function:step-end}}
.{n}-x,.{n}-d,.{n}-r{{position:absolute}}.{n}-x{{box-sizing:border-box}}.{n}-d{{border-radius:50%}}
.{n}-r{{white-space:pre}}.{n}-m{{font-family:{html.FONTS};font-size:{round(SIZE["mono"] / SIZE["sans"], 4):g}em}}.{n}-r.{n}-m{{line-height:{round(LINE["mono"] / SIZE["mono"], 4):g}}}
.{n}-pulse{{animation:{n}-pulse 1.2s ease-in-out infinite}}.{n}-blink{{animation:{n}-blink 1s step-end infinite}}
@keyframes {n}-pulse{{0%,100%{{opacity:.25}}50%{{opacity:1}}}}
@keyframes {n}-blink{{50%{{opacity:.25}}}}
.{n}-dim{{opacity:.55}}.{n}-bold{{font-weight:700}}.{n}-italic{{font-style:italic}}{texts}
{newline.join(css)}{extra}
@media (prefers-reduced-motion:reduce){{.{n} *{{animation:none!important}}.{n}-transient{{display:none}}.{n}-body{{transform:translateY(-{last})}}{still}}}
</style>
"""
