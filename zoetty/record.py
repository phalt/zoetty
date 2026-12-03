"""Run commands in a pseudo-terminal and capture what they print, colours and all.

An assistant's command is the exception: it gets the user's message on stdin and its reply is
read from a plain pipe.
"""

import fcntl
import os
import pty
import select
import signal
import struct
import subprocess
import termios
import time
from dataclasses import dataclass
from pathlib import Path

from zoetty.clip import Clip

# How long a command has to be quiet before the next line of `input` is typed.
QUIET = 0.3


class SetupFailed(Exception):
    def __init__(self, command: str, exit_code: int, output: str) -> None:
        self.command = command
        self.exit_code = exit_code
        self.output = output
        super().__init__(f"setup command {command!r} exited {exit_code}")


@dataclass(frozen=True)
class Result:
    exit_code: int | None
    output: bytes
    timed_out: bool = False


def environment(clip: Clip) -> dict[str, str]:
    """The environment commands are recorded in: colour on, the clip's size, no pagers."""
    rows = clip.rows or 24
    return (
        os.environ
        | {
            "TERM": "xterm-256color",
            "COLUMNS": str(clip.cols),
            "LINES": str(rows),
            "FORCE_COLOR": "1",
            "CLICOLOR_FORCE": "1",
            "PAGER": "cat",
            "GIT_PAGER": "cat",
        }
        | clip.record.env
    )


def setup(clip: Clip, env: dict[str, str]) -> None:
    """Run the clip's setup commands. Raises SetupFailed on the first that fails."""
    for command in clip.record.setup:
        done = subprocess.run(
            command,
            shell=True,
            cwd=clip.record.cwd,
            env=env,
            capture_output=True,
            text=True,
            timeout=clip.record.timeout,
        )
        if done.returncode:
            raise SetupFailed(command, done.returncode, done.stdout + done.stderr)


def run(
    command: str, *, cwd: Path, env: dict[str, str], cols: int, rows: int, input: str | None = None, timeout: float = 60
) -> Result:
    """Run a shell command in a pty sized cols x rows and return everything it wrote.

    Each line of `input` is typed once the command has been quiet for a moment, so it
    lands after the prompt that asked for it, the way a person would type it. Once it has
    all been typed, Ctrl-D (end of input) is sent, which ends a REPL or a `cat`.
    """
    pending = (input or "").splitlines(keepends=True)
    if pending:
        pending.append("\x04")
    primary, secondary = pty.openpty()
    fcntl.ioctl(secondary, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
    # Don't echo control characters as ^D, ^C: nobody sees those in a real session.
    attributes = termios.tcgetattr(secondary)
    attributes[3] &= ~termios.ECHOCTL
    termios.tcsetattr(secondary, termios.TCSANOW, attributes)
    process = subprocess.Popen(
        ["/bin/sh", "-c", command],
        stdin=secondary,
        stdout=secondary,
        stderr=secondary,
        cwd=cwd,
        env=env,
        start_new_session=True,
    )
    os.close(secondary)
    output = bytearray()
    ended_at: int | None = None
    deadline = time.monotonic() + timeout
    try:
        while True:
            if time.monotonic() > deadline:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
                return Result(None, bytes(output), timed_out=True)
            ready, _, _ = select.select([primary], [], [], QUIET)
            if ready:
                try:
                    chunk = os.read(primary, 65536)
                except OSError:  # Linux: the command and everything it started have closed the terminal
                    chunk = b""
                if not chunk:
                    break
                output += chunk
            elif pending:
                typed = pending.pop(0)
                os.write(primary, typed.encode())
                if typed == "\x04":
                    ended_at = len(output)
            elif process.poll() is not None:
                break
    finally:
        os.close(primary)
    if ended_at is not None:
        # Some programs (Python's REPL) turn control-character echo back on: drop the ^D it shows.
        marker = output.find(b"^D", ended_at)
        if marker != -1:
            del output[marker : marker + 2]
    return Result(process.wait(), bytes(output))


def ask(clip: Clip, command: str, prompt: str) -> Result:
    """Run an assistant's command with `prompt` on stdin and return what it wrote to stdout.

    It runs in the clip's folder and environment through plain pipes, not a terminal: the reply
    is markdown, so nothing should colour it. What it writes to stderr goes to zoetty's own.
    """
    process = subprocess.Popen(
        ["/bin/sh", "-c", command],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        cwd=clip.record.cwd,
        env=os.environ | clip.record.env,
        start_new_session=True,
    )
    try:
        output, _ = process.communicate(prompt.encode(), timeout=clip.record.timeout)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        output, _ = process.communicate()
        return Result(None, output, timed_out=True)
    return Result(process.returncode, output)
