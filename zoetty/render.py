"""Draw a clip: its style picks the layout and renderers, and each output file's suffix picks the format."""

from pathlib import Path

from zoetty import chat_html, chat_svg, html, layout, svg, timeline
from zoetty.clip import Clip


def outputs(clip: Clip) -> dict[Path, str]:
    """What each of the clip's output files should contain. Raises MissingCapture."""
    if clip.style in layout.LOOKS:
        thread = layout.build(clip)
        chat = {".svg": chat_svg.render, ".html": chat_html.render}
        return {out: chat[out.suffix](clip, thread, timeline.name(out)) for out in clip.out}
    lines = timeline.build(clip)
    grid = {".svg": svg.render, ".html": html.render}
    return {out: grid[out.suffix](clip, lines, timeline.name(out)) for out in clip.out}
