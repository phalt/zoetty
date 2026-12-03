# Change log

## 0.3.0

- Chat clips show a conversation with an AI assistant or coding agent, built from `[[message]]` entries.
- `style` draws a chat clip as a coding agent in a terminal (`terminal`), an agent panel in an editor (`panel`) or a chat app (`bubbles`).
- Assistant replies are markdown, and stream in after a thinking indicator.
- `zoetty record` records tool messages the way it records runs, and saves a real reply from an assistant message's `exec` command, such as `claude -p`.
- `expect` makes `zoetty record` and `zoetty check` fail when a message drops a phrase the clip relies on.
- `panel` and `bubbles` wrap their sans text by committed glyph widths, so it fits in whatever font the viewer has.
- Typed text in a terminal clip can have more text after it on the same line.
- A chat clips page in the docs shows every style in a dark and a light theme.
- Terminal clips with `[[run]]` and `[[step]]` build exactly as before.

## 0.2.0

- `loop = false` plays a clip once and `loop = 3` plays it three times, and then it stays on its final frame.
- `pause_on_hover = true` pauses an HTML clip or inline SVG while the pointer is over it or it has focus.
- HTML clips that stop show a CSS-only replay button once they finish.
- `theme = "dracula"` picks one of 17 presets from Ghostty's themes, and `[theme]` with `name = "dracula"` changes some of its colours.
- `zoetty themes` lists the presets, and `zoetty themes NAME` prints one as a `[theme]` table to paste and edit.
- A themes page in the docs lists every preset, the default colours, and the CSS variables and classes for restyling HTML clips.

## 0.1.0

- The first release has four commands: `zoetty init`, `record`, `build` and `check`.
- Clip specs are TOML, with `[[run]]` sessions of recorded or hand-written output, or hand-timed `[[step]]`s.
- `zoetty record` runs commands in a pseudo-terminal the size of the clip, keeps their colours, types `input` after each prompt and ends with Ctrl-D.
- `zoetty build` writes SVG for READMEs and other places that take images, and HTML fragments that can share one docs page.
- Long output wraps at `cols` and scrolls past `rows`, and clips support `[theme]` colours, optional window chrome and reduced motion.
