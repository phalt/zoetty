# Change log

## 0.3.0

- Chat clips: a spec with `[[message]]` entries shows a conversation with an AI assistant or coding agent, with `user`, `assistant` and `tool` messages. Terminal clips with `[[run]]` and `[[step]]` build exactly as before.
- Three chat styles: `style = "terminal"` for a terminal coding agent, `"panel"` for an editor's agent panel with a card per tool call, and `"bubbles"` for a chat app with a composer. Every theme preset works with all three.
- Assistant replies are markdown, and stream in after a thinking indicator. Tool cards show a running dot, then their output and a tick, or a cross with `status = "error"`.
- `zoetty record` records tool messages the way it records runs. It runs an assistant message's `exec`, such as `claude -p` or `llm`, with the last user message on stdin, and saves the reply. zoetty never calls a model itself.
- `expect` lists phrases a message must contain. `zoetty record` fails when a new recording drops one, and `zoetty check` fails when a committed reply or `text` drops one.
- Sans text in `panel` and `bubbles` is wrapped with committed glyph widths and pinned with `textLength`, so it fits whatever font the viewer falls back to.
- A typed run in a terminal clip can have text after it on the same line.
- A chat clips docs page, with every style in a dark and a light theme.

## 0.2.0

- `loop = false` plays a clip once and `loop = 3` plays it three times, then it stays on its final frame so people can read the end.
- `pause_on_hover = true` pauses an HTML clip or inline SVG while the pointer is over it or it has focus.
- HTML clips that stop show a CSS-only replay button once they finish.
- 17 theme presets from Ghostty's themes, such as Catppuccin, Dracula, Monokai, Nord, Gruvbox and Solarized: `theme = "dracula"`, or `[theme]` with `name = "dracula"` to change some of its colours.
- `zoetty themes` lists the presets; `zoetty themes NAME` prints one as a `[theme]` table to paste and edit.
- A themes page in the docs: every preset, the default colours, and the CSS variables and classes for restyling HTML clips from your own stylesheet.

## 0.1.0

The first release.

- `zoetty init`, `record`, `build` and `check`.
- Clip specs in TOML: `[[run]]` sessions with recorded or hand-written output, or hand-timed `[[step]]`s.
- `zoetty record` runs commands in a pseudo-terminal the size of the clip, keeps their colours, types `input` after each prompt and ends with Ctrl-D.
- SVG output for READMEs and anywhere that takes images; HTML fragments for docs sites, safe to put several on one page.
- Long output wraps at `cols` and scrolls past `rows`. `[theme]` colours, optional window chrome, and reduced-motion support.
