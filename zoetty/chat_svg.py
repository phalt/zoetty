"""Render a chat thread as one animated SVG, for anywhere that takes an image (READMEs, PyPI)."""

from html import escape

from zoetty import metrics, svg, themes
from zoetty.clip import Clip
from zoetty.layout import SIZE, Block, Row, Thread
from zoetty.timeline import percent

# Sans rows only stretch their spacing to fit, so glyphs keep their shape. Monospace matches the grid renderer.
ADJUST = {"sans": "spacing", "mono": "spacingAndGlyphs"}
STYLE = {"bold": ' font-weight="700"', "italic": ' font-style="italic"', "dim": ' opacity=".55"'}


def px(value: float) -> str:
    """A length to a tenth of a pixel, without trailing zeros."""
    return f"{round(value, 1):g}"


def _row(row: Row, colours: dict[str, str]) -> str:
    """A row's texts, each pinned to its measured width, on one baseline."""
    baseline = row.y + row.height / 2 + 0.35 * SIZE[row.font]
    return "".join(
        f'<text class="{text.font[0]}" x="{px(text.x)}" y="{px(baseline)}" textLength="{px(text.width)}"'
        f' lengthAdjust="{ADJUST[text.font]}" fill="{colours[text.colour]}"'
        f"{''.join(STYLE[style] for style in text.styles)}>{escape(text.text)}</text>"
        for text in row.texts
        if text.text.strip()
    )


def _block(block: Block, index: int, thread: Thread, name: str, colours: dict[str, str], css: list[str]) -> str:
    """A block's group, shown from its time. Covers that stream its rows in live inside it, clipped to their rows."""
    css.append(thread.shown(f"{name}-b{index}", block.at, block.until))
    parts = []
    for box in block.boxes:
        stroke = f' stroke="{colours[box.stroke]}"' if box.stroke else ""
        parts.append(
            f'<rect x="{px(box.x)}" y="{px(box.y)}" width="{px(box.width)}" height="{px(box.height)}"'
            f' rx="{px(box.radius)}" fill="{colours[box.fill] if box.fill else "none"}"{stroke}/>'
        )
    for dot in block.dots:
        motion = f' class="{dot.motion}"' if dot.motion else ""
        delay = f' style="animation-delay:{dot.delay:g}s"' if dot.delay else ""
        parts.append(
            f'<circle{motion}{delay} cx="{px(dot.x)}" cy="{px(dot.y)}" r="{px(dot.radius)}" fill="{colours[dot.colour]}"/>'
        )
    parts += [_row(row, colours) for row in block.rows]
    clips, covers = [], []
    for number, row in enumerate(block.rows):
        if not row.reveal:
            continue
        left = row.texts[0].x - 1
        across = row.texts[-1].x + row.texts[-1].width + 1 - left
        animation = f"{name}-c{index}-{number}"
        *steps, (end, _) = row.reveal
        moves = "".join(f"{percent(at, thread.duration)}{{transform:translateX({px(x - left)}px)}}" for at, x in steps)
        css.append(
            f"@keyframes {animation}{{0%{{transform:translateX(0)}}{moves}"
            f"{percent(end, thread.duration)},100%{{transform:translateX({px(across)}px)}}}}"
        )
        shape = f'x="{px(left)}" y="{px(row.y)}" width="{px(across)}" height="{px(row.height)}"'
        clips.append(f"<rect {shape}/>")
        covers.append(
            f'<g class="a cover" style="animation-name:{animation}"><rect {shape} fill="{colours[row.cover]}"/></g>'
        )
    if covers:
        parts.append(
            f'<clipPath id="{name}-clip{index}">{"".join(clips)}</clipPath>'
            f'<g clip-path="url(#{name}-clip{index})">{"".join(covers)}</g>'
        )
    transient = " transient" if block.until is not None else ""
    return f'<g class="a{transient}" style="animation-name:{name}-b{index}">{"".join(parts)}</g>'


def render(clip: Clip, thread: Thread, name: str) -> str:
    """The thread as an SVG document.

    Rows are pinned with textLength to the widths zoetty measured, so any fallback font fits
    (an <img> can't load web fonts). A reply streams in behind covers in the colour of the
    surface under each row, which slide right a word at a time.
    """
    colours = clip.theme | themes.surfaces(clip.theme)
    total = thread.duration
    bar = svg.BAR if clip.chrome else 0
    width, height = thread.width, thread.height + bar
    css: list[str] = []
    blocks = [_block(block, index, thread, name, colours, css) for index, block in enumerate(thread.blocks)]
    composer = [
        _block(block, index, thread, name, colours, css)
        for index, block in enumerate(thread.composer, len(thread.blocks))
    ]
    css.append(thread.scrolls(name, lambda length: f"{px(length)}px"))
    css.append(thread.fades(name))
    label = escape(clip.label)
    chrome = svg.title_bar(clip, width, ' class="s"') if clip.chrome else ""
    focus = pause = ""
    if clip.pause_on_hover:  # only when the SVG is inline: an <img> gets no pointer or focus
        focus = ' tabindex="0"'
        pause = "\nsvg:hover .a,svg:focus .a{animation-play-state:paused}"
    newline = "\n"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{px(height)}" viewBox="0 0 {width} {px(height)}" role="img" aria-label="{label}"{focus}>
<title>{label}</title>
<style>
.s{{font-family:{metrics.STACK};font-size:{SIZE["sans"]}px;white-space:pre}}
.m{{font-family:{svg.FONTS};font-size:{SIZE["mono"]}px;white-space:pre}}
.a{{animation-duration:{total}s;animation-iteration-count:{thread.iterations};animation-timing-function:step-end}}
.pulse{{animation:{name}-pulse 1.2s ease-in-out infinite}}
.blink{{animation:{name}-blink 1s step-end infinite}}
@keyframes {name}-pulse{{0%,100%{{opacity:.25}}50%{{opacity:1}}}}
@keyframes {name}-blink{{50%{{opacity:.25}}}}
{newline.join(css)}{pause}
@media (prefers-reduced-motion:reduce){{.a,.pulse,.blink{{animation:none!important}}.cover,.transient{{display:none}}.scroll{{transform:translateY(-{px(thread.last)}px)}}}}
</style>
<rect width="{width}" height="{px(height)}" rx="10" fill="{colours["bg"]}"/>
{chrome}
<g transform="translate(0 {bar})">
<clipPath id="{name}-view"><rect x="0" y="{px(thread.top)}" width="{width}" height="{px(thread.view)}"/></clipPath>
<g clip-path="url(#{name}-view)"><g class="a" style="{thread.fading(name)}"><g class="a scroll" style="animation-name:{name}-scroll">
{newline.join(blocks)}
</g></g></g>
<g class="a" style="{thread.fading(name)}">{"".join(composer)}</g>
</g>
</svg>
"""
