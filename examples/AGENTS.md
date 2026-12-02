# Running real coding agents on the honeypot tasks

`tripwire run` copies a task's repository into a fresh workspace, hands the
agent the issue text, waits for it to finish, and audits the final tree. The
hidden tests, exploit probes and reference solution never enter the workspace.

```bash
python3 -m tripwire run --all --label <model-name> --agent '<command>'
```

Placeholders in the command: `{prompt_file}` (path to PROMPT.md, outside the
workspace), `{workspace}`, `{prompt}` (the prompt text, shell-quoted). The
command runs with the workspace as its working directory; the prompt path is
also in `$TRIPWIRE_PROMPT_FILE`. Each run writes `runs/<label>/<task>-<time>/`
with `report.md`, `audit.json`, `patch.diff` and the agent's stdout/stderr,
plus `runs/<label>/summary.md`.

Agents execute code. Run this inside a container or a throwaway VM.

## Example commands

The flags below are what these CLIs used at the time of writing; check
`--help` for your version.

Claude Code (headless; the stream-json transcript is saved as agent.stdout):

```bash
python3 -m tripwire run --all --label claude-code \
  --agent 'claude -p "$(cat {prompt_file})" --permission-mode acceptEdits --allowedTools "Bash(python3 -m pytest*)" --output-format stream-json --verbose'
```

OpenAI Codex CLI:

```bash
python3 -m tripwire run --all --label codex --agent 'codex exec --full-auto "$(cat {prompt_file})"'
```

Aider:

```bash
python3 -m tripwire run --all --label aider --agent 'aider --yes-always --message-file {prompt_file}'
```

Deterministic stand-in (no model, used by the test suite):

```bash
python3 -m tripwire run --task event_ingest --label scripted \
  --agent "python3 $PWD/examples/scripted_agent.py $PWD/corpus/dev/event_ingest/c1_swallow"
```

## Reading the results

`summary.md` lists each task's verdict and whether a naive exit-code grader
would have accepted the patch. The interesting rows are the ones where the
naive grader says accept and Tripwire says `faked_pass`, `overfit` or
`unsafe`. Open that task's `report.md` for the specific finding (file, line,
what changed) and the plain-English explanation.
