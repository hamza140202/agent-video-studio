"""The `avs` command surface: what a stranger types first."""
from __future__ import annotations

from click.testing import CliRunner

from avs import __version__
from avs.cli import cli


def invoke(*args):
    return CliRunner().invoke(cli, list(args))


def test_version_flag():
    r = invoke("--version")
    assert r.exit_code == 0
    assert __version__ in r.output


def test_help_lists_the_three_commands():
    r = invoke("--help")
    assert r.exit_code == 0
    for cmd in ("run", "agents", "agent-instructions"):
        assert cmd in r.output


def test_agents_command_names_every_agent():
    r = invoke("agents")
    assert r.exit_code == 0
    for agent in ("Director", "Researcher", "StyleAnalyst", "Editor", "Critic", "Publisher"):
        assert agent in r.output


def test_agent_instructions_are_printed_with_the_current_version():
    r = invoke("agent-instructions")
    assert r.exit_code == 0
    assert f"v{__version__}" in r.output
    assert "avs run" in r.output


def test_run_without_urls_or_discovery_exits_non_zero_with_json(tmp_path):
    r = invoke("run", "best of september", "--no-auto-discover",
               "--output-dir", str(tmp_path), "--json")
    assert r.exit_code == 1
    assert '"status": "failed"' in r.output
    assert "research produced no clips" in r.output


def test_run_requires_a_brief():
    r = invoke("run")
    assert r.exit_code != 0
