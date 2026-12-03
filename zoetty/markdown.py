"""Turn the markdown in chat messages into blocks of styled text.

The subset assistants write most: paragraphs, `**bold**`, `*italic*`, `` `code` ``,
fenced code blocks, `-` and `1.` list items, and `#` headings. Anything else is shown
as written. Inline code is styled `code`, which layouts turn into a colour.
"""

import re
from dataclasses import dataclass
from typing import Literal

from zoetty.markup import Segment

Kind = Literal["paragraph", "heading", "item", "code"]

_FENCE = "```"
_HEADING = re.compile(r"#{1,6} +(.*)")
_ITEM = re.compile(r"( *(?:-|\d+\.) +)(.*)")
_INLINE = re.compile(r"`([^`]+)`|\*\*(\S(?:.*?\S)?)\*\*(?!\*)|\*([^\s*](?:.*?[^\s*])?)\*")


@dataclass(frozen=True)
class Block:
    """A paragraph, heading, list item or code block.

    An item's `marker` is its "- " or "1. ", indent included. A code block's one segment
    holds its lines exactly, joined by newlines.
    """

    kind: Kind
    segments: list[Segment]
    marker: str = ""


def _inline(text: str, styles: tuple[str, ...] = ()) -> list[Segment]:
    segments: list[Segment] = []
    position = 0
    for match in _INLINE.finditer(text):
        if match.start() > position:
            segments.append(Segment(text[position : match.start()], styles))
        code, bold, italic = match.groups()
        if code is not None:
            segments.append(Segment(code, (*styles, "code")))
        else:
            style = "bold" if bold is not None else "italic"
            segments += _inline(bold or italic, styles if style in styles else (*styles, style))
        position = match.end()
    if position < len(text):
        segments.append(Segment(text[position:], styles))
    return segments


def parse(text: str) -> list[Block]:
    """The blocks of some markdown, in order."""
    blocks: list[tuple[Kind, str, list[str]]] = []
    fenced = joinable = False
    for line in text.splitlines():
        if fenced:
            fenced = not line.lstrip().startswith(_FENCE)
            if fenced:
                blocks[-1][2].append(line)
            continue
        joining, joinable = joinable, False
        if line.lstrip().startswith(_FENCE):
            blocks.append(("code", "", []))
            fenced = True
        elif heading := _HEADING.fullmatch(line):
            blocks.append(("heading", "", [heading[1]]))
        elif item := _ITEM.fullmatch(line):
            blocks.append(("item", item[1], [item[2]]))
            joinable = True
        elif line.strip():
            if joining:
                blocks[-1][2].append(line.strip())
            else:
                blocks.append(("paragraph", "", [line.strip()]))
            joinable = True
    return [
        Block(kind, [Segment("\n".join(lines))] if kind == "code" else _inline(" ".join(lines)), marker)
        for kind, marker, lines in blocks
    ]
