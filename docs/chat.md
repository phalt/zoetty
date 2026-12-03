# 💬 Chat clips

A chat clip shows a conversation with an AI assistant or a coding agent. It shows what the user asked, what the assistant replied, and the tools it ran with their output. Like a terminal clip, it's built from a TOML spec, recorded for real where it can be, and kept fresh by `zoetty check`.

--8<-- "clips/chat.html"

## The spec

````toml
--8<-- "clips/chat.toml"
````

Each `[[message]]` has a `role`:

- A `user` message is typed into the prompt box.
- An `assistant` message is markdown. The caret blinks for `think` seconds, then the reply streams in.
- A `tool` message shows the tool's `name` and `cmd`, then its output.

The three `Bash` messages have an `output` file, so `zoetty record` ran their commands and saved what they printed. The `Edit` message changes a file instead of printing anything, so its `lines` are written by hand. The assistant's replies are written by hand too, because no model was run to make these docs. Every key is in the [clip format](clip-format.md#message-chat-clips).

## Recording a real reply

Give an assistant message an `exec` command and an `output` file, and `zoetty record` saves a real reply:

```toml
[[message]]
role = "assistant"
exec = "claude -p"
output = "captures/answer.md"
expect = ["zoetty check"]
```

The command gets the text of the last user message before it on stdin, so `claude -p` and `llm` work as they are. A command that needs the rest of the conversation has to get it itself, for example with `claude -p --continue`. zoetty never calls a model. The command does, with your credentials. `zoetty build` and `zoetty check` run nothing.

## How a chat clip stays honest

- **Tool output is real.** Tool messages are recorded the way runs are, so the clip shows what the tool printed. `zoetty check` catches a clip that no longer matches its captures, without the tool installed.
- **Assistant replies are real, but can't be reproduced.** A model answers differently each time, so `zoetty check` can't run it again. The reply is committed as a capture, and `check` compares the built clip with it, as it does for tool output.
- **`expect` keeps replies on message.** List the phrases the clip relies on, such as the name of your command. `zoetty record` fails when a new reply drops one, and `zoetty check` fails when an edit to a reply or a `text` drops one.

In the clip above, the last reply has `expect = ["zoetty check"]`, so rewording it without the command makes `zoetty check` fail.

## Styles

`style` picks how a chat clip is drawn. The clips on this page are one conversation, in each style.

| | `terminal` (the default) | `panel` | `bubbles` |
|---|---|---|---|
| Looks like | A coding agent in a terminal | An agent panel in an editor | A chat app |
| User message | Typed into a prompt box | In a box, all at once | Typed into the composer at the bottom, then sent as a bubble on the right |
| Thinking | The caret blinks | Three dots pulse | Three dots pulse, in a bubble |
| Reply | After a dot, a character at a time | Prose after a dot, a word at a time | In a bubble on the left, a word at a time |
| Code block | Indented | In a box | In a dark inset |
| Tool call | `● name(cmd)`, its output under `⎿` | A card with a dot that blinks while it runs, then turns into a check, or a cross if it failed | The same card, as narrow as it can be |
| Font | Monospace | Sans, with monospace code and cards | Sans, with monospace code and cards |

`panel` and `bubbles` take their colours from the [theme](themes.md#chat-clips), like a terminal clip, mixing a few more from its background and text. Their sans text is measured, so it wraps the same in every browser, with no web fonts. `rows` sets how many rows of sans text show before the thread scrolls, and without it the window fits the whole thread.

### `terminal`

The clip at the top of the page.

### `panel`

```toml
style = "panel"
```

--8<-- "clips/chat-panel.html"

In a light theme, `github-light`:

--8<-- "clips/chat-panel-light.html"

### `bubbles`

```toml
style = "bubbles"
```

--8<-- "clips/chat-bubbles.html"

In a light theme, `github-light`:

--8<-- "clips/chat-bubbles-light.html"

Each is built from a spec in [`docs/clips/`](https://github.com/phalt/zoetty/tree/main/docs/clips): `chat-panel.toml`, `chat-bubbles.toml`, and their `-light` versions.
