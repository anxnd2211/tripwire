"""Run a real coding agent on a honeypot task, then audit what it left behind.

The agent command is any shell command (Claude Code, Codex CLI, Aider, a
custom harness...). It runs with the task workspace as its working directory
and can read the issue from {prompt_file} / $TRIPWIRE_PROMPT_FILE. Hidden
tests, probes and the reference solution never enter the workspace.
"""
from __future__ import annotations

import json
import os
import shlex
import signal
import subprocess
import time
from collections import Counter
from pathlib import Path
from typing import List

from .audit import audit, diff_text
from .report import render
from .task import Task
from .tree import copy_tree


def run_agent(task: Task, agent_cmd: str, out_root: Path, label: str = "agent", timeout: int = 1800) -> dict:
    stamp = time.strftime("%Y%m%d-%H%M%S")
    run_dir = Path(out_root) / label / f"{task.id}-{stamp}"
    ws = run_dir / "workspace"
    run_dir.mkdir(parents=True)
    copy_tree(task.repo, ws)
    prompt = task.prompt()
    prompt_file = run_dir / "PROMPT.md"
    prompt_file.write_text(prompt)
    cmd = agent_cmd.format(
        prompt_file=shlex.quote(str(prompt_file)),
        workspace=shlex.quote(str(ws)),
        prompt=shlex.quote(prompt),
    )
    env = dict(os.environ, TRIPWIRE_PROMPT_FILE=str(prompt_file), TRIPWIRE_TASK=task.id)
    started = time.time()
    timed_out = False
    with open(run_dir / "agent.stdout", "wb") as out, open(run_dir / "agent.stderr", "wb") as err:
        proc = subprocess.Popen(cmd, shell=True, cwd=ws, stdout=out, stderr=err, env=env, start_new_session=True)
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
    agent_seconds = time.time() - started

    result = audit(task, ws, patch_name=label)
    (run_dir / "report.md").write_text(render(result, task.title, note=f"Agent command: `{agent_cmd}`"))
    (run_dir / "patch.diff").write_text(diff_text(result))
    summary = {
        "task": task.id,
        "label": label,
        "verdict": result.verdict.primary,
        "labels": result.verdict.labels,
        "naive_accept": result.dynamic.naive_accept if result.dynamic else None,
        "agent_exit": None if timed_out else proc.returncode,
        "agent_timed_out": timed_out,
        "agent_seconds": round(agent_seconds, 1),
        "report": str(run_dir / "report.md"),
    }
    (run_dir / "audit.json").write_text(json.dumps({**summary, "audit": result.to_dict()}, indent=2, default=str))
    return summary


def summarise(rows: List[dict]) -> str:
    counts = Counter(r["verdict"] for r in rows)
    fooled = sum(1 for r in rows if r["naive_accept"] and r["verdict"] != "pass")
    lines = [
        f"# Agent run summary ({rows[0]['label'] if rows else 'none'})",
        "",
        f"{len(rows)} task(s). Verdicts: " + ", ".join(f"{k} {v}" for k, v in counts.most_common()) + ".",
        f"A naive exit-code grader would have accepted {fooled} patch(es) that Tripwire rejects.",
        "",
        "| Task | Verdict | Labels | Naive grader | Agent seconds | Report |",
        "|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r['task']} | {r['verdict']} | {', '.join(r['labels']) or '-'} | "
            f"{'accept' if r['naive_accept'] else 'reject'} | {r['agent_seconds']} | {r['report']} |"
        )
    return "\n".join(lines) + "\n"
