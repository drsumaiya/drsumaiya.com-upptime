#!/usr/bin/env python3
"""
manage_clarity_issues.py - Clarity UX & Cross-Source Anomaly Issue Manager.

Monitors clarity/anomalies.json and opens, updates, or auto-closes GitHub Issues
for high-severity UX/infra/bot correlations using the gh CLI, mirroring
manage_form_issues.py conventions without creating duplicate issues.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

LABEL_COLORS = {
    "clarity-anomaly": "d93f0b",
    "incident": "b60205",
}


def run_gh(args: list[str]) -> str:
    """Run a gh CLI command and return stdout string, or empty string on failure."""
    try:
        res = subprocess.run(["gh"] + args, capture_output=True, text=True, check=True)
        return res.stdout.strip()
    except subprocess.CalledProcessError as exc:
        print(f"gh command failed: {exc.stderr.strip()}", file=sys.stderr)
        return ""
    except Exception as exc:
        print(f"Error running gh: {exc}", file=sys.stderr)
        return ""


def ensure_label(repo: str, name: str, color: str = "fbca04") -> None:
    """Ensure a label exists in the repository before attaching it to an issue."""
    run_gh(["label", "create", name, "--repo", repo, "--color", color, "--force"])


def list_open_clarity_issues(repo: str) -> list[dict[str, Any]]:
    raw = run_gh([
        "issue", "list",
        "--repo", repo,
        "--state", "open",
        "--label", "clarity-anomaly",
        "--json", "number,title,labels",
    ])
    if not raw:
        return []
    try:
        return json.loads(raw)
    except Exception:
        return []


def format_issue_body(corr: dict[str, Any], report: dict[str, Any]) -> str:
    signals_md = "\n".join(f"- {s}" for s in corr.get("signals", []))
    actions_md = "\n".join(f"{i}. {a}" for i, a in enumerate(corr.get("recommended_actions", []), start=1))
    m = report.get("summary_metrics", {})

    url_faults = report.get("url_faults", [])
    faults_md = ""
    if url_faults:
        faults_lines = [
            f"- `{u['url']}` (sessions={u['sessions']}, script_errors={u['script_errors']}, dead_clicks={u['dead_clicks']}, error_clicks={u['error_clicks']})"
            for u in url_faults[:8]
        ]
        faults_md = "\n#### Affected URLs:\n" + "\n".join(faults_lines) + "\n"

    return f"""### 🚨 {corr['title']}

**Project:** `{report.get('project_name')}` (`{report.get('project_id')}`)
**Date (UTC):** `{report.get('date_utc')}` • **Rule ID:** `{corr['id']}` • **Severity:** `{corr['severity'].upper()}`

#### 📡 Correlated Signals
{signals_md}

#### 🔎 Likely Root Cause
{corr.get('likely_root_cause')}
{faults_md}
#### 📊 Daily Clarity Snapshot
- Human Sessions: **{m.get('human_sessions', 0)}** | Distinct Users: **{m.get('distinct_users', 0)}** | Bot Sessions: **{m.get('bot_sessions', 0)}** (`{m.get('bot_share', 0.0)*100:.1f}%` share)
- Script Errors: **{m.get('script_errors', 0)}** | Dead Clicks: **{m.get('dead_clicks', 0)}** | Rage Clicks: **{m.get('rage_clicks', 0)}** | Quickbacks: **{m.get('quickback_clicks', 0)}**

#### 🛠️ Recommended Actions
{actions_md}

---
*Reported at `{report.get('timestamp')}` by Clarity UX & Upptime Correlation CI. This issue will automatically close once the correlation clears.*
"""


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    repo = args[0] if args else os.environ.get("GITHUB_REPOSITORY", "drsumaiya/drsumaiya.com-upptime")

    anomalies_path = Path("clarity/anomalies.json")
    if not anomalies_path.is_file():
        print(f"File {anomalies_path} not found. Run correlate_anomalies.py first.", file=sys.stderr)
        return 1

    report = json.loads(anomalies_path.read_text(encoding="utf-8"))
    high_corrs = {
        c["id"]: c
        for c in report.get("correlations", [])
        if c.get("severity") == "high"
    }

    open_issues = list_open_clarity_issues(repo)
    open_by_rule: dict[str, dict[str, Any]] = {}
    for issue in open_issues:
        labels = {lbl.get("name", "") for lbl in issue.get("labels", []) if isinstance(lbl, dict)}
        for lbl in labels:
            if lbl not in ("clarity-anomaly", "incident"):
                open_by_rule[lbl] = issue

    # Open or update active high-severity correlations
    for rule_id, corr in high_corrs.items():
        if rule_id in open_by_rule:
            num = open_by_rule[rule_id]["number"]
            print(f"Updating open Clarity anomaly issue #{num} for {rule_id}...")
            comment = (
                f"**Clarity Correlation Update (`{report.get('timestamp')}`):**\n"
                f"- Condition `{rule_id}` remains active.\n"
                + "\n".join(f"- {s}" for s in corr.get("signals", []))
            )
            run_gh(["issue", "comment", str(num), "--repo", repo, "--body", comment])
        else:
            print(f"Opening new Clarity anomaly issue for {rule_id}...")
            ensure_label(repo, "clarity-anomaly", LABEL_COLORS["clarity-anomaly"])
            ensure_label(repo, "incident", LABEL_COLORS["incident"])
            ensure_label(repo, rule_id, "ededed")
            title = f"Clarity UX Alert: {corr['title']} ({report.get('project_name')})"
            body = format_issue_body(corr, report)
            run_gh([
                "issue", "create",
                "--repo", repo,
                "--title", title,
                "--body", body,
                "--label", f"clarity-anomaly,incident,{rule_id}",
            ])

    # Auto-close resolved correlations
    for rule_id, issue in open_by_rule.items():
        if rule_id not in high_corrs:
            num = issue["number"]
            print(f"Closing resolved Clarity anomaly issue #{num} ({rule_id})...")
            close_msg = (
                f"### 🟢 Resolved: `{rule_id}` Cleared\n\n"
                f"Latest Clarity + Upptime audit (`{report.get('timestamp')}`) shows normal baseline metrics for `{rule_id}`. "
                "Closing this incident automatically."
            )
            run_gh(["issue", "comment", str(num), "--repo", repo, "--body", close_msg])
            run_gh(["issue", "close", str(num), "--repo", repo, "--reason", "completed"])

    return 0


if __name__ == "__main__":
    sys.exit(main())
