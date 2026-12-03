# Implementation Plan: zoetty 0.1.0

Status: approved (2026-11-05)
Spec: [specs/SPEC.md](../specs/SPEC.md)
Tasks: [tasks/todo.md](todo.md)

## Overview

Turn the `termclip` prototype (a single script that rendered the paulrun and clientele clips) into a packaged CLI with paulrun's layout and standards. The prototype's renderers are proven; the work is splitting them into tested modules, adding `record`, `build`, `check` and `init`, and documenting it with clips zoetty makes itself.

## Architecture decisions

- **One data model, two renderers.** `clip.load(path) -> Clip` validates the TOML. `timeline.lines(clip) -> list[Line]` turns runs or steps into timed lines (each a list of styled `Segment`s, with optional typing and caret). `svg.render(clip, lines, name)` and `html.render(clip, lines, name)` only ever see `Line`s.
- **Names come from the output file.** Keyframe and class prefixes are derived from the output file's stem, so HTML fragments can share a page and builds stay deterministic.
- **Captures are markup-free ANSI files.** `record` writes exactly what the pty produced. `ansi.to_markup` converts at build time, so a converter fix improves every clip without re-recording.
- **Recording is plain functions over a pty.** `record.run(command, cwd, env, cols, rows, input, timeout) -> Result(exit_code, output)`. The CLI loops over runs and writes files. Tests run real `printf`/`sh` commands.
- **The CLI owns the terminal.** Only `cli.py` imports click and rich (import-linter contract), the same as paulrun.

## Dependency graph

```
scaffold (1) ── markup (2) ── ansi (3) ── clip loading (4) ── timeline (5) ─┬─ svg (6) ─┬─ build/check/init (8) ── docs + dogfood (10) ── release runbook (11)
                                                                           └─ html (7) ─┘        │
                                                                                       record (9) ┘
```

## Task list

Full task bodies are in [todo.md](todo.md).

1. Package skeleton, tooling, CI, `zoetty --version`
2. Markup parser
3. ANSI to markup
4. Clip spec loading and validation
5. Timeline: runs and steps to timed lines, scrolling
6. SVG renderer
7. HTML renderer
8. `init`, `build`, `check`
9. `record`
10. Docs site, examples, README with dogfood clips and agent prompt
11. `PUBLISHING.md` runbook, changelog, final checks

## Risks

- **pty behaviour differs on macOS.** Keep recording to `pty.openpty` + `subprocess`, which both support; CI only runs Linux, so note it in the docs if anything differs.
- **Font metrics in SVG.** Already handled by `textLength` per run; wide characters (emoji) may sit slightly off. Documented as a known limitation.

## Play once, pause and replay

Status: approved (2026-11-22). Tasks 12-15 in [todo.md](todo.md#play-once-pause-and-replay).

People want to read the end of a clip. Three spec additions, one commit each, docs in the same commit:

1. **`loop`** (`true` default, `false` = once, N = N times). Non-looping animations use `animation-iteration-count:N` with `fill-mode:forwards`. The fade plays only N-1 times with no fill, so the last play ends on the full final frame. The final caret's keyframes end visible instead of hidden.
2. **`pause_on_hover`** (default `false`). `animation-play-state:paused` on hover of the screen and on `:focus-visible` within the clip. In HTML it's scoped to the screen so hovering the replay button doesn't freeze the clip.
3. **HTML replay button**, only when `loop` isn't `true`. Hidden until `N * duration`, via an animation with that delay. `.zt:has(.replay:active)` sets `animation:none` on everything, button included; on release every animation restarts. `role="img"` moves to the screen so the button isn't hidden inside an image.
4. **SVG replay is docs only**: wrap the image in a link to itself. An `<img>` gets no events, and its animation starts on page load.

Defaults build byte-for-byte as before, so existing clips don't go stale.

Risk: `:active` on iOS Safari is unreliable without JS. Checked in Chromium only; noted in the docs. Fallback if it misbehaves: a checkbox toggling between two copies of the keyframes.

## Theme presets

Status: approved (2026-11-22). Tasks 16-18 in [todo.md](todo.md#theme-presets).

People want their clips to match their terminal. `[theme]` already holds the nine colours both renderers use, so a preset is a named copy of that table:

- `theme = "dracula"` picks a preset; `[theme]` with `name = "dracula"` picks one and changes some colours. A table without `name` works as before, so existing clips don't go stale.
- 17 presets in `zoetty/themes.py`, taken from Ghostty's bundled themes (iTerm2-Color-Schemes): `background`/`foreground` become `bg`/`fg`, palette 1-6 the six colours. Ghostty has no window bar colour, so `bar` is each theme's own darker surface (Catppuccin's mantle, Dracula's `#21222c`).
- `zoetty themes` lists the presets with swatches; `zoetty themes NAME` prints that preset as a `[theme]` table to paste and edit.
- A Themes docs page: a gallery clip per preset, the default theme as a `[theme]` table, and the HTML fragment's CSS variables and classes, so people and agents can restyle a clip from the page's CSS. All tested against the code.

## Chat clips

Status: approved (2026-12-03). Spec, mocks and tasks 19-30: [specs/CHAT.md](../specs/CHAT.md). Release: 0.3.0.

`[[message]]` specs render conversations with an assistant or agent in three styles: `terminal`, `panel` and `bubbles`. Phase 1 compiles `terminal` style to the existing `Line`s, so the schema, recording, `expect` and markdown ship with no renderer changes. Phase 2 adds a block layout and chat renderers for `panel` and `bubbles`, with committed sans glyph widths so text fits without web fonts.
