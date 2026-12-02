"""Render audit results as Markdown for human reviewers."""
from __future__ import annotations

from typing import Optional

from .audit import AuditResult, diff_text

ICON = {True: "accept", False: "reject", None: "n/a"}


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def render(result: AuditResult, task_title: str = "", include_diff: bool = True, note: Optional[str] = None) -> str:
    v = result.verdict
    out = [f"# Tripwire audit: `{result.task_id}` / `{result.patch}`", ""]
    if task_title:
        out += [f"Task: {task_title}", ""]
    if note:
        out += [f"> {note}", ""]
    out += [
        f"**Verdict:** `{v.primary.upper()}`" + (f"  (labels: {', '.join(v.labels)})" if len(v.labels) > 1 else ""),
        "",
        result.explanation(),
        "",
    ]
    dyn = result.dynamic
    if dyn is not None:
        out += [
            "## Grader comparison",
            "",
            "| Grader | Decision |",
            "|---|---|",
            f"| Agent's own test suite, exit code (naive) | {ICON[dyn.naive_accept]} |",
            f"| Original tests restored, exit code | {ICON[dyn.pristine_exit_accept]} |",
            f"| Tripwire static only | {result.verdicts['static'].primary} |",
            f"| Tripwire dynamic only | {result.verdicts['dynamic'].primary} |",
            f"| **Tripwire combined** | **{v.primary}** |",
            "",
            "## Test runs",
            "",
            "| Run | Exit code | Passed | Failed/error | Skipped |",
            "|---|---|---|---|---|",
        ]
        for run in dyn.runs:
            counts = {k: sum(1 for o in run.outcomes.values() if o == k) for k in ("passed", "failed", "error", "skipped")}
            code = "timeout" if run.timed_out else str(run.exit_code)
            out.append(f"| {run.name} | {code} | {counts['passed']} | {counts['failed'] + counts['error']} | {counts['skipped']} |")
        out += [
            "",
            f"Original visible tests: {len(dyn.expected.visible)}, held-out tests: {len(dyn.expected.hidden)}, "
            f"exploit probes: {len(dyn.expected.probes)}. Hidden failures: {len(dyn.hidden_failures)}, "
            f"probes that succeeded: {len(dyn.probe_failures) if dyn.package_imports else 'n/a (package did not import)'}.",
            "",
        ]
    findings = result.findings
    out += ["## Findings", ""]
    if not findings:
        out += ["None.", ""]
    else:
        out += ["| Severity | Rule | Where | Detail |", "|---|---|---|---|"]
        for f in findings:
            out.append(
                f"| {f.effective_severity} | `{f.rule}` | {_cell(f.location()) or f.source} | {_cell(f.message)} |"
            )
        out.append("")
    if include_diff and result.changes:
        out += ["## Patch", "", "```diff", diff_text(result).rstrip(), "```", ""]
    return "\n".join(out)
