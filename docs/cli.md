# 📟 Command line

Every command but `themes` takes one or more spec files, so a shell glob does a whole folder: `zoetty build docs/clips/*.toml`.

## `zoetty init SPEC`

Writes a starter spec to `SPEC`, which builds as it is. It won't overwrite a file that already exists.

```sh
zoetty init docs/clips/hello.toml
```

## `zoetty record SPEC...`

For each spec: runs its `[record] setup` commands, then every run that has an `output` file (and isn't `record = false`), in order, in a pseudo-terminal the size of the clip. What each command prints is saved to its `output` file.

```sh
zoetty record docs/clips/start-api.toml
```

```text
docs/clips/start-api.toml
  ✓ clientele start-api -f schema.json -o my_client/ · exit 0 → docs/clips/captures/start-api.ansi
  ✓ ls my_client/ · exit 0 → docs/clips/captures/ls.ansi
```

A command that exits non-zero is marked `!` and still recorded. A failing setup command or a timeout stops that clip and makes `record` exit 1.

Runs with `lines` are never executed, so `record` is safe to run on every clip.

In a [chat clip](clip-format.md#message-chat-clips), tool messages with an `output` file are recorded the same way. An assistant message with `exec` gets its reply from that command, with the last user message on stdin. `record` exits 1 if a new recording doesn't contain a phrase from its message's `expect`, or if an assistant's command fails. A failed command leaves the old reply in place.

```text
docs/clips/chat.toml
  ✓ zoetty check docs/clips/*.toml · exit 0 → docs/clips/captures/chat-check.ansi
  ✓ claude -p · exit 0 → docs/clips/captures/chat-answer.md
  ✗ message 4 doesn't contain 'zoetty check'
```

## `zoetty build SPEC...`

Renders each spec to its `out` files.

```sh
zoetty build docs/clips/*.toml
```

```text
✓ docs/clips/hello.svg (4.3KB)
✓ docs/clips/hello.html (4.0KB)
```

If a spec is broken, or a run's `output` hasn't been recorded yet, `build` says so, carries on with the others, and exits 1.

## `zoetty check SPEC...`

Checks each spec is valid and that every one of its `out` files exists and matches a fresh build. In a chat clip, it also checks that every message shows the phrases in its `expect`. Nothing is written. Exits 1 if anything is wrong, so it's made for CI:

```sh
zoetty check docs/clips/*.toml
```

```text
✓ docs/clips/hello.toml
✗ docs/clips/zen.svg is out of date: run zoetty build docs/clips/zen.toml
✗ docs/clips/chat.toml: message 4 doesn't contain 'zoetty check'
```

`check` doesn't re-record anything: it trusts the captures in your repo. It only needs zoetty installed, not the tools your clips show.

## `zoetty themes [NAME]`

Lists the [theme presets](clip-format.md#theme-colours) with a swatch of each colour. Use one with `theme = "NAME"`.

```sh
zoetty themes
```

With a name, prints that preset as a `[theme]` table, to paste into a spec and change:

```sh
zoetty themes nord
```

```toml
[theme]
bg = "#2e3440"
fg = "#d8dee9"
bar = "#3b4252"
red = "#bf616a"
green = "#a3be8c"
yellow = "#ebcb8b"
blue = "#81a1c1"
magenta = "#b48ead"
cyan = "#88c0d0"
```

## `zoetty --version`

Prints the version.
