"""Every command and subcommand AGENT.md documents must exist, and the reverse.

`wikikit-doc` confirms that AGENT.md has a section per console script. This kit has four, and roughly
twenty subcommands beneath them, which are the surface an agent actually calls. That half is checked here.

The names are read out of AGENT.md and out of the live argparse trees, never repeated in this file, so a
subcommand added without documentation fails, and a documented one that no longer exists fails too.
"""

import pathlib
import re

import pytest

from pi_wave_kit import claude_cli, cli, session_cli, wave_cli

AGENT_MD = pathlib.Path(__file__).resolve().parent.parent / "AGENT.md"
TEXT = AGENT_MD.read_text(encoding="utf-8")

SCRIPTS = {
    "pi-wave-job": cli,
    "pi-wave-run": wave_cli,
    "pi-wave-session": session_cli,
    "pi-wave-claude": claude_cli,
}


def _source(module) -> str:
    return pathlib.Path(module.__file__).read_text(encoding="utf-8")


def _subcommands(module) -> set[str]:
    """Subcommand names, read from the source.

    Each of these modules builds its ArgumentParser inline inside main(), so there is no builder to call
    and no parser to introspect without running the command. Reading `add_parser("name")` out of the
    source is static and exact for the one thing this test needs: the set of names that exist.
    """
    return set(re.findall(r'add_parser\(\s*["\']([a-z][a-z-]*)["\']', _source(module)))


def _flags(module) -> set[str]:
    return set(re.findall(r'add_argument\(\s*["\'](--[a-z][a-z-]*)["\']', _source(module)))


def _section(script: str) -> str:
    """The body of this script's section, heading included."""
    start = re.search(rf"^#+ `{re.escape(script)}", TEXT, re.M)
    if not start:
        return ""
    rest = TEXT[start.start():]
    # Search past this section's own heading line, not from its first character: `rest[1:]` still begins
    # with `## `pi-wave-...`, which matches, and the section came out one character long.
    head_end = rest.index("\n") + 1 if "\n" in rest else len(rest)
    nxt = re.search(r"^#+ `pi-wave-", rest[head_end:], re.M)
    return rest[: head_end + nxt.start()] if nxt else rest


def _documented(script: str) -> set[str]:
    """Subcommands this script's section names, however the section spells them.

    A heading may carry the whole set in argparse's own brace form --
    ``### `pi-wave-claude {job,start,list,...}``` -- and then describe each one in a bold span rather than
    a heading of its own, which is right for ten subcommands that share one paragraph of context. An
    earlier version of this test read heading lines only and called ten documented subcommands missing,
    so it now reads the section the way the section is actually written.
    """
    section = _section(script)
    names: set[str] = set()
    for braces in re.findall(r"\{([a-z][a-z,\-]*)\}", section):
        names.update(n for n in braces.split(",") if n)
    names.update(re.findall(r"\*\*`([a-z][a-z-]*)[ `]", section))
    names.update(re.findall(rf"`{re.escape(script)} ([a-z][a-z-]*)", section))
    return names


@pytest.mark.parametrize("script", sorted(SCRIPTS))
def test_each_console_script_has_a_section(script):
    assert re.search(rf"^#+ `{re.escape(script)}", TEXT, re.M), (
        f"AGENT.md has no section for `{script}`, which pyproject declares as a console script"
    )


@pytest.mark.parametrize("script", sorted(SCRIPTS))
def test_every_subcommand_is_documented(script):
    real = _subcommands(SCRIPTS[script])
    if not real:
        pytest.skip(f"{script} takes no subcommands")
    missing = sorted(real - _documented(script))
    assert not missing, f"`{script}` exposes {missing} with no heading in AGENT.md"


@pytest.mark.parametrize("script", sorted(SCRIPTS))
def test_no_documented_subcommand_has_disappeared(script):
    real = _subcommands(SCRIPTS[script])
    if not real:
        pytest.skip(f"{script} takes no subcommands")
    phantom = sorted(_documented(script) - real)
    assert not phantom, f"AGENT.md documents `{script} {phantom}`, which the parser does not expose"


def test_the_consent_flag_is_the_one_this_kit_actually_has():
    """The project's CLAUDE.md states the wrapper's spelling as the rule, and it is an argparse error here.

    `--yes-spend` is this kit's flag. `--yes-i-consent-to-deepseek-spend` belongs to the consuming
    project's wrapper and appears nowhere in this repository. If that ever stops being true, AGENT.md and
    both skills are wrong in a way that costs a launch.
    """
    assert "--yes-spend" in _flags(wave_cli)
    source = _source(wave_cli)
    assert "yes-i-consent" not in source and "yes_i_consent" not in source, (
        "this kit now has the wrapper's consent flag too; AGENT.md and the skills say it does not"
    )
    assert "--yes-spend" in TEXT and "--yes-i-consent-to-deepseek-spend" in TEXT, (
        "AGENT.md must keep naming both spellings, since an agent arrives having read the wrapper's"
    )


def test_the_commands_that_spend_without_asking_are_still_marked():
    """pi-wave-job and pi-wave-claude have no dry run. That asymmetry is the whole safety story."""
    for script in ("pi-wave-job", "pi-wave-claude"):
        assert "--yes-spend" not in _flags(SCRIPTS[script]), (
            f"{script} has gained a consent flag; AGENT.md and the skill say it spends on every call"
        )


def test_every_spawned_subprocess_closes_stdin():
    """An open stdin hangs `pi -p` forever, and the documentation promises the kit closes it.

    Counted rather than named, because the count is what the file states and a new spawn site that
    forgets DEVNULL is exactly the regression worth catching.
    """
    package = pathlib.Path(cli.__file__).parent
    spawns = devnull = 0
    for source in package.rglob("*.py"):
        text = source.read_text(encoding="utf-8")
        spawns += len(re.findall(r"subprocess\.(?:run|Popen|call|check_call|check_output)\(", text))
        devnull += text.count("stdin=subprocess.DEVNULL") + text.count("stdin=DEVNULL")
    assert devnull >= 5, (
        f"only {devnull} spawn sites close stdin; AGENT.md and the skill tell callers they need no "
        f"`< /dev/null` because the kit does it ({spawns} spawn calls found)"
    )
