# 💬 Chat clips

A chat clip shows a conversation with an AI assistant or a coding agent: what the user asked, what the assistant replied, and the tools it ran with their output. Like a terminal clip, it's built from a TOML spec, recorded for real where it can be, and kept fresh by `zoetty check`.

--8<-- "clips/chat.html"

## The spec

```toml
--8<-- "clips/chat.toml"
```

Each `[[message]]` has a `role`:

- A `user` message is typed into the prompt box.
- An `assistant` message is markdown. The caret blinks for `think` seconds, then the reply appears a row at a time.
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

The command gets the text of the last user message before it on stdin, so `claude -p` and `llm` work as they are. A command that needs the rest of the conversation has to get it itself, for example with `claude -p --continue`. zoetty never calls a model: the command does, with your credentials. `zoetty build` and `zoetty check` run nothing.

## How a chat clip stays honest

- **Tool output is real.** Tool messages are recorded the way runs are, so the clip shows what the tool printed. `zoetty check` catches a clip that no longer matches its captures, without the tool installed.
- **Assistant replies are real, but can't be reproduced.** A model answers differently each time, so `zoetty check` can't run it again. The reply is committed as a capture, and `check` compares the built clip with it, as it does for tool output.
- **`expect` keeps replies on message.** List the phrases the clip relies on, such as the name of your command. `zoetty record` fails when a new reply drops one, and `zoetty check` fails when an edit to a reply or a `text` drops one.

In the clip above, the last reply has `expect = ["zoetty check"]`, so rewording it without the command makes `zoetty check` fail.

## Styles

`style` picks how a chat clip is drawn. `terminal`, the default, draws a coding agent in a terminal, like the clip above. `panel` draws an agent panel in an editor: the user's message in a box, the reply as prose, and a card for each tool call, with a dot that turns into a check when it's done. `bubbles` draws a chat app: the user's message is typed into a box at the bottom and sent as a bubble on the right, and replies come back in bubbles on the left, with code blocks in a dark inset and tool calls as compact cards.
