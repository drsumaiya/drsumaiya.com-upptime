#!/usr/bin/env python3
"""
correlate_anomalies.py - Upptime + Clarity + Forms + Popularity Anomaly & Correlation Engine.

Combines:
  1. Upptime infrastructure telemetry (history/summary.json + 24h git check history + status issues)
  2. Microsoft Clarity UX & traffic snapshots (clarity/latest.json + 14-30d clarity/history.jsonl)
     including URL, Device, Browser+OS, Country, and Channel+Source dimensions
  3. Synthetic form probes (forms/latest.json)
  4. WordPress origin page views (popularity/latest.json)

Uses Robust Median + MAD Z-scores (with cold-start & low-volume guards) and emits
clarity/anomalies.json + clarity/summary.md.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import statistics
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

DRSUMAIYA_SLUGS = [
    "dr-sumaiya-com",
    "dr-sumaiya-inquiry-form",
    "dr-sumaiya-booking-form",
    "dr-sumaiya-success-stories-post",
    "dr-sumaiya-db-and-rest-api",
    "dr-sumaiya-form-assets-css",
]

COMMIT_METRIC_RE = re.compile(r"\((\d+)\s+in\s+(\d+)\s+ms\)")
MIN_BASELINE_DAYS = 7
MAX_BASELINE_DAYS = 30
Z_WARN = 2.5
Z_CRIT = 3.0


def compute_robust_z(
    current: float,
    baseline: list[float],
    min_mad: float = 1.0,
) -> dict[str, Any]:
    """
    Compute Median + MAD robust Z-score: 0.6745 * (x - median) / max(MAD, min_mad).

    Returns median, mad, z_score (None when len(baseline) < MIN_BASELINE_DAYS), and sample_days.
    """
    if not baseline:
        return {"median": None, "mad": None, "z_score": None, "sample_days": 0}
    med = float(statistics.median(baseline))
    deviations = [abs(float(v) - med) for v in baseline]
    mad = float(statistics.median(deviations)) if deviations else 0.0
    if len(baseline) < MIN_BASELINE_DAYS:
        return {
            "median": round(med, 3),
            "mad": round(mad, 3),
            "z_score": None,
            "sample_days": len(baseline),
        }
    scale = max(mad, min_mad)
    z = 0.6745 * (float(current) - med) / scale
    return {
        "median": round(med, 3),
        "mad": round(mad, 3),
        "z_score": round(z, 2),
        "sample_days": len(baseline),
    }


def _percentile(values: list[int], pct: float) -> int | None:
    if not values:
        return None
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, math.ceil(pct * len(ordered)) - 1))
    return ordered[idx]


def parse_upptime_git_commits(lines: list[str]) -> dict[str, Any]:
    """Parse git log subject lines for a single Upptime history/*.yml file over 24h."""
    latencies: list[int] = []
    statuses: list[str] = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        m = COMMIT_METRIC_RE.search(line)
        if m:
            code = int(m.group(1))
            ms = int(m.group(2))
            if ms > 0:
                latencies.append(ms)
            statuses.append("down" if (code == 0 or code >= 400 or "is down" in line.lower()) else "up")
        elif "is down" in line.lower() or "🟥" in line:
            statuses.append("down")
        elif "is up" in line.lower() or "🟩" in line:
            statuses.append("up")

    transitions = 0
    for prev, curr in zip(statuses, statuses[1:]):
        if prev != curr:
            transitions += 1

    return {
        "checks_24h": len(statuses),
        "down_checks_24h": sum(1 for s in statuses if s == "down"),
        "transitions_24h": transitions,
        "p95_ms_24h": _percentile(latencies, 0.95),
        "max_ms_24h": max(latencies) if latencies else None,
    }


def _git_history_24h(slug: str) -> dict[str, Any]:
    try:
        res = subprocess.run(
            ["git", "log", "--since=24 hours ago", "--format=%s", "--", f"history/{slug}.yml"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        if res.returncode != 0:
            return parse_upptime_git_commits([])
        return parse_upptime_git_commits(res.stdout.splitlines())
    except Exception:
        return parse_upptime_git_commits([])


def _fetch_recent_status_issues(repo: str | None) -> list[dict[str, Any]]:
    """Query recent Upptime 'status' issues via gh CLI if available; returns [] offline."""
    if not repo or not os.environ.get("GH_TOKEN"):
        return []
    try:
        res = subprocess.run(
            [
                "gh", "issue", "list",
                "--repo", repo,
                "--label", "status",
                "--state", "all",
                "--limit", "30",
                "--json", "number,title,state,createdAt,closedAt,labels",
            ],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        if res.returncode != 0 or not res.stdout.strip():
            return []
        return json.loads(res.stdout)
    except Exception:
        return []


def evaluate_upptime_health(
    summary_items: list[dict[str, Any]],
    git_stats_by_slug: dict[str, dict[str, Any]] | None = None,
    status_issues: list[dict[str, Any]] | None = None,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    """Evaluate latency spikes, downtime, and flapping across DrSumaiya.com Upptime targets."""
    now_utc = now_utc or datetime.now(timezone.utc)
    cutoff_24h = now_utc - timedelta(hours=24)
    git_stats_by_slug = git_stats_by_slug or {}
    status_issues = status_issues or []

    issues_24h_by_slug: dict[str, int] = {}
    for issue in status_issues:
        created = issue.get("createdAt")
        closed = issue.get("closedAt")
        recent = False
        for ts in (created, closed):
            if ts:
                try:
                    dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
                    if dt >= cutoff_24h:
                        recent = True
                except ValueError:
                    pass
        if not recent:
            continue
        labels = [lbl.get("name", "") for lbl in issue.get("labels", []) if isinstance(lbl, dict)]
        for lbl in labels:
            if lbl in DRSUMAIYA_SLUGS:
                issues_24h_by_slug[lbl] = issues_24h_by_slug.get(lbl, 0) + 1

    endpoints: list[dict[str, Any]] = []
    latency_spikes: list[dict[str, Any]] = []
    flapping_or_down: list[dict[str, Any]] = []

    by_slug = {item.get("slug"): item for item in summary_items if item.get("slug") in DRSUMAIYA_SLUGS}
    for slug in DRSUMAIYA_SLUGS:
        item = by_slug.get(slug)
        if not item:
            continue
        time_day = int(item.get("timeDay") or 0)
        time_week = int(item.get("timeWeek") or 0)
        status = item.get("status", "unknown")
        gstats = git_stats_by_slug.get(slug) or _git_history_24h(slug)
        p95_24h = gstats.get("p95_ms_24h")
        issues_24h = issues_24h_by_slug.get(slug, 0)

        day_threshold = max(2.0 * time_week, time_week + 300) if time_week > 0 else 2000
        p95_threshold = max(2.5 * time_week, 2000) if time_week > 0 else 2000

        is_latency_spike = (time_week > 0 and time_day > day_threshold) or (
            p95_24h is not None and p95_24h > p95_threshold
        )
        is_flapping = (
            status != "up"
            or gstats.get("transitions_24h", 0) >= 2
            or gstats.get("down_checks_24h", 0) >= 2
            or issues_24h >= 2
        )

        ep = {
            "slug": slug,
            "name": item.get("name", slug),
            "url": item.get("url", ""),
            "status": status,
            "uptime_day": item.get("uptimeDay"),
            "uptime_week": item.get("uptimeWeek"),
            "time_day_ms": time_day,
            "time_week_ms": time_week,
            "p95_ms_24h": p95_24h,
            "max_ms_24h": gstats.get("max_ms_24h"),
            "transitions_24h": gstats.get("transitions_24h", 0),
            "down_checks_24h": gstats.get("down_checks_24h", 0),
            "status_issues_24h": issues_24h,
            "latency_spike": is_latency_spike,
            "flapping_or_down": is_flapping,
        }
        endpoints.append(ep)
        if is_latency_spike:
            latency_spikes.append(ep)
        if is_flapping:
            flapping_or_down.append(ep)

    return {
        "all_up": all(ep["status"] == "up" for ep in endpoints) if endpoints else True,
        "endpoints": endpoints,
        "latency_spikes": latency_spikes,
        "flapping_or_down": flapping_or_down,
    }


def load_clarity_history(history_path: Path, exclude_date: str, project_id: str = "dr-sumaiya-com") -> list[dict[str, Any]]:
    if not history_path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    with history_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
                if rec.get("project_id") == project_id and rec.get("date_utc") != exclude_date:
                    rows.append(rec)
            except json.JSONDecodeError:
                continue
    rows.sort(key=lambda r: r.get("date_utc", ""))
    return rows[-MAX_BASELINE_DAYS:]


def _extract_forms_status(forms_doc: dict[str, Any] | None) -> dict[str, Any]:
    if not forms_doc:
        return {"available": False, "all_pass": True, "targets": {}}
    targets = {
        t.get("id"): t
        for t in forms_doc.get("targets", [])
        if str(t.get("id", "")).startswith("drsumaiya-")
    }
    all_pass = all(t.get("overall_status") == "PASS" for t in targets.values()) if targets else True
    return {"available": True, "all_pass": all_pass, "targets": targets}


def _extract_popularity_status(pop_doc: dict[str, Any] | None) -> dict[str, Any]:
    if not pop_doc:
        return {"available": False, "views_24h": None, "views_7d": None, "daily_avg_7d": None}
    for site in pop_doc.get("sites", []):
        if site.get("slug") == "dr-sumaiya-com":
            v24 = int(site.get("views_24h") or 0)
            v7 = int(site.get("views_7d") or 0)
            return {
                "available": True,
                "views_24h": v24,
                "views_7d": v7,
                "daily_avg_7d": round(v7 / 7.0, 1) if v7 > 0 else 0.0,
            }
    return {"available": False, "views_24h": None, "views_7d": None, "daily_avg_7d": None}


def _summarize_channels(channels_sources: list[dict[str, Any]]) -> dict[str, int]:
    """Aggregate human sessions by top-level acquisition channel."""
    summary: dict[str, int] = {}
    for row in channels_sources:
        dims = row.get("dimensions") or {}
        ch = dims.get("Channel") or str(row.get("key", "")).split(" / ")[0] or "Other"
        summary[ch] = summary.get(ch, 0) + int(row.get("human_sessions") or 0)
    return summary


def analyze_clarity_and_correlate(
    clarity_snapshot: dict[str, Any],
    history_rows: list[dict[str, Any]],
    upptime_health: dict[str, Any],
    forms_doc: dict[str, Any] | None = None,
    popularity_doc: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Detect Clarity anomalies against rolling baseline and run cross-source correlation."""
    totals = clarity_snapshot.get("totals", {})
    devices = clarity_snapshot.get("devices", {})
    browser_os_rows = clarity_snapshot.get("browser_os", [])
    country_rows = clarity_snapshot.get("countries", [])
    channel_rows = clarity_snapshot.get("channels_sources", [])
    critical_pages = clarity_snapshot.get("critical_pages", {})
    notable_urls = clarity_snapshot.get("notable_urls", [])

    human_sessions = int(totals.get("human_sessions") or 0)
    bot_sessions = int(totals.get("bot_sessions") or 0)
    distinct_users = int(totals.get("project_distinct_users") or totals.get("distinct_users") or 0)
    bot_share = float(totals.get("bot_share") or 0.0)

    # 1. Rolling baseline Z-scores for site-wide totals
    baseline_specs = [
        ("script_error_pct", "totals", "script_error_pct", 1.0, "high", 5.0),
        ("dead_click_pct", "totals", "dead_click_pct", 2.0, "high", 25.0),
        ("rage_click_pct", "totals", "rage_click_pct", 1.0, "high", 12.0),
        ("quickback_pct", "totals", "quickback_pct", 2.0, "high", 20.0),
        ("error_click_pct", "totals", "error_click_pct", 1.0, "high", 10.0),
        ("average_scroll_depth", "totals", "average_scroll_depth", 3.0, "low", None),
        ("average_active_time_sec", "totals", "average_active_time_sec", 5.0, "low", None),
        ("bot_share", "totals", "bot_share", 0.05, "high", 0.75),
        ("distinct_users", "totals", "project_distinct_users", 5.0, "low", None),
    ]

    z_metrics: dict[str, dict[str, Any]] = {}
    anomalies: list[dict[str, Any]] = []

    for metric_key, section, field, min_mad, direction, hard_limit in baseline_specs:
        current_val = float(totals.get(field) or 0.0)
        if metric_key == "distinct_users" and totals.get("project_distinct_users") is None:
            current_val = float(totals.get("distinct_users") or 0.0)

        hist_vals = []
        for h in history_rows:
            sec = h.get(section, {})
            val = sec.get(field)
            if val is None and metric_key == "distinct_users":
                val = sec.get("distinct_users")
            if val is not None:
                hist_vals.append(float(val))

        stats = compute_robust_z(current_val, hist_vals, min_mad=min_mad)
        stats["current"] = round(current_val, 3)
        z_metrics[metric_key] = stats

        is_rate_or_engagement = metric_key not in ("bot_share", "distinct_users")
        if is_rate_or_engagement and human_sessions < 15:
            continue

        z = stats["z_score"]
        triggered_z = False
        if z is not None:
            if direction == "high" and z >= Z_WARN:
                triggered_z = True
            elif direction == "low" and z <= -Z_WARN:
                triggered_z = True

        triggered_hard = False
        if hard_limit is not None:
            if metric_key == "bot_share":
                triggered_hard = current_val >= hard_limit and bot_sessions >= 50
            else:
                triggered_hard = current_val >= hard_limit and human_sessions >= 15

        if metric_key == "distinct_users" and stats["median"] is not None:
            if current_val == 0 and stats["median"] >= 15:
                triggered_hard = True

        if triggered_z or triggered_hard:
            severity = "high" if ((z is not None and abs(z) >= Z_CRIT) or triggered_hard) else "medium"
            anomalies.append({
                "scope": "site",
                "metric": metric_key,
                "severity": severity,
                "current": stats["current"],
                "baseline_median": stats["median"],
                "z_score": z,
                "reason": "hard_threshold" if triggered_hard else "robust_z_score",
            })

    # 2. Device isolation (Mobile vs PC)
    mobile_rec = devices.get("Mobile", {})
    pc_rec = devices.get("PC", {})
    device_anomalies: list[dict[str, Any]] = []
    if int(mobile_rec.get("human_sessions") or 0) >= 15:
        for m_field, hard_pct in (
            ("script_error_pct", 5.0),
            ("dead_click_pct", 20.0),
            ("rage_click_pct", 10.0),
            ("quickback_pct", 18.0),
            ("error_click_pct", 8.0),
        ):
            m_val = float(mobile_rec.get(m_field) or 0.0)
            p_val = float(pc_rec.get(m_field) or 0.0)
            hist_m = [
                float(h.get("devices", {}).get("Mobile", {}).get(m_field, 0.0))
                for h in history_rows
                if h.get("devices", {}).get("Mobile")
            ]
            m_stats = compute_robust_z(m_val, hist_m, min_mad=2.0)
            m_z = m_stats["z_score"]
            if ((m_z is not None and m_z >= Z_WARN) or m_val >= hard_pct) and m_val > max(p_val * 2.0, p_val + 8.0):
                device_anomalies.append({
                    "device": "Mobile",
                    "metric": m_field,
                    "mobile_value": m_val,
                    "pc_value": p_val,
                    "mobile_z": m_z,
                    "mobile_sessions": mobile_rec.get("human_sessions"),
                })

    # 3. Browser x OS isolation (catches Safari/iOS WebKit, in-app WebViews, Edge regressions)
    browser_os_anomalies: list[dict[str, Any]] = []
    for row in browser_os_rows:
        sess = int(row.get("human_sessions") or 0)
        if sess < 10:
            continue
        reasons = []
        if row.get("script_error_pct", 0.0) >= 5.0:
            reasons.append(f"script_errors {row['script_error_pct']}%")
        if row.get("dead_click_pct", 0.0) >= 25.0:
            reasons.append(f"dead_clicks {row['dead_click_pct']}%")
        if row.get("rage_click_pct", 0.0) >= 12.0:
            reasons.append(f"rage_clicks {row['rage_click_pct']}%")
        if row.get("error_click_pct", 0.0) >= 10.0:
            reasons.append(f"error_clicks {row['error_click_pct']}%")
        if reasons:
            is_high = row.get("script_error_pct", 0.0) >= 5.0 or (sess >= 20 and row.get("dead_click_pct", 0.0) >= 25.0) or row.get("error_click_pct", 0.0) >= 10.0
            browser_os_anomalies.append({
                "browser_os": row["key"],
                "sessions": sess,
                "severity": "high" if is_high else "medium",
                "reasons": reasons,
                "script_error_pct": row.get("script_error_pct", 0.0),
                "dead_click_pct": row.get("dead_click_pct", 0.0),
                "rage_click_pct": row.get("rage_click_pct", 0.0),
                "error_click_pct": row.get("error_click_pct", 0.0),
            })

    # 4. Country bot & geo-bounce insights
    bot_countries = sorted(
        [c for c in country_rows if int(c.get("bot_sessions") or 0) >= 10],
        key=lambda c: c.get("bot_sessions", 0),
        reverse=True,
    )[:5]
    geo_bounce_anomalies = [
        c for c in country_rows
        if int(c.get("human_sessions") or 0) >= 10 and float(c.get("quickback_pct") or 0.0) >= 20.0
    ]

    # 5. Acquisition channel context & drop attribution
    channel_totals = _summarize_channels(channel_rows)
    channel_drops: list[str] = []
    if channel_totals:
        hist_with_channels = [h for h in history_rows if h.get("channels_sources")]
        if len(hist_with_channels) >= MIN_BASELINE_DAYS:
            for ch_name in ("OrganicSearch", "Direct", "Social", "Referral"):
                cur_ch = float(channel_totals.get(ch_name, 0))
                hist_ch = [float(_summarize_channels(h["channels_sources"]).get(ch_name, 0)) for h in hist_with_channels]
                ch_stats = compute_robust_z(cur_ch, hist_ch, min_mad=3.0)
                if ch_stats["median"] and ch_stats["median"] >= 10 and ch_stats["z_score"] is not None and ch_stats["z_score"] <= -Z_WARN:
                    channel_drops.append(f"{ch_name} dropped to {int(cur_ch)} (median {ch_stats['median']}, z={ch_stats['z_score']})")

    # 6. Critical funnel pages & high-traffic URL checks
    url_faults: list[dict[str, Any]] = []
    for path, page in critical_pages.items():
        if path == "/":
            continue
        sess = int(page.get("human_sessions") or 0)
        if page.get("script_errors", 0) >= 1 or page.get("error_clicks", 0) >= 2 or (sess >= 5 and page.get("dead_clicks", 0) >= 3):
            url_faults.append({
                "url": f"{clarity_snapshot.get('domain', 'https://drsumaiya.com')}{path}",
                "critical_funnel": True,
                "sessions": sess,
                "script_errors": page.get("script_errors", 0),
                "dead_clicks": page.get("dead_clicks", 0),
                "error_clicks": page.get("error_clicks", 0),
                "rage_clicks": page.get("rage_clicks", 0),
            })

    for u in notable_urls:
        sess = int(u.get("human_sessions") or 0)
        if sess < 10:
            continue
        if (
            u.get("script_error_pct", 0.0) >= 10.0
            or u.get("dead_click_pct", 0.0) >= 35.0
            or u.get("rage_click_pct", 0.0) >= 15.0
            or u.get("error_click_pct", 0.0) >= 15.0
        ):
            url_faults.append({
                "url": u["key"],
                "critical_funnel": False,
                "sessions": sess,
                "script_errors": u.get("script_errors", 0),
                "dead_clicks": u.get("dead_clicks", 0),
                "error_clicks": u.get("error_clicks", 0),
                "rage_clicks": u.get("rage_clicks", 0),
            })

    # 7. Cross-Source Correlation Engine
    forms_status = _extract_forms_status(forms_doc)
    pop_status = _extract_popularity_status(popularity_doc)
    correlations: list[dict[str, Any]] = []

    ux_spike_metrics = {
        a["metric"] for a in anomalies
        if a["metric"] in ("script_error_pct", "dead_click_pct", "error_click_pct", "rage_click_pct")
    }
    has_latency_spike = len(upptime_health.get("latency_spikes", [])) > 0
    has_flapping_or_down = len(upptime_health.get("flapping_or_down", [])) > 0
    has_quickback_or_scroll = any(
        a["metric"] in ("quickback_pct", "average_scroll_depth", "average_active_time_sec")
        for a in anomalies
    )
    has_bot_surge = any(a["metric"] == "bot_share" for a in anomalies)
    has_user_drop = any(a["metric"] == "distinct_users" for a in anomalies)

    if upptime_health.get("all_up", True) and (ux_spike_metrics or url_faults):
        correlations.append({
            "id": "silent-frontend-breakage",
            "severity": "high",
            "title": "Silent Frontend / UX Breakage (HTTP 200 OK)",
            "signals": [
                f"Upptime endpoints operational ({len(upptime_health.get('endpoints', []))} checked)",
                f"Synthetic forms status: {'PASS' if forms_status['all_pass'] else 'FAIL'}",
                f"Clarity UX anomalies: {', '.join(sorted(ux_spike_metrics)) or 'URL-level funnel faults'}",
            ],
            "likely_root_cause": "Broken WordPress plugin JS, theme asset conflict, or client-side form/button handler failure invisible to HTTP 200 probes.",
            "recommended_actions": [
                "Inspect browser console errors on affected URLs listed in clarity/summary.md.",
                "Review recent WordPress plugin/theme updates and JS minification/defer rules.",
                "Test /inquiry-form/ and /form/ interactive submission in mobile & desktop browsers.",
            ],
        })

    if device_anomalies:
        correlations.append({
            "id": "mobile-ux-regression",
            "severity": "high",
            "title": "Mobile-Only UX Regression Detected",
            "signals": [
                f"{d['metric']}: Mobile {d['mobile_value']}% vs PC {d['pc_value']}% ({d['mobile_sessions']} mobile sessions)"
                for d in device_anomalies
            ],
            "likely_root_cause": "Responsive CSS layout shift, overlapping sticky banner/popup, or broken mobile navigation drawer.",
            "recommended_actions": [
                "Inspect Mobile Clarity recordings/heatmaps for tap targets with high dead/rage clicks.",
                "Check viewport overflow, sticky CTA banners, and mobile menu JS on 375px viewports.",
            ],
        })

    if browser_os_anomalies:
        top_sev = "high" if any(b["severity"] == "high" for b in browser_os_anomalies) else "medium"
        correlations.append({
            "id": "browser-os-ux-regression",
            "severity": top_sev,
            "title": "Browser / OS Specific UX Friction",
            "signals": [
                f"{b['browser_os']} ({b['sessions']} sessions): {', '.join(b['reasons'])}"
                for b in browser_os_anomalies[:5]
            ],
            "likely_root_cause": "Browser-specific JS compatibility issue (e.g., iOS Safari WebKit, in-app WebView, or Edge CSS/script handling).",
            "recommended_actions": [
                "Reproduce on the flagged Browser/OS pairing (check Clarity session recordings filtered by Browser & OS).",
                "Audit polyfills, date/input widgets, and click handlers on affected browsers.",
            ],
        })

    if has_latency_spike and (has_quickback_or_scroll or geo_bounce_anomalies):
        spike_names = ", ".join(ep["name"] for ep in upptime_health["latency_spikes"])
        geo_note = (
            f"High quickbacks in: {', '.join(c['key'] for c in geo_bounce_anomalies[:3])}"
            if geo_bounce_anomalies
            else "Clarity quickback spike or engagement/scroll depth drop"
        )
        correlations.append({
            "id": "latency-bounce-correlation",
            "severity": "high",
            "title": "Origin Slowdown Causing Visitor Bounces",
            "signals": [
                f"Upptime latency spike on: {spike_names}",
                geo_note,
            ],
            "likely_root_cause": "Slow WordPress database queries, PHP worker saturation, or uncached requests causing users to abandon before render.",
            "recommended_actions": [
                "Check Hostinger resource usage, slow MySQL queries, and PHP-FPM workers.",
                "Verify page caching / LiteSpeed / Cloudflare cache hit ratios.",
            ],
        })

    if has_bot_surge:
        bot_z = z_metrics["bot_share"]["z_score"]
        sev = "high" if (has_latency_spike or bot_share >= 0.80 or (bot_z is not None and bot_z >= Z_CRIT)) else "medium"
        top_geo = ", ".join(f"{c['key']} ({c['bot_sessions']} bots)" for c in bot_countries[:3])
        signals = [
            f"Bot sessions: {bot_sessions} vs Human sessions: {human_sessions} (bot share: {bot_share*100:.1f}%)",
            f"Upptime latency spike: {'Yes' if has_latency_spike else 'No'}",
        ]
        if top_geo:
            signals.append(f"Top bot-origin countries: {top_geo}")
        correlations.append({
            "id": "bot-surge-latency" if has_latency_spike else "bot-traffic-surge",
            "severity": sev,
            "title": "Bot / Scraper Traffic Surge" + (" + Latency Spike" if has_latency_spike else ""),
            "signals": signals,
            "likely_root_cause": "Aggressive crawler, AI scraper burst, or automated probing targeting tag/archive or REST endpoints.",
            "recommended_actions": [
                "Review bot hotspot URLs and top bot-origin countries in clarity/summary.md and server access logs.",
                "Apply WAF rate-limiting or bot challenge rules for abusive User-Agents/ASNs.",
            ],
        })

    if has_user_drop or channel_drops:
        v24 = pop_status.get("views_24h")
        avg7 = pop_status.get("daily_avg_7d")
        if has_user_drop and pop_status["available"] and avg7 and avg7 > 0 and v24 is not None and v24 >= 0.5 * avg7:
            correlations.append({
                "id": "clarity-tracking-loss",
                "severity": "medium",
                "title": "Clarity Tracking Snippet Drop (Origin Traffic Stable)",
                "signals": [
                    f"Clarity distinct users dropped to {distinct_users} (baseline median {z_metrics['distinct_users']['median']})",
                    f"WordPress origin views remain healthy ({v24} vs 7d avg {avg7}/day)",
                ],
                "likely_root_cause": "Clarity script removed, blocked by consent banner/CSP header, or broken by WP cache/JS optimization.",
                "recommended_actions": [
                    "Verify Clarity tracking snippet loads in page source without CSP or console errors.",
                    "Check recent WP Rocket / LiteSpeed JS delay/combine settings.",
                ],
            })
        else:
            signals = [
                f"Clarity distinct users: {distinct_users} (baseline median {z_metrics['distinct_users']['median']})",
                f"Origin 24h views: {v24 if v24 is not None else 'N/A'} (7d avg {avg7 if avg7 is not None else 'N/A'})",
            ]
            signals.extend(channel_drops)
            correlations.append({
                "id": "real-traffic-drop",
                "severity": "medium",
                "title": "Human Traffic Drop Across Clarity" + (" & Origin Views" if pop_status["available"] else ""),
                "signals": signals,
                "likely_root_cause": "SEO ranking/indexing dip, broken social/campaign link, or multi-hour outage.",
                "recommended_actions": [
                    "Check seo/latest.json, links/latest.json, and Google Search Console for indexing drops.",
                    "Verify acquisition channels (OrganicSearch vs Social/Referral) in clarity/summary.md.",
                ],
            })

    if has_flapping_or_down:
        flapping_names = ", ".join(ep["name"] for ep in upptime_health["flapping_or_down"])
        correlations.append({
            "id": "upptime-flapping",
            "severity": "high",
            "title": "Endpoint Instability / Status Flapping",
            "signals": [f"Affected endpoints: {flapping_names}"],
            "likely_root_cause": "Intermittent origin 5xx errors, TLS/WAF drops, or upstream hosting instability.",
            "recommended_actions": [
                "Inspect Upptime commit history and Hostinger uptime/error logs for the affected endpoints.",
            ],
        })

    baseline_days = len(history_rows)
    overall_status = "healthy"
    if any(c["severity"] == "high" for c in correlations):
        overall_status = "critical"
    elif correlations or anomalies:
        overall_status = "warning"

    return {
        "date_utc": clarity_snapshot["date_utc"],
        "timestamp": clarity_snapshot["timestamp"],
        "project_id": clarity_snapshot["project_id"],
        "project_name": clarity_snapshot["project_name"],
        "overall_status": overall_status,
        "baseline_days": baseline_days,
        "baseline_mode": "robust_z_score" if baseline_days >= MIN_BASELINE_DAYS else "cold_start_hard_thresholds",
        "summary_metrics": {
            "human_sessions": human_sessions,
            "bot_sessions": bot_sessions,
            "distinct_users": distinct_users,
            "bot_share": bot_share,
            "bot_to_human_ratio": totals.get("bot_to_human_ratio", 0.0),
            "script_errors": int(totals.get("script_errors") or 0),
            "dead_clicks": int(totals.get("dead_clicks") or 0),
            "rage_clicks": int(totals.get("rage_clicks") or 0),
            "quickback_clicks": int(totals.get("quickback_clicks") or 0),
            "error_clicks": int(totals.get("error_clicks") or 0),
            "average_scroll_depth": float(totals.get("average_scroll_depth") or 0.0),
            "average_active_time_sec": float(totals.get("average_active_time_sec") or 0.0),
        },
        "z_metrics": z_metrics,
        "anomalies": anomalies,
        "device_anomalies": device_anomalies,
        "browser_os_anomalies": browser_os_anomalies,
        "bot_countries": bot_countries,
        "geo_bounce_anomalies": geo_bounce_anomalies,
        "channel_totals": channel_totals,
        "channel_drops": channel_drops,
        "url_faults": url_faults,
        "upptime_health": upptime_health,
        "forms_all_pass": forms_status["all_pass"],
        "popularity_context": pop_status,
        "correlations": correlations,
    }


def build_summary_markdown(report: dict[str, Any], snapshot: dict[str, Any]) -> str:
    status_icon = {"healthy": "🟢 Healthy", "warning": "🟡 Warning", "critical": "🔴 Critical"}.get(
        report["overall_status"], "⚪ Unknown"
    )
    m = report["summary_metrics"]
    lines = [
        f"# 🔍 Clarity UX & Upptime Correlation Report — {report['project_name']}",
        f"*Date: `{report['date_utc']}` • Audited: `{report['timestamp']}` • Profile: `{snapshot.get('profile', 'core')}` • Status: **{status_icon}** • Baseline: `{report['baseline_days']}d` (`{report['baseline_mode']}`)*",
        "",
        "## 📊 Daily Real-User & Bot Summary",
        "| Metric | Value | Baseline Median | Robust Z-Score |",
        "| :--- | :---: | :---: | :---: |",
    ]

    z_map = report["z_metrics"]
    summary_rows = [
        ("Human Sessions", f"{m['human_sessions']:,}", "—", "—"),
        ("Distinct Users (Project)", f"{m['distinct_users']:,}", str(z_map["distinct_users"]["median"] or "—"), str(z_map["distinct_users"]["z_score"] if z_map["distinct_users"]["z_score"] is not None else "cold-start")),
        ("Bot Sessions", f"{m['bot_sessions']:,}", "—", "—"),
        ("Bot Share (`bots / all`)", f"{m['bot_share']*100:.1f}%", str(round(z_map["bot_share"]["median"]*100, 1)) + "%" if z_map["bot_share"]["median"] is not None else "—", str(z_map["bot_share"]["z_score"] if z_map["bot_share"]["z_score"] is not None else "cold-start")),
        ("Script Errors (`%`)", f"{m['script_errors']} ({z_map['script_error_pct']['current']:.2f}%)", str(z_map["script_error_pct"]["median"] if z_map["script_error_pct"]["median"] is not None else "—"), str(z_map["script_error_pct"]["z_score"] if z_map["script_error_pct"]["z_score"] is not None else "cold-start")),
        ("Dead Clicks (`%`)", f"{m['dead_clicks']} ({z_map['dead_click_pct']['current']:.2f}%)", str(z_map["dead_click_pct"]["median"] if z_map["dead_click_pct"]["median"] is not None else "—"), str(z_map["dead_click_pct"]["z_score"] if z_map["dead_click_pct"]["z_score"] is not None else "cold-start")),
        ("Rage Clicks (`%`)", f"{m['rage_clicks']} ({z_map['rage_click_pct']['current']:.2f}%)", str(z_map["rage_click_pct"]["median"] if z_map["rage_click_pct"]["median"] is not None else "—"), str(z_map["rage_click_pct"]["z_score"] if z_map["rage_click_pct"]["z_score"] is not None else "cold-start")),
        ("Quickbacks (`%`)", f"{m['quickback_clicks']} ({z_map['quickback_pct']['current']:.2f}%)", str(z_map["quickback_pct"]["median"] if z_map["quickback_pct"]["median"] is not None else "—"), str(z_map["quickback_pct"]["z_score"] if z_map["quickback_pct"]["z_score"] is not None else "cold-start")),
        ("Avg Scroll Depth", f"{m['average_scroll_depth']:.1f}%", str(z_map["average_scroll_depth"]["median"] if z_map["average_scroll_depth"]["median"] is not None else "—"), str(z_map["average_scroll_depth"]["z_score"] if z_map["average_scroll_depth"]["z_score"] is not None else "cold-start")),
        ("Avg Active Time", f"{m['average_active_time_sec']:.1f}s", str(z_map["average_active_time_sec"]["median"] if z_map["average_active_time_sec"]["median"] is not None else "—"), str(z_map["average_active_time_sec"]["z_score"] if z_map["average_active_time_sec"]["z_score"] is not None else "cold-start")),
    ]
    for label, val, med, z_str in summary_rows:
        lines.append(f"| **{label}** | {val} | {med} | `{z_str}` |")

    lines.append("")
    lines.append("## 🔗 Cross-Source Correlation Findings")
    if report["correlations"]:
        for c in report["correlations"]:
            badge = "🔴 HIGH" if c["severity"] == "high" else "🟡 MEDIUM"
            lines.append(f"### {badge}: {c['title']} (`{c['id']}`)")
            lines.append(f"- **Likely Root Cause:** {c['likely_root_cause']}")
            for sig in c["signals"]:
                lines.append(f"- Signal: {sig}")
            lines.append("")
    else:
        lines.append("*No cross-source anomalies or frontend/infra correlations triggered.*")
        lines.append("")

    devices = snapshot.get("devices", {})
    if devices:
        lines.append("## 📱 Device Isolation (Mobile vs PC vs Tablet)")
        lines.append("| Device | Human Sessions | Bot Sessions | Dead Click % | Rage Click % | Script Errors | Scroll Depth | Active Time |")
        lines.append("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
        for dev_name in ("Mobile", "PC", "Tablet", "Other"):
            d = devices.get(dev_name)
            if not d:
                continue
            lines.append(
                f"| **{dev_name}** | {d['human_sessions']} | {d['bot_sessions']} | "
                f"{d['dead_click_pct']:.2f}% | {d['rage_click_pct']:.2f}% | {d['script_errors']} | "
                f"{d['average_scroll_depth']:.1f}% | {d['active_time_sec']}s |"
            )
        lines.append("")

    browser_os = snapshot.get("browser_os", [])
    if browser_os:
        lines.append("## 🌐 Top Browser × OS Pairings")
        lines.append("| Browser / OS | Human Sessions | Bot Sessions | Dead Click % | Script Errors | Scroll Depth |")
        lines.append("| :--- | :---: | :---: | :---: | :---: | :---: |")
        for row in browser_os[:10]:
            lines.append(
                f"| **{row['key']}** | {row['human_sessions']} | {row['bot_sessions']} | "
                f"{row['dead_click_pct']:.2f}% | {row['script_errors']} | {row['average_scroll_depth']:.1f}% |"
            )
        lines.append("")

    countries = snapshot.get("countries", [])
    if countries:
        lines.append("## 🌍 Top Countries (Human vs Bot Traffic)")
        lines.append("| Country | Human Sessions | Bot Sessions | Bot Share | Quickback % | Scroll Depth |")
        lines.append("| :--- | :---: | :---: | :---: | :---: | :---: |")
        for c in countries[:10]:
            lines.append(
                f"| **{c['key']}** | {c['human_sessions']} | {c['bot_sessions']} | "
                f"{c['bot_share']*100:.1f}% | {c['quickback_pct']:.2f}% | {c['average_scroll_depth']:.1f}% |"
            )
        lines.append("")

    channels = snapshot.get("channels_sources", [])
    if channels:
        lines.append("## 📣 Acquisition Channels & Sources")
        lines.append("| Channel / Source | Human Sessions | Bot Sessions | Dead Click % | Quickback % | Scroll Depth |")
        lines.append("| :--- | :---: | :---: | :---: | :---: | :---: |")
        for ch in channels[:10]:
            lines.append(
                f"| **{ch['key']}** | {ch['human_sessions']} | {ch['bot_sessions']} | "
                f"{ch['dead_click_pct']:.2f}% | {ch['quickback_pct']:.2f}% | {ch['average_scroll_depth']:.1f}% |"
            )
        lines.append("")

    upptime_eps = report["upptime_health"].get("endpoints", [])
    if upptime_eps:
        lines.append("## ⚡ Upptime Infrastructure Context (24h vs 7d)")
        lines.append("| Endpoint | Status | 24h Avg | 7d Avg | 24h p95 | Latency Spike |")
        lines.append("| :--- | :---: | :---: | :---: | :---: | :---: |")
        for ep in upptime_eps:
            p95 = f"{ep['p95_ms_24h']} ms" if ep.get("p95_ms_24h") is not None else "N/A"
            flag = "⚠️ Yes" if ep["latency_spike"] else "✅ No"
            lines.append(
                f"| **{ep['name']}** | `{ep['status']}` | {ep['time_day_ms']} ms | {ep['time_week_ms']} ms | {p95} | {flag} |"
            )
        lines.append("")

    hotspots = snapshot.get("bot_hotspots", [])
    if hotspots:
        lines.append("## 🤖 Top Bot Traffic Hotspots (24h)")
        lines.append("| URL | Bot Sessions | Human Sessions | Bot Share |")
        lines.append("| :--- | :---: | :---: | :---: |")
        for h in hotspots[:8]:
            lines.append(f"| `{h['key']}` | **{h['bot_sessions']}** | {h['human_sessions']} | {h['bot_share']*100:.1f}% |")
        lines.append("")

    return "\n".join(lines)


def _load_json_if_exists(path: Path) -> Any:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Correlate Clarity UX metrics with Upptime, Forms, and Popularity.")
    parser.add_argument("--clarity-dir", default="clarity", help="Clarity directory (default: clarity)")
    parser.add_argument("--history-summary", default="history/summary.json", help="Upptime summary.json path")
    parser.add_argument("--forms-latest", default="forms/latest.json", help="Forms latest.json path")
    parser.add_argument("--popularity-latest", default="popularity/latest.json", help="Popularity latest.json path")
    parser.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", ""), help="GitHub repo owner/name")
    args = parser.parse_args(argv)

    clarity_dir = Path(args.clarity_dir)
    latest_doc = _load_json_if_exists(clarity_dir / "latest.json")
    if not latest_doc or not latest_doc.get("primary"):
        print(f"❌ Missing or empty {clarity_dir / 'latest.json'}. Run collect_clarity_insights.py first.", file=sys.stderr)
        return 1

    snapshot = latest_doc["primary"]
    history_rows = load_clarity_history(
        clarity_dir / "history.jsonl",
        exclude_date=snapshot["date_utc"],
        project_id=snapshot["project_id"],
    )

    summary_items = _load_json_if_exists(Path(args.history_summary)) or []
    status_issues = _fetch_recent_status_issues(args.repo or None)
    upptime_health = evaluate_upptime_health(summary_items, status_issues=status_issues)
    forms_doc = _load_json_if_exists(Path(args.forms_latest))
    popularity_doc = _load_json_if_exists(Path(args.popularity_latest))

    report = analyze_clarity_and_correlate(
        snapshot,
        history_rows,
        upptime_health,
        forms_doc=forms_doc,
        popularity_doc=popularity_doc,
    )
    summary_md = build_summary_markdown(report, snapshot)

    (clarity_dir / "anomalies.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (clarity_dir / "summary.md").write_text(summary_md, encoding="utf-8")

    print(
        f"✅ Correlation complete: status={report['overall_status']} | "
        f"anomalies={len(report['anomalies'])} | correlations={len(report['correlations'])}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
