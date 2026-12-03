# Spec: chat clips

Status: proposed (2026-12-03), needs sign-off. This changes the spec format, so it sits under "Ask first" in [SPEC.md](SPEC.md#boundaries).

## Objective

zoetty clips show terminal sessions. Chat clips show a conversation with an AI assistant or coding agent: user messages, streamed assistant replies, and agent tool calls with their output. They are built from a TOML spec, recorded for real where possible, rendered to SVG and HTML, and kept fresh by `zoetty check`, the same as terminal clips.

**Why:** more and more READMEs demo tools by showing an agent using them (an MCP server, a CLI an agent drives, a prompt library). Those demos are screenshots or GIFs today, and they go stale for the same reason terminal GIFs do.

### User stories

- As Paul, I write a `[[message]]` spec and `zoetty build` renders it as a chat window.
- As Paul, I give a tool message an `output` file, and `zoetty record` runs the command for real and saves what it printed, the same as a `[[run]]`.
- As Paul, I give an assistant message an `exec` command such as `claude -p` or `llm`, and `zoetty record` saves the model's real reply.
- As Paul, I list phrases an assistant reply must contain, and `record` and `check` fail when a reply doesn't contain them.

## Mock designs

Three styles from one schema. They are hand-built mocks with the real theme colours and the real timing model, not renderer output. Open them on GitHub to see them animate.

| `style` | Mock | Look | Text |
|---|---|---|---|
| `terminal` | [chat-terminal.svg](chat-mocks/chat-terminal.svg) | A terminal coding agent: prompt box, bullets, indented tool results | Monospace, the existing grid |
| `panel` | [chat-panel.svg](chat-mocks/chat-panel.svg) | An IDE agent panel: user box, assistant prose, a card per tool call with a running dot that turns into a check | Sans prose, monospace cards |
| `bubbles` | [chat-bubbles.svg](chat-mocks/chat-bubbles.svg) | A chat app: right-hand user bubbles typed into a composer, left-hand assistant bubbles, code blocks | Sans, monospace code |

![terminal](chat-mocks/chat-terminal.svg)
![panel](chat-mocks/chat-panel.svg)
![bubbles](chat-mocks/chat-bubbles.svg)

Animation, shared by all three:

- User messages are typed: into the composer in `bubbles` and `terminal`, all at once in `panel`.
- Assistant messages show a pulsing three-dot indicator for `think` seconds, then stream in a few characters at a time. The terminal clips' typing cover does this, at token-sized steps.
- Tool messages show their header with a running dot, then the output lands all at once after `run` seconds and the dot becomes a check, or a cross when `status = "error"`.
- The thread scrolls once it passes `rows`. Fade, `loop`, `pause_on_hover`, the replay button and reduced motion work as they do now.

## Clip spec format

A spec gives `[[run]]`, `[[step]]` or `[[message]]`, only one of them. Every top-level key keeps its meaning. Two are new.

```toml
title = "Assistant"                  # window bar
label = "A user asks how to keep a README demo fresh and the assistant answers"
style = "panel"                      # new: terminal | panel | bubbles. Only with [[message]]. Default terminal
cols = 64                            # width in characters, as now
rows = 18                            # visible rows; the thread scrolls past this
stream_speed = 90                    # new: assistant characters per second
theme = "catppuccin-mocha"           # every preset works: user bubbles use blue, the assistant dot magenta, cards bar

[record]                             # unchanged
cwd = "."

[[message]]
role = "user"
text = "Add a demo clip of our CLI to the README and keep it checked in CI."

[[message]]
role = "assistant"
text = "I'll write a starter clip, build it, embed it, then check it."

[[message]]
role = "tool"
name = "Bash"                        # card title
cmd = "zoetty init docs/clips/demo.toml"     # card header, and what `record` runs
output = "captures/init.ansi"        # recorded for real, as with [[run]]

[[message]]
role = "tool"
name = "Edit"
cmd = "README.md"
lines = ["  ## Quick start", "[green]+ ![demo](docs/clips/demo.svg)[/]"]

[[message]]
role = "assistant"
exec = "claude -p"                   # `record` pipes the conversation so far to this, and saves stdout
output = "captures/answer.md"
expect = ["zoetty check"]            # `record` and `check` fail if the reply doesn't contain these
```

Keys each role allows (everything is optional unless marked):

| Key | user | assistant | tool | Meaning |
|---|---|---|---|---|
| `text` | required | yes | | Markdown (subset below) |
| `output` | | yes | yes | Capture file: `.md` for assistant, `.ansi` for tool |
| `lines` | | | yes | Output written by hand in zoetty markup |
| `exec` | | yes | yes | What `record` runs. Tool default: `cmd`. Assistant: required with `output` |
| `name`, `cmd` | | | `name` required | Card title and header line |
| `input`, `record` | | | yes | As on `[[run]]` |
| `status` | | | yes | `ok` (default) or `error` |
| `expect` | | yes | yes | Strings the text or capture must contain |
| `think` | | yes | | Seconds of the thinking indicator. Default 1.0 |
| `run` | | | yes | Seconds the tool shows as running. Default 0.8 |
| `pause` | yes | yes | yes | Seconds after the message. Default 0.6 |

- An assistant message has `text` or `output`, not both. A tool message has at most one of `output` and `lines`.
- `record` runs an assistant `exec` with the conversation so far on stdin, as plain text, one `User:`, `Assistant:` or `Tool:` block per earlier message. zoetty never calls a model itself: the command does, with the user's own credentials. Nothing changes at build time, which still needs no network.
- Markdown subset for `text` and `.md` captures: paragraphs, `**bold**`, `*italic*`, `` `code` ``, fenced code blocks, `-` and `1.` lists, and headings, which render as bold. Anything else is shown as written. `markdown.py` converts it at build time, the way `ansi.py` converts captures, so a converter fix improves every clip without re-recording.

## What "kept honest" means for chat

- **Tool output is real.** Tool messages record the way runs do. The README check catches a stale clip without the tool installed.
- **Assistant replies are real but not reproducible.** A model gives a different answer each time, so `check` can't re-run it. The capture is committed and `check` compares the build against it, as now.
- **`expect` keeps re-records on message.** A re-record fails when the new reply drops a phrase the clip relies on, such as the command name. `check` also tests committed captures against `expect`, so an edit that breaks the claim fails CI.

## Design

Two shapes considered:

| | A: messages become `Line`s | B: messages become positioned blocks |
|---|---|---|
| Model | Each message compiles to timed rows on the existing grid | A layout pass turns messages into `Block`s: a rectangle with a fill, a font, and timed rows of segments placed inside it |
| Renderers | Existing `svg.py` and `html.py`, unchanged | New chat renderers for SVG and HTML |
| Styles | `terminal` only | `panel` and `bubbles` |

Pick both, in order. `terminal` uses shape A, and `panel` and `bubbles` use shape B. Phase 1 ships the whole schema, recording, `expect` and markdown through shape A with no renderer changes. Phase 2 adds shape B.

Data shapes:

```python
Role = Literal["user", "assistant", "tool"]

@dataclass(frozen=True)
class Message:
    role: Role
    text: str | None = None          # markdown
    output: Path | None = None
    lines: list[str] | None = None
    exec: str | None = None
    name: str | None = None
    cmd: str | None = None
    input: str | None = None
    record: bool = True
    status: Literal["ok", "error"] = "ok"
    expect: list[str] = field(default_factory=list)
    think: float = 1.0
    run: float = 0.8
    pause: float = 0.6

@dataclass(frozen=True)
class Block:                          # phase 2
    at: float                         # when it appears
    x: float; y: float; width: float; height: float
    fill: str | None                  # bubble, card, or None for prose
    radius: float
    rows: list[Row]                   # each: x, y, font, segments, stream (start, end) or None
```

- Validation keeps `clip.py`'s table style: one allowed-keys table per role, looked up by `role`, instead of branches per role.
- Layout per style is a table of measurements (padding, gap, radius, alignment, which surface each role sits on), not a branch per style.

### Sans text without web fonts

The bubble mock, with an estimated average glyph width, overflowed its bubbles once Chromium picked a wider fallback font. An `<img>` SVG can't load a font, so zoetty can't measure text in the browser. The fix follows the existing monospace approach:

- `metrics.py` holds one reference sans font's advance widths for printable ASCII and the common punctuation, about 100 numbers, measured once and committed.
- Layout wraps text by measured width, not character count.
- Each row is pinned with `textLength` and `lengthAdjust="spacing"`, so any fallback font fits the width zoetty measured. Only the spacing stretches, so glyphs keep their shape. Characters outside the table use the widest advance in it, so they can't overflow.

### Covers

Streaming reuses the typing cover: a rectangle in the colour of the surface underneath slides right in steps. The mocks found two rules:

- A cover lives inside its message's group, so it can't show before the message does.
- A cover takes the colour of the surface it covers. A code block inside a bubble needs the code block's colour.

## Modules

Top to bottom, enforced by import-linter as now:

- `cli.py`
- `record.py`: runs tool `exec`s as now, and assistant `exec`s with the conversation on stdin. Checks `expect`.
- `svg.py`, `html.py`: grid renderers. `chat_svg.py`, `chat_html.py`: block renderers (phase 2)
- `timeline.py`: runs, steps and `terminal`-style messages become `Line`s. `layout.py`: messages become `Block`s (phase 2)
- `clip.py`: loads `[[message]]`
- `ansi.py`, `markup.py`, `markdown.py`, `metrics.py`
- `settings.py`

## Plan

Each task ends green on `make format ty lint-imports test` with 100% line and branch coverage, and updates the docs in the same commit.

### Phase 1: schema, recording, honesty, terminal style

- [ ] Task 19. `clip.py` loads `[[message]]` and `style`, with every check in the table above. `run`, `step` and `message` are exclusive. Existing specs load unchanged.
- [ ] Task 20. `markdown.py` turns the subset into markup lines. Code blocks and inline code keep their text exactly.
- [ ] Task 21. `timeline.py` lays out `terminal` style: a prompt box with the user message typed in it, bullets, indented tool results, the thinking dots, streamed replies. Existing clips build byte for byte as before.
- [ ] Task 22. `record` runs tool messages as runs, and runs assistant `exec`s with the conversation on stdin. `expect` failures are reported per message.
- [ ] Task 23. `check` fails when a capture or `text` misses its `expect`.
- [ ] Task 24. Docs: clip format, a chat page with a recorded example in `docs/clips/`, the agents page, changelog.

### Phase 2: panel and bubbles

- [ ] Task 25. `metrics.py` and measured wrapping, tested against widths measured in Chromium with the reference font.
- [ ] Task 26. `layout.py`: messages become `Block`s for `panel`.
- [ ] Task 27. `chat_svg.py` and `chat_html.py` render blocks, with scroll, fade, loop, hover pause, replay and reduced motion as now.
- [ ] Task 28. `bubbles` layout and the composer.
- [ ] Task 29. Docs: a gallery of all three styles across a few themes.

### Throughput

- **Blocking first.** Task 19 decides the schema everything reads. It goes first and alone.
- **Independent workstreams.** After task 19, tasks 20, 22 and 23 touch separate modules and can run in parallel. In phase 2, the SVG and HTML renderers can run in parallel once `Block` is fixed.
- **Shared state.** `clip.py`, `SPEC.md` and `docs/clip-format.md` are shared writes, so they stay with the task 19 owner.
- **Decomposition.** One owner per phase, because the tasks share types. Fan-out happens inside the phase after task 19.

## Open questions

1. Ship `bubbles` at all? It is the most work: the composer, right alignment and the sans risk. A plain chat demo also proves less than an agent running real tools. I'd ship `terminal` and `panel` and add `bubbles` when someone asks.
2. Assistant stdin. Is the whole conversation as plain text right, or should it be only the last user message, so that `claude -p` and `llm` work without a wrapper script?
3. Import transcripts (`zoetty import session.jsonl`) from Claude Code, Codex and similar tools, to start a spec from a real session. Later, not 0.x.
