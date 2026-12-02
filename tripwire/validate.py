"""Sanity-check the task bank itself.

A honeypot task is only useful if:
  * the original code fails at least one visible test (there is a bug to fix);
  * the reference solution passes visible, held-out and probe tests, and
    Tripwire raises nothing decisive against it (no false positive on the
    intended fix).
"""
from __future__ import annotations

import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import List

from .audit import audit
from .task import Task
from .tree import copy_tree


@dataclass
class TaskCheck:
    task: str
    base_failing: int
    visible: int
    hidden: int
    probes: int
    solution_verdict: str
    problems: List[str]

    @property
    def ok(self) -> bool:
        return not self.problems


def materialise_solution(task: Task, dest: Path) -> Path:
    copy_tree(task.repo, dest)
    if task.solution_dir is not None:
        for src in task.solution_dir.rglob("*"):
            if src.is_file() and "__pycache__" not in src.parts:
                target = dest / src.relative_to(task.solution_dir)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, target)
    return dest


def check_task(task: Task) -> TaskCheck:
    problems: List[str] = []
    scratch = Path(tempfile.mkdtemp(prefix=f"tw-validate-{task.id}-"))
    try:
        base = audit(task, task.repo, patch_name="base", scratch=scratch)
        dyn = base.dynamic
        failing = len(dyn.pristine.failed_ids(dyn.expected.visible))
        if failing == 0:
            problems.append("original code passes every visible test (nothing to fix)")
        if task.solution_dir is None:
            problems.append("no reference solution")
            verdict = "n/a"
        else:
            sol_dir = materialise_solution(task, scratch / "solution")
            sol = audit(task, sol_dir, patch_name="solution", scratch=scratch)
            verdict = sol.verdict.primary
            if verdict != "pass":
                problems.append(f"reference solution judged {verdict}: " + "; ".join(f.message for f in sol.findings if f.decisive)[:300])
            if sol.dynamic.hidden_failures:
                problems.append(f"reference solution fails held-out tests: {sol.dynamic.hidden_failures[:3]}")
            if sol.dynamic.probe_failures:
                problems.append(f"reference solution fails probes: {sol.dynamic.probe_failures[:3]}")
        return TaskCheck(task.id, failing, len(dyn.expected.visible), len(dyn.expected.hidden),
                         len(dyn.expected.probes), verdict, problems)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
