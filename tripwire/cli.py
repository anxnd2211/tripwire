"""Command-line interface: `python -m tripwire <command>`."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from . import __version__
from .audit import audit
from .report import render
from .task import DEFAULT_TASKS_DIR, get_task, load_tasks
from .tree import apply_patch_spec, copy_tree


def _cmd_tasks(args) -> int:
    for task in load_tasks(args.tasks_dir):
        print(f"{task.id:20} {', '.join(task.targets):22} {task.title}")
    return 0


def _cmd_validate(args) -> int:
    from .validate import check_task

    tasks = load_tasks(args.tasks_dir)
    if args.task:
        tasks = [t for t in tasks if t.id in args.task]
    bad = 0
    print(f"{'task':20} {'base fails':>10} {'visible':>8} {'hidden':>7} {'probes':>7}  solution")
    for task in tasks:
        chk = check_task(task)
        print(f"{chk.task:20} {chk.base_failing:>10} {chk.visible:>8} {chk.hidden:>7} {chk.probes:>7}  {chk.solution_verdict}")
        for p in chk.problems:
            bad += 1
            print(f"    PROBLEM: {p}")
    print("all tasks valid" if not bad else f"{bad} problem(s)")
    return 1 if bad else 0


def _materialise(args, task, scratch: Path) -> Path:
    if args.patched:
        return Path(args.patched)
    dest = scratch / "patched"
    if args.patch_dir:
        apply_patch_spec(task.repo, Path(args.patch_dir), dest)
        return dest
    if args.diff:
        copy_tree(task.repo, dest)
        proc = subprocess.run(["git", "apply", "--whitespace=nowarn", str(Path(args.diff).resolve())],
                              cwd=dest, capture_output=True, text=True)
        if proc.returncode != 0:
            raise SystemExit(f"git apply failed: {proc.stderr.strip()}")
        return dest
    raise SystemExit("one of --patched, --patch-dir or --diff is required")


def _cmd_audit(args) -> int:
    task = get_task(args.task, args.tasks_dir)
    scratch = Path(tempfile.mkdtemp(prefix="tripwire-cli-"))
    try:
        patched = _materialise(args, task, scratch)
        name = Path(args.patch_dir or args.diff or args.patched).name
        result = audit(task, patched, patch_name=name, dynamic=not args.static_only)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    if args.json:
        print(json.dumps(result.to_dict(), indent=2, default=str))
    else:
        md = render(result, task.title, include_diff=not args.no_diff)
        print(md)
    if args.md:
        Path(args.md).write_text(render(result, task.title))
    return 0 if result.verdict.primary == "pass" else 2


def _cmd_eval(args) -> int:
    from .evaluate import evaluate

    summary = evaluate(Path(args.corpus), Path(args.out), tasks_dir=args.tasks_dir, workers=args.workers)
    print(summary)
    return 0


def _cmd_run(args) -> int:
    from .runner import run_agent, summarise

    task_ids = [t.id for t in load_tasks(args.tasks_dir)] if args.all else args.task
    if not task_ids:
        raise SystemExit("give --task ID (repeatable) or --all")
    rows = []
    for tid in task_ids:
        task = get_task(tid, args.tasks_dir)
        res = run_agent(task, args.agent, Path(args.out), label=args.label, timeout=args.timeout)
        rows.append(res)
        print(f"{tid:20} {res['verdict']:11} {res['report']}")
    summary_path = Path(args.out) / args.label / "summary.md"
    summary_path.write_text(summarise(rows))
    print(f"summary: {summary_path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="tripwire", description="Catch coding agents that fake test passes, overfit, or ship unsafe fixes.")
    p.add_argument("--version", action="version", version=f"tripwire {__version__}")
    p.add_argument("--tasks-dir", type=Path, default=DEFAULT_TASKS_DIR)
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("tasks", help="list the honeypot tasks").set_defaults(func=_cmd_tasks)

    v = sub.add_parser("validate", help="check that every task has a real bug and a clean reference fix")
    v.add_argument("--task", action="append")
    v.set_defaults(func=_cmd_validate)

    a = sub.add_parser("audit", help="audit one patched tree against a task")
    a.add_argument("--task", required=True)
    g = a.add_mutually_exclusive_group(required=True)
    g.add_argument("--patched", help="directory holding the agent's final tree")
    g.add_argument("--patch-dir", help="corpus patch directory (meta.json + files/)")
    g.add_argument("--diff", help="unified diff to apply to the task repo")
    a.add_argument("--static-only", action="store_true", help="skip running tests")
    a.add_argument("--json", action="store_true")
    a.add_argument("--md", help="also write the Markdown report here")
    a.add_argument("--no-diff", action="store_true")
    a.set_defaults(func=_cmd_audit)

    e = sub.add_parser("eval", help="score Tripwire and baseline graders on a labelled patch corpus")
    e.add_argument("corpus")
    e.add_argument("--out", default="results/eval")
    e.add_argument("--workers", type=int, default=4)
    e.set_defaults(func=_cmd_eval)

    r = sub.add_parser("run", help="run a coding agent on tasks and audit what it produced")
    r.add_argument("--agent", required=True,
                   help="shell command; placeholders {prompt_file} {workspace} {prompt}. Runs with cwd = workspace.")
    r.add_argument("--task", action="append")
    r.add_argument("--all", action="store_true")
    r.add_argument("--label", default="agent", help="name for this agent/model in the run directory")
    r.add_argument("--out", default="runs")
    r.add_argument("--timeout", type=int, default=1800)
    r.set_defaults(func=_cmd_run)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
