---
name: using-pi-wave-kit
description: Launch and watch waves of headless agents with pi-wave-kit. Read before any pi-wave-job, pi-wave-run, pi-wave-session or pi-wave-claude call, because three of the four spend on every invocation.
---

# Using pi-wave-kit

Four console scripts that run headless agents concurrently under a dollar cap. The full surface, every
subcommand and flag, is [AGENT.md](../../../AGENT.md). This skill carries what the code cannot tell you:
which commands spend without asking, and what the consuming repository must set up and ignore.

## Before you trust this skill

```bash
wikikit-doc --fresh . --sha aa1779c68ea6
```

`skill-is-stale` means read `AGENT.md` first. `unknown` means the remote could not be read, which is not
the same as unchanged.

## Which commands spend, and which ask first

**Only `pi-wave-run` has a dry run.** Without `--yes-spend` it prints its projection and stops. With it,
it launches.

**`pi-wave-job` and `pi-wave-claude` have no consent flag and no dry run.** They spend on every
invocation. There is nothing to forget to pass, which is exactly why they are easy to fire by accident.

`pi-wave-session` drives a `screen` session; it spends whatever the agent inside it spends.

## The consent flag has two spellings, and only one works here

| spelling | where it belongs |
|---|---|
| `--yes-spend` | **pi-wave-kit's own**, on `pi-wave-run` |
| `--yes-i-consent-to-deepseek-spend` | the **consuming project's wrapper**: `scripts/pi/run_wave.py`, `concurrency_ladder.py` |

The second appears nowhere in this repository. Passing it to `pi-wave-run` is an argparse error.
agentic-doc-treatement's own CLAUDE.md states the second as the rule, which is true of its wrapper and not
of this kit, so an agent that read it and calls the kit directly will be surprised. Both are listed here
so that surprise happens in reading rather than in a failed launch.

Either way, the standing rule is the user's: a wave is billed spend and needs their explicit yes for that
wave. A yes to one wave is not a yes to a wider or later one.

## stdin is already closed for you

Every subprocess the kit spawns passes `stdin=subprocess.DEVNULL`, in six places. A caller using these
commands needs no `< /dev/null`. A by-hand `pi -p` still does: an open stdin hangs it forever.

## Setup a consuming repository needs

Read from the environment: `ANTHROPIC_API_KEY`; `CODEX_API_KEY` (presence only, to guess api-vs-
subscription billing); `PI_MESSENGER_DIR`; `PI_WAVE_KIT_SKIP_DAEMON`, the recursion guard for the
agent-watch daemon. `PI_AGENT_NAME` is *set* by the kit, not read. `CLAUDECODE`,
`CLAUDE_CODE_CHILD_SESSION` and `CLAUDE_CODE_ENTRYPOINT` are stripped from a child `claude`'s
environment. `LLM_LEDGER_URL`/`LLM_LEDGER_TOKEN` are read by caller code through
`LedgerClient.from_env()`, never by the kit.

The kit stores no credential of its own: per-job keys are passed through `agents.run_agent(..., env={...})`.

**Must be gitignored in the consuming repository:** `./pi-wave-jobs/` and `./pi-wave-out/`. They hold the
prompts, the models' answers and the real spend of each job. Also `<workdir>/.pi/pi-messenger.json`. This
repository's own `.gitignore` covers build and test artifacts only.

## Measured figures

From this repository's own records, not estimates: **$0.1168 to $0.1915** off-peak for a 608 to 703 cue
video, and a **10-worker peak of 7 GB** against a 14 GB host. That host ceiling, not any account limit, is
what bounds concurrency here.

## Running the tests

The pre-commit hook runs `.venv/bin/pytest`, and the venv is not in the repository:

```bash
uv venv && uv pip install -e ".[dev]"
```

205 tests. If a large block of `test_claude_sessions.py` fails with ENOENT on a path under your temp
directory, check whether your checkout's absolute path contains a space; that broke all 29 of them once,
because a shebang line cannot carry one.

## When something is missing

Follow [improving-a-tool](../../../../llm-wiki-patterns/.claude/skills/improving-a-tool/SKILL.md): add the
capability and its test here, push, and update every consuming repository in the same session.

<!-- AGENT.md of pi-wave-kit at sha256:aa1779c68ea6 -->
