# 📜 Clip format

A clip is described by a TOML file, usually kept in `docs/clips/`. Paths in it are relative to the file.

The smallest clip has a `label` and one run:

```toml
label = "Listing the files in a project"

[[run]]
cmd = "ls"
lines = ["README.md  src  tests"]
```

`zoetty build` turns `clip.toml` into `clip.svg` next to it.

## Top-level keys

| Key | Default | What it does |
|---|---|---|
| `label` | required | What the clip shows, in words. Used as the alt text and `aria-label`, so people who can't see the animation still get it. |
| `title` | `""` | Shown in the window bar, like a terminal's title. |
| `cols` | `80` | Terminal width in columns. Recording uses it too, so output wraps where it would in a real terminal of that size. |
| `rows` | every line | Visible rows. Output scrolls once it passes this. A `panel` or `bubbles` chat clip shows this many rows of its sans text, or all of it without `rows`. |
| `out` | `["<name>.svg"]` | Files `zoetty build` writes. `.svg` makes an SVG image, `.html` an HTML fragment. |
| `prompt` | `"[dim]$[/] "` | Shown before each command. |
| `final_prompt` | `prompt` | Left blinking at the end. |
| `typing_speed` | `28` | Characters per second commands, and a chat user's messages, are typed at. Typing always takes between 0.4 and 2.2 seconds. |
| `line_gap` | `0.07` | Seconds between output lines. |
| `hold` | `4.0` | Seconds the last frame is held before the clip loops. |
| `duration` | worked out | Total loop length in seconds, if you'd rather set it. |
| `chrome` | `true` | Draw the window bar with its dots and title. |
| `loop` | `true` | `true` loops for ever. `false` plays once, and a number plays that many times; then the clip stays on its final frame so people can read it. See [play once](#play-once). |
| `pause_on_hover` | `false` | Pause while the pointer is over the screen, or while it has focus (a keyboard user tabbing to it, or a tap on a touch screen). Works for HTML clips and inline SVGs, not SVGs shown as images. See [embedding](embedding.md#pausing-to-read). |
| `style` | `"terminal"` | How a [chat clip](#message-chat-clips) is drawn. `terminal` draws a coding agent in a terminal, `panel` an agent panel in an editor, and `bubbles` a chat app. |
| `stream_speed` | `90` | Characters per second a chat clip's assistant replies stream at. `terminal` streams them a character at a time, and `panel` and `bubbles` a word at a time. |

## Play once

A looping clip fades out and starts again just as people get to the end. If the end is what matters, let the clip stop there:

```toml
label = "Building a client, then listing what it wrote"
loop = false

[[run]]
cmd = "ls my_client"
lines = ["client.py  schemas.py"]
```

`loop = 3` plays three times and then stops. Either way, the last play doesn't fade: the clip stays on its final frame with the caret blinking. HTML clips that stop show a [replay button](embedding.md#html-the-replay-button) when they finish.

An animation in an image starts when the page loads, not when it's scrolled into view, so a clip far down a long page may have finished before anyone sees it. [Embedding](embedding.md#replaying-a-clip) has ways to replay it.

## `[[run]]`: commands

Each run is a command typed at the prompt, followed by its output. Runs are shown in order.

```toml
[[run]]
cmd = "clientele start-api -f schema.json -o my_client/"
output = "captures/start-api.ansi"
```

| Key | Default | What it does |
|---|---|---|
| `cmd` | required | The command typed on screen. |
| `output` | | A file holding the command's captured output. `zoetty record` writes it. |
| `lines` | | Output written by hand, one [markup](#markup) string per line. |
| `exec` | `cmd` | What `zoetty record` actually runs, when it's different from what's shown (e.g. `.venv/bin/tool` instead of `tool`, or `cd demo && tool`). |
| `input` | | Text typed into the command while recording. Each line is typed once the command has been quiet for a moment, so it lands after the prompt that asked for it. Then Ctrl-D is sent, which ends a REPL. |
| `record` | `true` | Set to `false` to keep an `output` file but never re-record it. |
| `prompt` | the clip's | A different prompt for this command, e.g. `">>> "` inside a REPL. |
| `think` | `0.5` | Seconds between finishing typing and the output appearing. |
| `pause` | `0.9` | Seconds after the output before the next command. |
| `line_gap` | the clip's | Seconds between this run's output lines. |

A run has `output` or `lines`, not both. A run with neither shows no output.

Output lines wider than `cols` wrap onto the next row, as they would in a terminal.

## `[record]`: how commands are recorded

```toml
[record]
cwd = "../.."                       # run from the repo root
setup = ["rm -rf my_client"]        # run first, output not shown
env = { NO_COLOR = "" }
timeout = 120
```

| Key | Default | What it does |
|---|---|---|
| `cwd` | the spec's folder | Where commands run. |
| `setup` | `[]` | Shell commands run before the first recorded command, to start from a known state. Recording stops if one fails. |
| `env` | `{}` | Extra environment variables. |
| `timeout` | `60` | Seconds each command may take. |

Commands also get `TERM=xterm-256color`, `COLUMNS` and `LINES` from the clip's size, `FORCE_COLOR=1` and `CLICOLOR_FORCE=1` so they keep their colours, and `PAGER=cat` and `GIT_PAGER=cat` so nothing waits on a pager. `env` can override any of them.

A command that exits non-zero is recorded like any other (failing commands make good demos too); `zoetty record` shows its exit code.

## `theme`: colours

Pick a preset by name:

```toml
theme = "catppuccin-mocha"
```

Or set colours yourself in a `[theme]` table:

```toml
[theme]
bg = "#282c34"
bar = "#21252b"
fg = "#abb2bf"
green = "#98c379"
```

`bg`, `fg` (text), `bar` (window bar) and the six colours `blue`, `green`, `yellow`, `red`, `cyan` and `magenta`, as `#rgb` or `#rrggbb`. Anything you don't set keeps its default.

To start from a preset and change some of it, give the table a `name`:

```toml
[theme]
name = "dracula"
bg = "#1e1f29"
```

The presets are `catppuccin-latte`, `catppuccin-mocha`, `dracula`, `everforest`, `github-dark`, `github-light`, `gruvbox-dark`, `gruvbox-light`, `kanagawa`, `monokai-classic`, `monokai-pro`, `nord`, `one-dark`, `rose-pine`, `solarized-dark`, `solarized-light` and `tokyo-night`. See them all on the [themes](themes.md) page.

## Markup

`lines`, `prompt` and `final_prompt` use a small markup, a lot like [rich](https://rich.readthedocs.io/)'s:

| Markup | Shows |
|---|---|
| `[bold]text[/]` | Styled text. Styles are `bold`, `dim`, `italic`, and the colours `blue`, `green`, `yellow`, `red`, `cyan` and `magenta`. |
| `[bold green]text[/]` | Several styles at once. |
| `\[` | A literal `[`. In TOML strings write `\\[`, or use single-quoted strings: `'\[y/N]'`. |
| `[type 1.2]text[/]` | Text typed out over 1.2 seconds. `[type 1.2 0.5]` waits 0.5 seconds first. Only needed in `[[step]]` clips: commands in runs are typed for you. |

Captured output is converted to markup automatically: colours and bold, dim and italic are kept; cursor movement and other escape codes are dropped.

## `[[step]]`: hand-timed clips

For clips that aren't a series of commands, give `[[step]]` entries instead of `[[run]]`s, saying exactly when lines appear. A clip has runs or steps, not both.

```toml
label = "A prompt being answered"
duration = 6

[[step]]
at = 0.5
lines = ['Start? \[y/N] [type 0.1 0.8]y[/]']
caret = true

[[step]]
at = 2
lines = ["[green]✓ started[/]"]
```

| Key | Default | What it does |
|---|---|---|
| `at` | required | Seconds into the clip the lines appear. |
| `lines` | required | Markup lines. |
| `caret` | `false` | Show a blinking caret at the end of the last line, until the next step. |

## `[[message]]`: chat clips

A chat clip shows a conversation with an AI assistant or a coding agent: what the user typed, what the assistant replied, and the tools it ran. Give `[[message]]` entries instead of runs or steps.

```toml
label = "A user asks how to keep a README demo fresh, and an agent checks the clips"
cols = 64

[[message]]
role = "user"
text = "How do I keep the demo in our README from going stale?"

[[message]]
role = "assistant"
text = "Check it in CI. First I'll see if the clips are up to date."

[[message]]
role = "tool"
name = "Bash"
cmd = "zoetty check docs/clips/*.toml"
lines = ["[green]✓[/] docs/clips/demo.toml"]

[[message]]
role = "assistant"
text = "They are. Add `zoetty check docs/clips/*.toml` to your CI workflow."
```

With the default `style`, `terminal`, the clip is drawn as a coding agent in a terminal:

- A user's message is typed into a prompt box, at `typing_speed`.
- An assistant's turn starts with the caret blinking on an empty row for `think` seconds. Then the reply streams in a character at a time, at `stream_speed`.
- A tool shows `● name(cmd)`, then its output after `run` seconds, a line at a time `line_gap` apart.
- The clip ends on an empty prompt box with the caret blinking.

`style = "panel"` draws it as an agent panel in an editor, and `style = "bubbles"` as a chat app. [Chat clips](chat.md#styles) shows all three. A tool's output lands all at once in those styles, after `run` seconds.

| Key | Roles | Default | What it does |
|---|---|---|---|
| `role` | all | required | `user`, `assistant` or `tool`. |
| `text` | user, assistant | required for a user | The message. A user's text is typed as it is. An assistant's is [markdown](#markdown-in-replies). |
| `name` | tool | required | The tool's name, such as `Bash` or `Edit`. |
| `cmd` | tool | | The command the tool ran, or the file it changed, shown after the name. |
| `output` | assistant, tool | | A capture file that `zoetty record` writes: what the tool printed, or the assistant's reply as a markdown `.md` file. See [recording messages](#recording-messages). |
| `lines` | tool | | The tool's output written by hand, one [markup](#markup) string per line. |
| `exec` | assistant, tool | a tool's `cmd` | What `zoetty record` runs. An assistant's `exec` gets the last user message on stdin, and needs `output`. |
| `input` | tool | | Typed into the command while recording, as for a run. |
| `record` | tool | `true` | Set to `false` to keep an `output` file but never re-record it. |
| `expect` | assistant, tool | `[]` | Phrases the message must show, ignoring markdown and colours. `zoetty record` and `zoetty check` fail when it doesn't show one. |
| `status` | tool | `"ok"` | `"error"` turns the tool's dot red. |
| `think` | assistant | `1.0` | Seconds the caret blinks before the reply. |
| `run` | tool | `0.8` | Seconds before the tool's output appears. |
| `pause` | all | `0.6` | Seconds after the message, before the next one. |

An assistant message has `text`, or `exec` and `output`. A tool message has `output` or `lines`, not both. Output lines wider than the screen wrap, as they do for runs.

### Recording messages

`zoetty record` records a tool message that has an `output` file the way it records a run: in a pseudo-terminal, with `input`, `record = false` and `[record]` working the same.

An assistant message with `exec` and `output` gets a real reply. `zoetty record` runs `exec` with the text of the last user message before it on stdin, and saves what the command prints to `output`. `claude -p` and `llm` work as they are. A command that needs the rest of the conversation has to get it itself, for example with `claude -p --continue`.

```toml
[[message]]
role = "user"
text = "How do I keep the demo in our README from going stale?"

[[message]]
role = "assistant"
exec = "claude -p"
output = "captures/answer.md"
expect = ["zoetty check"]
```

The command runs in `[record] cwd`, with `[record] env` and `timeout`, through plain pipes rather than a terminal, so it doesn't colour its reply. zoetty never calls a model itself. The command does, with your credentials. `zoetty build` runs nothing, so it needs no network.

A model replies differently every time. Put the phrases the clip relies on in `expect`, and `zoetty record` fails when a new reply drops one. `zoetty check` tests the committed replies and every `text` against `expect` too, so an edit that drops a phrase fails CI. If the command exits non-zero, `record` keeps the reply that was there and fails.

### Markdown in replies

An assistant's text is a small subset of markdown: paragraphs, `**bold**`, `*italic*`, `` `code` ``, fenced code blocks, `-` and `1.` lists, and `#` headings. Headings are bold, inline code is cyan, and code blocks are indented, or in a box in `panel` and `bubbles`. Anything else is shown as written.

## Limitations

- zoetty reads output line by line rather than emulating a terminal. Colours are kept and a carriage return keeps what was last written on the line (so simple spinners end up showing their final state), but full-screen programs and progress bars that move the cursor won't look right.
- Wide characters such as emoji take one column in zoetty's layout but two in most terminals, so text after them can sit slightly off.
