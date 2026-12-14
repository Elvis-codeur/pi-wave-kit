---
tool: pi-wave-kit
version: 0.2.0
commands: [pi-wave-job, pi-wave-run, pi-wave-session, pi-wave-claude]
generated: 2026-12-14T00:00:00Z
generated_by: hand, verified against pyproject.toml and pi_wave_kit/{cli,wave_cli,session_cli,claude_cli}.py
contract: ../llm-wiki-patterns/docs/tool-documentation-contract.md
---

# pi-wave-kit

> Runs headless coding-agent jobs (`pi`, OpenCode, Codex, Claude Code) one at a time or as a "wave" of up
> to N concurrent workers under a per-job and a cumulative dollar cap. **Every `pi` launch is billed
> DeepSeek API spend, separate from any Claude subscription.** `pi-wave-run` is therefore a DRY RUN unless
> `--yes-spend` is passed; it prints the projection and the worst case first, and the user's explicit yes
> for that projection is required before launching. Reach for this instead of a raw `pi -p` call or a
> project-local `pi_job.sh` copy: it owns the cost cap, the process-group kill, the memory cgroup and the
> closed stdin that a hand-written launch gets wrong.

Measured on the production translation wave: roughly **$0.12 to $0.19 per 600-700-cue video off-peak**, and
**10 concurrent workers peaked at about 7 GB RAM**, the development machine's real ceiling rather than any
account limit. Recorded costs are `pi`'s own figures, which price DeepSeek at the PEAK rate at all hours;
off-peak is half, so a recorded figure over-states real spend by up to 2x (conservative for caps).

## Install

`uv tool install --editable .` from this repo's root puts all four console scripts on `PATH`. Each answers
`--help` without spending anything.

## Commands

### `pi-wave-job <name> <model> <workdir> <prompt_file> [options]`
**Does:** runs ONE agent job to completion. Reads the prompt file once and passes it as an argv string,
never staging it to a destination path. Writes `<jobs-dir>/<name>/`: `sessions/`, `log.txt`, `result.json`.
**Spends:** yes, on every invocation, with no consent flag and no dry run. `--cap-usd` is the only guard.
**Options:** `--agent pi|opencode|codex|claude` (default `pi`), `--session ID` (continue an earlier job's
session instead of starting fresh), `--provider P` (default `deepseek`), `--thinking T` (default `low`;
off/minimal/low/medium/high/xhigh/max), `--cap-usd USD`, `--timeout SECONDS`, `--mem-max LIMIT`
(e.g. `2500M`; runs under `systemd-run --user --scope -p MemoryMax=`), `--mem-high LIMIT` (default 90% of
`--mem-max`), `--jobs-dir DIR` (default `./pi-wave-jobs`).
**`--cap-usd` is a LIVE cap:** spend is re-read from the session file every few seconds and the job's whole
process group is killed once it goes over (`result.json`: `kill_reason = "cost cap: ..."`), so it can
overshoot by one poll's worth of spend.
**Refuses:** a missing or empty prompt file; `--cap-usd` <= 0; `--cap-usd` together with `--session` or with
an `--agent` other than `pi`, because the other agents report cost only when they finish and cannot be
capped live. All of these exit 2 without launching.
**Returns:** exit 0 only if the agent exited 0 and was not killed by timeout or cap; 1 otherwise.

### `pi-wave-run (--prompts-dir DIR | --job-list FILE) --wave-cap-usd USD --job-cap-usd USD [options]`
**Does:** runs a wave of headless `pi` jobs, one per prompt file, `--concurrency` at a time, under a total
dollar cap: a job launches only if `spent + caps of running jobs + its own cap <= --wave-cap-usd`.
**DRY RUN unless `--yes-spend`:** without it, it prints the plan, the projected cost (default assumption:
half of each job cap) and the worst case, and launches nothing. **`--yes-spend` is this kit's consent flag.**
**Input:** `--prompts-dir DIR` (each `*.md` is a job, id = file stem) or `--job-list FILE` (one job per line,
`[job_id] prompt_file [cap_usd]`, `#` comments, paths relative to the list file). The two are mutually
exclusive and one is required; both caps are required.
**Three budget layers:** the wave cap (launch gate); the live per-job cap (each running job's spend re-read
every `--cost-poll-seconds`, killed above its cap, on by default, `--no-live-cap` turns it off, a job can
overshoot by one poll); and `--budget-file FILE`, a cumulative ledger across waves
(`{"total_usd": X, "rounds": [{"spent_usd": Y}, ...]}`) clipping the wave cap to what is left minus
`--budget-margin` (default 0.05), with this wave's spend appended as a round named `--round-name`.
**Other options:** `--projected-usd USD`, `--concurrency N` (default 4), `--timeout SECONDS` (default 1800),
`--max-resumes N` (default 0; on timeout, continue the job in its own `pi` session up to N times),
`--provider` (default `deepseek`), `--model` (default `deepseek-flash`), `--thinking` (default `low`),
`--extra-arg ARG` (repeatable, passed to `pi`; use `--extra-arg=--flag` for values starting with `--`),
`--workdir DIR`, `--per-job-workdir`, `--require-output RELPATH` (a job succeeds only if that file exists
non-empty in its workdir), `--out-dir DIR` (default `./pi-wave-out`), `--stop-file PATH`, `--mem-max`,
`--mem-high`, `--cost-poll-seconds S` (default 10), and a hidden `--poll-seconds`.
**Resumable:** `<out-dir>/wave-summary.json` is the source of truth. Re-running the same command skips jobs
that already succeeded, and all earlier spend (failed jobs included) still counts against the cap.
`touch <out-dir>/STOP` stops new launches; running jobs finish.
**Writes:** `wave-summary.json`, `wave-result.json`, and per job `<out-dir>/<job_id>/`: `job.json` (prompt
file + sha256, model, cap, every attempt's tokens and peak-rate cost), `sessions/`, `log.txt`.
**Refuses:** a missing prompts directory, job list, prompt file or budget file; an empty prompt file; a
duplicate job id; a cap <= 0; a malformed job-list line (all exit 2). Exit 1, nothing launched, if the wave
cap leaves no room for one job's cap; exit 0 only if every job succeeded and none was left unlaunched.

### `pi-wave-session {launch,status,send,type,hardcopy,stop}`
**Does:** manages long-lived INTERACTIVE `pi` sessions that stay alive in a real pty (`screen`) and are
joined to the pi-messenger mesh. A session is reachable later only if it was launched this way.
**`launch <name> <model> <workdir> (--prompt-file F | --prompt TEXT)`** — starts `pi` inside
`screen -dmS <name>` with `PI_AGENT_NAME=<name>`, after writing `{"autoRegister": true}` to
`<workdir>/.pi/pi-messenger.json` if that file is missing (never overwritten). Tries agent-watch-daemon's
local API at `127.0.0.1:7890` first and falls back to the plain screen launch when it is not running.
Options: `--provider` (default `deepseek`), `--thinking` (default `low`), `--jobs-dir DIR`, `--no-mesh`
(skip the messenger config, leaving the session alive but not reachable), `--no-approve` (do not pass
`--approve` to `pi`), `--no-watch` (skip the daemon). **Spends:** the session bills for every turn.
**`status <name>`** — exit 0 alive, 1 not running; free.
**`send <name> (TEXT | --text-file F)`** — a pi-messenger DM. **Spends:** one courier `pi -p` call, capped
by `--cap-usd` (default 0.05) on `--model` (default `deepseek-flash`). Options: `--from NAME` (courier's
mesh name, default `Dispatcher`), `--workdir DIR` (must be the RECIPIENT's project directory, default `.`),
`--provider`, `--thinking`, `--timeout SECONDS` (default 300), `--jobs-dir`. Confirmed from pi-messenger's
own `feed.jsonl`, never from the courier's report: exit 0 only if a message line from the courier to
`<name>` appears there, 1 otherwise. The recipient reads it at its next tool boundary, not as an interrupt.
**`type <name> (TEXT | --text-file F)`** — raw keystrokes through a file (`screen readreg`+`paste`, or tmux
`load-buffer`+`paste-buffer`), so no character is interpreted. Free, logged to
`<jobs-dir>/<name>/inject.jsonl`. Options: `--no-enter`, `--if-idle`, `--idle-seconds S` (default 3),
`--jobs-dir`. Lands immediately wherever the cursor is and can corrupt input mid-stream; `--if-idle` is a
heuristic (a silent tool call looks idle too). Exit 0 typed, 1 no session, 2 empty text, 3 `--if-idle` refusal.
**`hardcopy <name> [--jobs-dir DIR] [-o OUT]`** dumps the session's current terminal, read-only and free;
**`stop <name>`** quits its `screen`.

### `pi-wave-claude {job,start,list,status,logs,attach,steer,wait,stop,rm}`
**Does:** drives Claude Code's native sessions. `job` uses `claude -p --output-format json`; `start` uses
`claude --bg`. The two Claude modes conflict, so this CLI never combines them.
**Spends:** Claude Code spend (API or subscription, per that install), not DeepSeek. No cost cap, no dry run.
**`job <name> <prompt_file> --cwd DIR`** — one clean one-shot job; writes `<jobs-dir>/<name>/result.json`
with text, `session_id`, model, token usage and cost. Options: `--model`, `--session ID` (resume with
`claude -p --resume`), `--timeout SECONDS`, `--jobs-dir`, plus the shared Claude options below. Exit 0 only
if Claude exited 0 and was not killed.
**`start <name> (--prompt-file F | --prompt TEXT) --cwd DIR`** — a detached background session that outlives
the command; writes `<jobs-dir>/<name>/session.json`. Options: `--model`, `--jobs-dir`, plus the shared
Claude options. **Requires an accepted workspace trust** for that directory; an untrusted one fails with
Claude's own message and exit 3 (`-p`, used by `job`, skips trust).
**Shared Claude options on `job` and `start`:** `--allowed-tools LIST` (passed as `--allowedTools`),
`--permission-mode {acceptEdits,auto,bypassPermissions,manual,dontAsk,plan}`, `--add-dir DIR` (repeatable),
`--extra-arg ARG` (repeatable raw passthrough; use `--extra-arg=--flag` form for values starting with `--`).
**Read and control:** `list [--all] [--cwd DIR] [--json]` (active sessions; `--all` adds completed ones),
`status <id|name> [--json]`, `logs <id|name> [--raw]` (recent TUI output, ANSI stripped unless `--raw`; not
a transcript), `attach <id|name>` (opens the TUI in a detached `screen`, idempotent), `steer <id|name>
(TEXT | --text-file F) [--no-enter] [--jobs-dir DIR]` (attaches if needed, Ctrl-U, the text, Enter, audited
to `inject.jsonl`; keystrokes, so delivery is unconfirmed and may queue behind or interrupt Claude's turn),
`wait <id|name> [--timeout SECONDS] [--poll SECONDS]` (defaults 600 and 2), `stop <id|name>`, and
`rm <id|name>` (drops a finished session from the list, conversation kept).
**Refuses to guess an identifier.** `claude agents --json` lists every Claude session on the machine,
the user's own interactive ones included, so each `<id|name>` is resolved exactly (short id, full
`sessionId` or exact name); an ambiguous or unknown name is an error, and `stop`/`rm` re-resolve the live
record and pass only its short id, never a name.
**Returns:** 0 success; 1 command or session failure; 2 bad input or options; 3 workspace not trusted;
4 `wait` timed out. `claude -p --resume <id>` refuses a session Claude still holds in the background: stop
it first, or pass `--extra-arg=--fork-session` to `job` with `--session <id>`.

## Two things a caller gets wrong

**The consent flag.** In THIS kit it is **`--yes-spend`**, on `pi-wave-run` only. The longer
**`--yes-i-consent-to-deepseek-spend`** belongs to the consuming project's own `scripts/pi/run_wave.py`
wrapper (described in `wiki/rules/translation/pi-wave-runner.md` here); no pi-wave-kit command accepts it,
and passing it to `pi-wave-run` is an argparse error. Either way the rule holds: a wave stays a dry run
until the user has approved that run's printed projection.

**The `pi -p` stdin trap.** `pi -p` hangs forever if stdin is left open. The kit closes it for you: every
process it spawns passes `stdin=subprocess.DEVNULL` (`run_pi.py`, `agents.py`, `claude_sessions.py`,
`interactive.py`), so no `< /dev/null` is needed here. It is still required for a by-hand `pi -p` call
outside the kit, which is one reason not to write one.

## Python API, for what the CLIs do not cover

`pi_wave_kit.wave.run_wave(jobs, launch_fn=, collect_fn=, is_timed_out=, concurrency=, wave_cap_usd=,
summary_path=, stop_file=, live_cost_cap=, cost_poll_seconds=, resume_fn=, max_resumes=)` is the rolling
capped pool for any job shape. Also `run_pi` (`start_pi`, `collect_pi_result`, `resume_pi_headless`,
`session_cost_usd`, `cost_capped`, `kill_group`, `CgroupLimits`), `agents`, `claude_sessions`,
`interactive`, `escalate` (record a blocking problem and message the coordinator instead of improvising;
never calls a model), `stage_check` (PASS/FIX/WARN/ESCALATE, no concrete stages built in) and `coordinator`.
Pass `ledger=`/`run_pk=` to a collect function and the job logs its token counts to llm-ledger-client.

## Setup this repository needs

- **Credentials belong to the agents, not to this kit.** It stores no key and reads no credential file of
  its own: `pi` reads its own config and `DEEPSEEK_API_KEY`, and `claude`, `codex` and `opencode` read
  theirs. `agents.run_agent(..., env={...})` runs one job on a different key or config home (`CODEX_HOME`,
  `CLAUDE_CONFIG_DIR`, `PI_CODING_AGENT_DIR`, `DEEPSEEK_API_KEY`, `ANTHROPIC_API_KEY`).
- **Environment variables read:** `ANTHROPIC_API_KEY` and `CODEX_API_KEY` (presence only, to guess
  `billing` as api vs subscription, never the value); `PI_MESSENGER_DIR` (where to look for `feed.jsonl`);
  `PI_WAVE_KIT_SKIP_DAEMON` (recursion guard, set by agent-watch-daemon on the `pi-wave-session launch` it
  spawns itself); `TMPDIR`; `PATH`. `PI_AGENT_NAME` is SET by `pi-wave-session launch`, not read.
  `CLAUDECODE`, `CLAUDE_CODE_CHILD_SESSION` and `CLAUDE_CODE_ENTRYPOINT` are stripped from a child
  `claude`'s environment, because a child that inherits them stops saving its transcript. `LLM_LEDGER_URL`
  and `LLM_LEDGER_TOKEN` are read by `LedgerClient.from_env()` in caller code, never by the kit.
- **Directories written**, relative to the caller's cwd unless a flag says otherwise: `./pi-wave-jobs/<name>/`
  (`sessions/`, `log.txt`, `screen.log`, `result.json`, `session.json`, `hardcopy.txt`, `inject.jsonl`),
  `./pi-wave-out/` (`wave-summary.json`, `wave-result.json`, `STOP`,
  `<job_id>/{job.json,sessions/,log.txt,work/}`), and `<workdir>/.pi/pi-messenger.json` when
  `pi-wave-session launch` fills a missing mesh config.
- **Must be gitignored by the project that runs these commands:** those jobs and wave output directories.
  Session files, logs, hardcopies and `inject.jsonl` hold whole prompts and whole model answers, and
  `result.json`/`job.json` carry real spend. This repo's own `.gitignore` covers only build and test
  artefacts, nothing of this.
- **Binaries assumed on `PATH`:** the agent being run (`pi`, `opencode`, `codex`, `claude`); `screen` for
  every interactive or attach/steer path (a missing one is a clear `ScreenNotFoundError`); `systemd-run`
  only when `--mem-max` is given.

## Capabilities under test

- `tests/test_wave.py::test_stops_launching_once_the_wave_cap_would_be_exceeded` — the launch gate
- `tests/test_wave.py::test_resuming_skips_jobs_already_successful_in_the_summary_file`
- `tests/test_wave.py::test_a_timed_out_job_is_resumed_and_its_earlier_spend_still_counts`
- `tests/test_live_cost_cap.py::test_cost_capped_kills_the_process_group_once_spend_exceeds_the_cap`
- `tests/test_live_cost_cap.py::test_run_wave_live_cost_cap_kills_records_and_never_resumes`
- `tests/test_wave_cli.py::test_dry_run_is_the_default_prints_projection_and_worst_case_and_launches_nothing`
- `tests/test_wave_cli.py::test_yes_spend_runs_the_wave_writes_summaries_and_records_the_budget_round`
- `tests/test_cli.py::test_cli_passes_the_prompt_files_content_as_a_real_argv_string_not_a_staged_file`
- `tests/test_cli.py::test_cli_cap_usd_is_refused_for_agents_that_cannot_be_capped_live`
- `tests/test_run_pi.py::test_run_pi_reads_real_cost_from_the_session_file`
- `tests/test_run_pi.py::test_resume_pi_headless_counts_only_the_newly_appended_records`
- `tests/test_interactive.py::test_launch_sets_pi_agent_name_env_var_to_the_session_name`
- `tests/test_session_cli.py::test_launch_does_not_overwrite_an_existing_mesh_config`
- `tests/test_claude_sessions.py::test_stop_and_remove_use_the_resolved_short_id_never_the_name`
- `tests/test_agents.py::test_env_reaches_only_that_job_and_api_key_means_api_billing`
- `tests/test_help_texts.py::test_the_four_console_scripts_are_registered`
