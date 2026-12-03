import pytest
from click.testing import CliRunner

from zoetty.cli import cli
from zoetty.clip import load
from zoetty.settings import VERSION
from zoetty.themes import PRESETS

STATIC = """
label = "Static"
out = ["static.svg", "web/static.html"]
[[run]]
cmd = "echo hi"
lines = ["hi"]
"""

RECORDED = """
label = "Recorded"
[record]
setup = ["echo prepared > state"]
[[run]]
cmd = "show-state"
exec = "cat state; printf '\\\\033[31mred\\\\033[0m\\\\n'"
output = "captures/state.ansi"
[[run]]
cmd = "skipped"
output = "captures/kept.ansi"
record = false
[[run]]
cmd = "fails"
exec = "exit 2"
output = "captures/fails.ansi"
[[run]]
cmd = "by hand"
lines = ["x"]
"""


@pytest.fixture
def invoke():
    def go(*args):
        return CliRunner().invoke(cli, list(args))

    return go


def test_version(invoke):
    result = invoke("--version")
    assert result.exit_code == 0 and result.output == f"zoetty, version {VERSION}\n"


def test_init_writes_a_starter_that_builds(invoke, tmp_path):
    result = invoke("init", "clips/hello.toml")
    assert result.exit_code == 0 and "wrote clips/hello.toml" in result.output
    assert "zoetty build clips/hello.toml" in (tmp_path / "clips/hello.toml").read_text()
    assert invoke("build", "clips/hello.toml").exit_code == 0
    assert (tmp_path / "clips/hello.svg").exists()


def test_init_never_overwrites(invoke, spec):
    path = spec(STATIC)
    result = invoke("init", str(path))
    assert result.exit_code == 1 and "already exists" in result.output
    assert path.read_text().strip().startswith('label = "Static"')


def test_build_writes_every_output(invoke, spec, tmp_path):
    spec(STATIC)
    result = invoke("build", "clip.toml")
    assert result.exit_code == 0
    assert (tmp_path / "static.svg").read_text().startswith("<svg")
    assert (tmp_path / "web/static.html").read_text().startswith('<div class="zt-static"')
    assert "✓ static.svg" in result.output and "✓ web/static.html" in result.output and "KB)" in result.output


def test_build_reports_broken_specs_and_carries_on(invoke, spec, tmp_path):
    spec('cols = "wide"', name="broken.toml")
    spec('label = "x"\n[[run]]\ncmd = "go"\noutput = "nope.ansi"\n', name="unrecorded.toml")
    spec(STATIC)
    result = invoke("build", "broken.toml", "unrecorded.toml", "clip.toml")
    assert result.exit_code == 1
    assert "✗ broken.toml" in result.output and "cols should be a positive int" in result.output
    assert "✗ unrecorded.toml" in result.output and "run `zoetty record` first" in result.output
    assert (tmp_path / "static.svg").exists()


def test_check(invoke, spec, tmp_path):
    spec(STATIC)
    result = invoke("check", "clip.toml")
    assert result.exit_code == 1 and "static.svg doesn't exist: run zoetty build clip.toml" in result.output

    invoke("build", "clip.toml")
    result = invoke("check", "clip.toml")
    assert result.exit_code == 0 and result.output == "✓ clip.toml\n"

    (tmp_path / "web/static.html").write_text("edited")
    result = invoke("check", "clip.toml")
    assert result.exit_code == 1 and "web/static.html is out of date" in result.output


def test_check_fails_when_a_message_does_not_show_what_it_expects(invoke, spec, tmp_path):
    (tmp_path / "reply.md").write_text("Run `zoetty check`.")
    chat = """
    label = "x"
    [[message]]
    role = "assistant"
    exec = "claude -p"
    output = "reply.md"
    expect = ["zoetty check", "in CI"]
    [[message]]
    role = "tool"
    name = "Bash"
    lines = ["[green]ok[/]"]
    expect = ["ok", "done"]
    """
    spec(chat)
    assert invoke("build", "clip.toml").exit_code == 0
    result = invoke("check", "clip.toml")
    assert result.exit_code == 1
    assert result.output.splitlines() == [
        "✗ clip.toml: message 1 doesn't contain 'in CI'",
        "✗ clip.toml: message 2 doesn't contain 'done'",
    ]

    (tmp_path / "reply.md").write_text("Run `zoetty check` in CI.")
    spec(chat.replace(', "done"', ""))
    assert invoke("build", "clip.toml").exit_code == 0
    result = invoke("check", "clip.toml")
    assert result.exit_code == 0 and result.output == "✓ clip.toml\n"


def test_check_reports_broken_and_unrecorded_specs(invoke, spec):
    spec("label = 1", name="broken.toml")
    spec('label = "x"\n[[run]]\ncmd = "go"\noutput = "nope.ansi"\n', name="unrecorded.toml")
    result = invoke("check", "broken.toml", "unrecorded.toml")
    assert result.exit_code == 1
    assert "✗ broken.toml" in result.output and "run `zoetty record` first" in result.output


def test_record_runs_setup_then_each_recordable_run(invoke, spec, tmp_path):
    spec(RECORDED)
    result = invoke("record", "clip.toml")
    assert result.exit_code == 0, result.output
    assert (tmp_path / "captures/state.ansi").read_bytes() == b"prepared\r\n\x1b[31mred\x1b[0m\r\n"
    assert not (tmp_path / "captures/kept.ansi").exists()
    assert (tmp_path / "captures/fails.ansi").read_bytes() == b""
    assert "✓ show-state · exit 0 → captures/state.ansi" in result.output
    assert "! fails · exit 2" in result.output and "skipped" not in result.output

    (tmp_path / "captures/kept.ansi").write_text("kept\n")
    assert invoke("build", "clip.toml").exit_code == 0


def test_record_with_nothing_to_record(invoke, spec):
    spec(STATIC)
    result = invoke("record", "clip.toml")
    assert result.exit_code == 0 and "nothing to record" in result.output


def test_record_stops_a_clip_when_setup_fails(invoke, spec, tmp_path):
    spec('label = "x"\n[record]\nsetup = ["echo broken; exit 1"]\n[[run]]\ncmd = "go"\noutput = "a.ansi"\n')
    result = invoke("record", "clip.toml")
    assert result.exit_code == 1 and "✗ setup: echo broken; exit 1 exited 1" in result.output
    assert "broken" in result.output and not (tmp_path / "a.ansi").exists()


def test_record_stops_a_clip_on_timeout(invoke, spec, tmp_path):
    spec(
        'label = "x"\n[record]\ntimeout = 0.5\n'
        '[[run]]\ncmd = "slow"\nexec = "sleep 5"\noutput = "a.ansi"\n'
        '[[run]]\ncmd = "next"\noutput = "b.ansi"\n'
    )
    result = invoke("record", "clip.toml")
    assert result.exit_code == 1 and "✗ slow timed out after 0.5s" in result.output
    assert not (tmp_path / "b.ansi").exists()


def test_record_reports_broken_specs(invoke, spec):
    spec("nope", name="broken.toml")
    result = invoke("record", "broken.toml")
    assert result.exit_code == 1 and "isn't valid TOML" in result.output


CHAT = """
label = "Chat"
[record]
setup = ["echo prepared > state"]
[[message]]
role = "user"
text = "What's in state?"
[[message]]
role = "tool"
name = "Bash"
cmd = "cat state"
output = "captures/state.ansi"
expect = ["prepared"]
[[message]]
role = "assistant"
exec = "cat; echo; cat state"
output = "captures/reply.md"
expect = ["What's in state?", "prepared"]
[[message]]
role = "user"
text = "Shout it"
[[message]]
role = "tool"
name = "Read"
cmd = "skipped"
output = "captures/kept.ansi"
record = false
[[message]]
role = "assistant"
exec = "tr a-z A-Z"
output = "captures/shout.md"
expect = ["SHOUT IT", "nope", "also nope"]
[[message]]
role = "assistant"
exec = "echo 'no credentials' >&2; exit 3"
output = "captures/broken.md"
"""


def test_record_runs_tools_like_runs_and_pipes_the_last_user_message_to_assistants(invoke, spec, tmp_path):
    spec(CHAT)
    (tmp_path / "captures").mkdir()
    (tmp_path / "captures/broken.md").write_text("an earlier reply")
    result = invoke("record", "clip.toml")
    assert result.exit_code == 1
    assert (tmp_path / "captures/state.ansi").read_bytes() == b"prepared\r\n"
    assert (tmp_path / "captures/reply.md").read_text() == "What's in state?\nprepared\n"
    assert (tmp_path / "captures/shout.md").read_text() == "SHOUT IT"
    assert not (tmp_path / "captures/kept.ansi").exists() and "skipped" not in result.output
    # A reply that failed doesn't replace the one recorded before.
    assert (tmp_path / "captures/broken.md").read_text() == "an earlier reply"
    assert result.output.splitlines()[1:] == [
        "  ✓ cat state · exit 0 → captures/state.ansi",
        "  ✓ cat; echo; cat state · exit 0 → captures/reply.md",
        "  ✓ tr a-z A-Z · exit 0 → captures/shout.md",
        "  ✗ message 6 doesn't contain 'nope', 'also nope'",
        "  ✗ echo 'no credentials' >&2; exit 3 exited 3: kept captures/broken.md as it was",
    ]


def test_record_stops_a_chat_on_timeout(invoke, spec, tmp_path):
    spec(
        'label = "x"\n[record]\ntimeout = 0.5\n'
        '[[message]]\nrole = "assistant"\nexec = "sleep 5"\noutput = "a.md"\n'
        '[[message]]\nrole = "tool"\nname = "Bash"\ncmd = "true"\noutput = "b.ansi"\n'
    )
    result = invoke("record", "clip.toml")
    assert result.exit_code == 1 and "✗ sleep 5 timed out after 0.5s" in result.output
    assert not (tmp_path / "a.md").exists() and not (tmp_path / "b.ansi").exists()


def test_themes_lists_every_preset(invoke):
    result = invoke("themes")
    assert result.exit_code == 0
    names = [line.split()[0] for line in result.output.splitlines()[:-1]]
    assert names == list(PRESETS)
    assert "zoetty themes NAME" in result.output.splitlines()[-1]


def test_themes_name_prints_a_theme_table_that_loads(invoke, spec):
    result = invoke("themes", "dracula")
    assert result.exit_code == 0 and result.output.startswith("[theme]\n")
    assert load(spec('label = "x"\n[[run]]\ncmd = "ls"\n' + result.output)).theme == PRESETS["dracula"]


def test_themes_unknown_name(invoke):
    result = invoke("themes", "pink")
    assert result.exit_code == 2
    assert "'pink' is not one of 'catppuccin-latte'" in result.output
