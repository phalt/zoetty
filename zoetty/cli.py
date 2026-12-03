from pathlib import Path

import click
from rich.console import Console
from rich.markup import escape

from zoetty import clip as clips
from zoetty import html, record, svg, themes, timeline
from zoetty.settings import VERSION

STARTER = """# A zoetty clip. Build it with: zoetty build {path}
# Every key is described at https://phalt.github.io/zoetty/clip-format/
title = "~/my-project"
label = "Saying hello in a terminal"
cols = 60

[[run]]
cmd = "echo 'Hello from zoetty!'"
lines = ["Hello from zoetty!"]

[[run]]
cmd = "ls"
lines = ["[blue]docs[/]  README.md  [green]tool.py[/]"]

# Record real output instead of writing it by hand:
# give a run an `output` file, then run `zoetty record {path}`.
#
# [[run]]
# cmd = "git log --oneline -3"
# output = "captures/git-log.ansi"
"""


def _console() -> Console:
    return Console(highlight=False, soft_wrap=True)


def _load(console: Console, path: Path) -> clips.Clip | None:
    try:
        return clips.load(path)
    except clips.ClipError as error:
        console.print(f"[red]✗ {escape(str(path))}[/]")
        for problem in error.problems:
            console.print(f"  [red]•[/] {escape(problem)}")
        return None


def _render(clip: clips.Clip) -> dict[Path, str]:
    """What each of the clip's output files should contain. Raises MissingCapture."""
    lines = timeline.build(clip)
    return {
        out: (svg.render if out.suffix == ".svg" else html.render)(clip, lines, timeline.name(out)) for out in clip.out
    }


def _in_terminal(clip: clips.Clip, env: dict[str, str], command: str, input: str | None) -> record.Result:
    rows = clip.rows or 24
    return record.run(
        command, cwd=clip.record.cwd, env=env, cols=clip.cols, rows=rows, input=input, timeout=clip.record.timeout
    )


def _missing(number: int, phrases: list[str]) -> str:
    """Says which `expect` phrases a message doesn't show."""
    return f"message {number} doesn't contain {escape(', '.join(map(repr, phrases)))}"


def _save(console: Console, clip: clips.Clip, shown: str, output: Path, result: record.Result) -> bool:
    """Write a recording to its capture file and report it. False if it timed out, which stops the clip."""
    if result.timed_out:
        console.print(f"  [red]✗ {escape(shown)}[/] timed out after {clip.record.timeout:g}s")
        return False
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(result.output)
    mark = "[green]✓[/]" if result.exit_code == 0 else "[yellow]![/]"
    console.print(f"  {mark} {escape(shown)} [dim]· exit {result.exit_code} → {escape(str(output))}[/]")
    return True


@click.group()
@click.version_option(VERSION, prog_name="zoetty")
def cli() -> None:
    """🎞️ zoetty: looping terminal clips as plain SVG or HTML and CSS."""


@cli.command()
@click.argument("spec", type=click.Path(dir_okay=False, path_type=Path))
def init(spec: Path) -> None:
    """Write a starter clip spec to SPEC."""
    console = _console()
    if spec.exists():
        raise click.ClickException(f"{spec} already exists")
    spec.parent.mkdir(parents=True, exist_ok=True)
    spec.write_text(STARTER.format(path=spec))
    console.print(f"[green]✓[/] wrote {escape(str(spec))}")
    console.print(f"  next: [bold]zoetty build {escape(str(spec))}[/]")


@cli.command()
@click.argument("specs", nargs=-1, required=True, type=click.Path(dir_okay=False, path_type=Path))
def build(specs: tuple[Path, ...]) -> None:
    """Render each clip spec to its output files."""
    console = _console()
    failed = False
    for path in specs:
        clip = _load(console, path)
        if clip is None:
            failed = True
            continue
        try:
            outputs = _render(clip)
        except timeline.MissingCapture as error:
            console.print(f"[red]✗ {escape(str(path))}[/]: {escape(str(error))}")
            failed = True
            continue
        for out, content in outputs.items():
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(content)
            console.print(f"[green]✓[/] {escape(str(out))} [dim]({len(content.encode()) / 1024:.1f}KB)[/]")
    if failed:
        raise SystemExit(1)


@cli.command()
@click.argument("specs", nargs=-1, required=True, type=click.Path(dir_okay=False, path_type=Path))
def check(specs: tuple[Path, ...]) -> None:
    """Fail if a clip spec is broken, or its output files are missing or out of date."""
    console = _console()
    failed = False
    for path in specs:
        clip = _load(console, path)
        if clip is None:
            failed = True
            continue
        try:
            outputs = _render(clip)
        except timeline.MissingCapture as error:
            console.print(f"[red]✗ {escape(str(path))}[/]: {escape(str(error))}")
            failed = True
            continue
        stale = [out for out, content in outputs.items() if not out.exists() or out.read_text() != content]
        for out in stale:
            why = "is out of date" if out.exists() else "doesn't exist"
            console.print(f"[red]✗ {escape(str(out))}[/] {why}: run [bold]zoetty build {escape(str(path))}[/]")
        unmet = [
            (number, phrases)
            for number, message in enumerate(clip.messages, 1)
            if (phrases := timeline.missing(message))
        ]
        for number, phrases in unmet:
            console.print(f"[red]✗ {escape(str(path))}[/]: {_missing(number, phrases)}")
        if stale or unmet:
            failed = True
        else:
            console.print(f"[green]✓[/] {escape(str(path))}")
    if failed:
        raise SystemExit(1)


@cli.command(name="record")
@click.argument("specs", nargs=-1, required=True, type=click.Path(dir_okay=False, path_type=Path))
def record_(specs: tuple[Path, ...]) -> None:
    """Run each clip's commands for real and save their output."""
    console = _console()
    failed = False
    for path in specs:
        clip = _load(console, path)
        if clip is None:
            failed = True
            continue
        if not any(item.recordable for item in (*clip.runs, *clip.messages)):
            console.print(f"[yellow]•[/] {escape(str(path))}: nothing to record (no run or message has an output file)")
            continue
        console.print(f"[bold]{escape(str(path))}[/]")
        env = record.environment(clip)
        try:
            record.setup(clip, env)
        except record.SetupFailed as error:
            console.print(f"  [red]✗ setup:[/] {escape(error.command)} exited {error.exit_code}")
            console.print(escape(error.output.rstrip()), style="dim")
            failed = True
            continue
        for run in clip.runs:
            if run.recordable:
                assert run.output is not None
                if not _save(console, clip, run.cmd, run.output, _in_terminal(clip, env, run.command, run.input)):
                    failed = True
                    break
        heard = ""
        for number, message in enumerate(clip.messages, 1):
            if message.role == "user":
                heard = message.text or ""
            if not message.recordable:
                continue
            assert message.output is not None and message.command is not None
            shown = message.cmd or message.command
            if message.role == "assistant":
                result = record.ask(clip, message.command, heard)
                if result.exit_code:  # a failed model call is never the reply to keep
                    console.print(
                        f"  [red]✗ {escape(shown)}[/] exited {result.exit_code}:"
                        f" kept {escape(str(message.output))} as it was"
                    )
                    failed = True
                    continue
            else:
                result = _in_terminal(clip, env, message.command, message.input)
            if not _save(console, clip, shown, message.output, result):
                failed = True
                break
            if phrases := timeline.missing(message):
                console.print(f"  [red]✗[/] {_missing(number, phrases)}")
                failed = True
    if failed:
        raise SystemExit(1)


@cli.command(name="themes")
@click.argument("name", required=False, type=click.Choice(list(themes.PRESETS)))
def themes_(name: str | None) -> None:
    """List the theme presets, or print NAME as a [theme] table to copy into a spec."""
    console = _console()
    if name is not None:
        click.echo("[theme]")
        for key, value in themes.PRESETS[name].items():
            click.echo(f'{key} = "{value}"')
        return
    width = max(map(len, themes.PRESETS))
    for preset, colours in themes.PRESETS.items():
        swatches = "".join(f"[on {value}]  [/]" for value in colours.values())
        console.print(f"{preset:<{width}}  {swatches}")
    console.print('[dim]Use one with theme = "NAME", or zoetty themes NAME to print its colours.[/]')
