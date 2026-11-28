#!/usr/bin/env python3
"""
collect_clarity_insights.py - Daily Clarity Telemetry Collector.

Supports two quota-budgeted profiles within Microsoft Clarity's 10 requests/day limit:
  - core (2 calls): dimension1=URL, dimension1=Device (+ optional conditional OS)
  - full (5 calls): URL, Device, Browser&OS, Country, Channel&Source
  - auto (default): selects 'full' at >=12:00 UTC or if today's full dimensions are
    not yet recorded; selects 'core' otherwise (2 + 5 = 7 scheduled calls/day).

Writes clarity/latest.json and upserts today's UTC snapshot into clarity/history.jsonl.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from clarity_client import (
    ClarityAPIError,
    compute_bot_metrics,
    fetch_live_insights,
    load_projects_config,
    parse_clarity_payload,
)


def _normalize_url_path(url_str: str) -> str:
    try:
        parsed = urllib.parse.urlsplit(url_str)
        path = parsed.path or "/"
        if not path.endswith("/") and "." not in Path(path).name:
            path = path + "/"
        return path
    except Exception:
        return "/"


def _aggregate_url_records(url_records: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute site-wide totals and session-weighted UX rates across URL rows."""
    human_sessions = sum(r["human_sessions"] for r in url_records)
    bot_sessions = sum(r["bot_sessions"] for r in url_records)
    sum_url_distinct_users = sum(r["distinct_users"] for r in url_records)
    bot_share, bot_to_human = compute_bot_metrics(human_sessions, bot_sessions)

    totals: dict[str, Any] = {
        "human_sessions": human_sessions,
        "bot_sessions": bot_sessions,
        "distinct_users": sum_url_distinct_users,
        "url_count_total": len(url_records),
        "url_count_human": sum(1 for r in url_records if r["human_sessions"] > 0),
        "url_count_bot_only": sum(1 for r in url_records if r["human_sessions"] == 0 and r["bot_sessions"] > 0),
        "bot_share": bot_share,
        "bot_to_human_ratio": bot_to_human,
    }

    ux_fields = [
        ("dead_clicks", "dead_click_pct"),
        ("excessive_scrolls", "excessive_scroll_pct"),
        ("rage_clicks", "rage_click_pct"),
        ("quickback_clicks", "quickback_pct"),
        ("script_errors", "script_error_pct"),
        ("error_clicks", "error_click_pct"),
    ]

    ux_weight_total = sum(r["ux_sessions_base"] for r in url_records if r["ux_sessions_base"] > 0)
    for count_key, pct_key in ux_fields:
        totals[count_key] = sum(r[count_key] for r in url_records)
        if ux_weight_total > 0:
            weighted = sum(
                r[pct_key] * r["ux_sessions_base"]
                for r in url_records
                if r["ux_sessions_base"] > 0
            ) / ux_weight_total
            totals[pct_key] = round(weighted, 2)
        else:
            totals[pct_key] = 0.0

    human_rows = [r for r in url_records if r["human_sessions"] > 0]
    human_weight = sum(r["human_sessions"] for r in human_rows)
    if human_weight > 0:
        totals["average_scroll_depth"] = round(
            sum(r["average_scroll_depth"] * r["human_sessions"] for r in human_rows) / human_weight,
            2,
        )
        totals["average_total_time_sec"] = round(
            sum(r["total_time_sec"] * r["human_sessions"] for r in human_rows) / human_weight,
            2,
        )
        totals["average_active_time_sec"] = round(
            sum(r["active_time_sec"] * r["human_sessions"] for r in human_rows) / human_weight,
            2,
        )
    else:
        totals["average_scroll_depth"] = 0.0
        totals["average_total_time_sec"] = 0.0
        totals["average_active_time_sec"] = 0.0

    return totals


def _extract_critical_pages(
    url_records: list[dict[str, Any]],
    critical_paths: list[str],
) -> dict[str, dict[str, Any]]:
    """Aggregate metrics for key conversion/landing paths (ignoring URL fragments/query)."""
    by_path: dict[str, list[dict[str, Any]]] = {p: [] for p in critical_paths}
    for rec in url_records:
        path = _normalize_url_path(rec["key"])
        if path in by_path:
            by_path[path].append(rec)

    result: dict[str, dict[str, Any]] = {}
    for path, rows in by_path.items():
        if not rows:
            result[path] = {
                "path": path,
                "human_sessions": 0,
                "bot_sessions": 0,
                "distinct_users": 0,
                "dead_clicks": 0,
                "dead_click_pct": 0.0,
                "rage_clicks": 0,
                "rage_click_pct": 0.0,
                "quickback_clicks": 0,
                "quickback_pct": 0.0,
                "script_errors": 0,
                "script_error_pct": 0.0,
                "error_clicks": 0,
                "error_click_pct": 0.0,
                "average_scroll_depth": 0.0,
                "active_time_sec": 0.0,
            }
            continue
        agg = _aggregate_url_records(rows)
        result[path] = {
            "path": path,
            "human_sessions": agg["human_sessions"],
            "bot_sessions": agg["bot_sessions"],
            "distinct_users": agg["distinct_users"],
            "dead_clicks": agg["dead_clicks"],
            "dead_click_pct": agg["dead_click_pct"],
            "rage_clicks": agg["rage_clicks"],
            "rage_click_pct": agg["rage_click_pct"],
            "quickback_clicks": agg["quickback_clicks"],
            "quickback_pct": agg["quickback_pct"],
            "script_errors": agg["script_errors"],
            "script_error_pct": agg["script_error_pct"],
            "error_clicks": agg["error_clicks"],
            "error_click_pct": agg["error_click_pct"],
            "average_scroll_depth": agg["average_scroll_depth"],
            "active_time_sec": agg["average_active_time_sec"],
        }
    return result


def _should_trigger_os_breakdown(device_map: dict[str, dict[str, Any]]) -> bool:
    """Return True if Mobile or PC exhibits an acute UX/error spike worth an extra OS call."""
    for dev in ("Mobile", "PC"):
        rec = device_map.get(dev)
        if not rec or rec["human_sessions"] < 10:
            continue
        if rec["script_errors"] >= 3 or rec["dead_click_pct"] >= 20.0 or rec["rage_click_pct"] >= 10.0:
            return True
    return False


def resolve_fetch_profile(
    requested_profile: str,
    existing_latest: dict[str, Any] | None,
    project_id: str,
    now_utc: datetime,
) -> str:
    """Resolve 'auto' into 'core' (2 calls, morning) or 'full' (5 calls, >=12:00 UTC)."""
    if requested_profile in ("core", "full"):
        return requested_profile
    return "full" if now_utc.hour >= 12 else "core"


def _find_existing_project_snapshot(
    existing_latest: dict[str, Any] | None,
    date_utc: str,
    project_id: str,
) -> dict[str, Any] | None:
    if not existing_latest or existing_latest.get("date_utc") != date_utc:
        return None
    for proj in existing_latest.get("projects", []):
        if proj.get("project_id") == project_id:
            return proj
    return None


def build_project_snapshot(
    project: dict[str, Any],
    url_payload: list[dict[str, Any]],
    device_payload: list[dict[str, Any]],
    os_payload: list[dict[str, Any]] | None,
    now_utc: datetime,
    api_calls_used: int,
    *,
    browser_os_payload: list[dict[str, Any]] | None = None,
    country_payload: list[dict[str, Any]] | None = None,
    channel_source_payload: list[dict[str, Any]] | None = None,
    prior_same_day: dict[str, Any] | None = None,
    profile: str = "core",
) -> dict[str, Any]:
    """Build a normalized daily snapshot dictionary for a Clarity project."""
    url_records = parse_clarity_payload(
        url_payload,
        dimension_key="Url",
        allowed_hosts=project.get("hosts"),
    )
    device_records = parse_clarity_payload(device_payload, dimension_key="Device")
    device_map = {r["key"]: r for r in device_records}

    totals = _aggregate_url_records(url_records)
    totals["project_distinct_users"] = sum(r["distinct_users"] for r in device_records)

    critical_pages = _extract_critical_pages(
        url_records,
        project.get("critical_paths") or ["/", "/inquiry-form/", "/form/"],
    )

    ux_fault_urls = [
        r for r in url_records
        if r["script_errors"] > 0 or r["error_clicks"] > 0 or r["rage_clicks"] > 0 or r["dead_clicks"] > 0
    ]
    top_human_urls = [r for r in url_records if r["human_sessions"] > 0][:25]
    seen_urls: set[str] = set()
    notable_urls: list[dict[str, Any]] = []
    for r in top_human_urls + ux_fault_urls:
        if r["key"] not in seen_urls:
            seen_urls.add(r["key"])
            notable_urls.append(r)

    bot_hotspots = sorted(
        [r for r in url_records if r["bot_sessions"] > 0],
        key=lambda r: (r["bot_sessions"], -r["human_sessions"]),
        reverse=True,
    )[:10]

    os_breakdown = parse_clarity_payload(os_payload, dimension_key="OS") if os_payload else []
    browser_os = (
        parse_clarity_payload(browser_os_payload, dimension_key=("Browser", "OS"))
        if browser_os_payload is not None
        else (prior_same_day.get("browser_os", []) if prior_same_day else [])
    )
    countries = (
        parse_clarity_payload(country_payload, dimension_key="Country")
        if country_payload is not None
        else (prior_same_day.get("countries", []) if prior_same_day else [])
    )
    channels_sources = (
        parse_clarity_payload(channel_source_payload, dimension_key=("Channel", "Source"))
        if channel_source_payload is not None
        else (prior_same_day.get("channels_sources", []) if prior_same_day else [])
    )

    return {
        "date_utc": now_utc.strftime("%Y-%m-%d"),
        "timestamp": now_utc.strftime("%Y-%m-%d %H:%M:%S UTC"),
        "project_id": project["id"],
        "project_name": project["name"],
        "domain": project["domain"],
        "hosts": project.get("hosts", []),
        "num_of_days": 1,
        "profile": profile,
        "api_calls_used": api_calls_used,
        "totals": totals,
        "devices": device_map,
        "os_breakdown": os_breakdown,
        "browser_os": browser_os,
        "countries": countries,
        "channels_sources": channels_sources,
        "critical_pages": critical_pages,
        "notable_urls": notable_urls,
        "bot_hotspots": bot_hotspots,
    }


def upsert_history_jsonl(history_path: Path, snapshot: dict[str, Any], max_days: int = 90) -> list[dict[str, Any]]:
    """
    Upsert snapshot into history.jsonl keyed by (date_utc, project_id) so re-runs are idempotent.
    Stores compact historical records (totals, devices, critical pages, and top dimension slices).
    """
    compact = {
        "date_utc": snapshot["date_utc"],
        "timestamp": snapshot["timestamp"],
        "project_id": snapshot["project_id"],
        "profile": snapshot.get("profile", "core"),
        "totals": snapshot["totals"],
        "devices": snapshot["devices"],
        "browser_os": snapshot.get("browser_os", [])[:20],
        "countries": snapshot.get("countries", [])[:15],
        "channels_sources": snapshot.get("channels_sources", [])[:20],
        "critical_pages": snapshot["critical_pages"],
        "notable_urls": snapshot["notable_urls"][:15],
    }

    records: list[dict[str, Any]] = []
    if history_path.is_file():
        with history_path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    item = json.loads(line)
                    if item.get("date_utc") == compact["date_utc"] and item.get("project_id") == compact["project_id"]:
                        continue
                    records.append(item)
                except json.JSONDecodeError:
                    continue

    records.append(compact)
    records.sort(key=lambda r: (r.get("date_utc", ""), r.get("project_id", "")))
    if max_days > 0 and len(records) > max_days:
        records = records[-max_days:]

    history_path.parent.mkdir(parents=True, exist_ok=True)
    with history_path.open("w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    return records


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Collect daily Microsoft Clarity insights for Upptime.")
    parser.add_argument("--out-dir", default="clarity", help="Output directory (default: clarity)")
    parser.add_argument("--profile", choices=("auto", "core", "full"), default="auto", help="API call budget profile")
    parser.add_argument("--input-url", help="Optional local JSON fixture for dimension1=URL (0 API calls)")
    parser.add_argument("--input-device", help="Optional local JSON fixture for dimension1=Device (0 API calls)")
    parser.add_argument("--input-os", help="Optional local JSON fixture for dimension1=OS")
    parser.add_argument("--input-browser-os", help="Optional local JSON fixture for Browser&OS")
    parser.add_argument("--input-country", help="Optional local JSON fixture for Country")
    parser.add_argument("--input-channel-source", help="Optional local JSON fixture for Channel&Source")
    parser.add_argument("--skip-fetch", action="store_true", help="Skip live Clarity API calls if latest.json exists")
    parser.add_argument("--conditional-os", action="store_true", help="Allow conditional OS call in core profile")
    args = parser.parse_args(argv)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    latest_path = out_dir / "latest.json"
    history_path = out_dir / "history.jsonl"

    if args.skip_fetch:
        if latest_path.is_file():
            print(f"⏭️ --skip-fetch enabled; keeping existing {latest_path}")
            return 0
        print(f"⚠️ --skip-fetch enabled but {latest_path} does not exist.", file=sys.stderr)
        return 1

    existing_latest = None
    if latest_path.is_file():
        try:
            existing_latest = json.loads(latest_path.read_text(encoding="utf-8"))
        except Exception:
            existing_latest = None

    projects = load_projects_config()
    now_utc = datetime.now(timezone.utc)
    snapshots: list[dict[str, Any]] = []

    for project in projects:
        api_calls = 0
        prior_same_day = _find_existing_project_snapshot(
            existing_latest, now_utc.strftime("%Y-%m-%d"), project["id"]
        )

        if args.input_url and args.input_device:
            url_payload = json.loads(Path(args.input_url).read_text(encoding="utf-8"))
            device_payload = json.loads(Path(args.input_device).read_text(encoding="utf-8"))
            os_payload = json.loads(Path(args.input_os).read_text(encoding="utf-8")) if args.input_os else None
            browser_os_payload = (
                json.loads(Path(args.input_browser_os).read_text(encoding="utf-8"))
                if args.input_browser_os else None
            )
            country_payload = (
                json.loads(Path(args.input_country).read_text(encoding="utf-8"))
                if args.input_country else None
            )
            channel_source_payload = (
                json.loads(Path(args.input_channel_source).read_text(encoding="utf-8"))
                if args.input_channel_source else None
            )
            resolved_profile = (
                "full"
                if (browser_os_payload is not None or country_payload is not None or channel_source_payload is not None)
                else "core"
            )
        else:
            token_env = project.get("token_env", "CLARITY_API_TOKEN")
            token = os.environ.get(token_env, "").strip()
            if not token:
                print(f"❌ Missing Clarity token environment variable: {token_env}", file=sys.stderr)
                return 1

            resolved_profile = resolve_fetch_profile(args.profile, existing_latest, project["id"], now_utc)
            try:
                print(f"📡 Fetching Clarity insights ({resolved_profile} profile) for {project['name']}...")
                url_payload = fetch_live_insights(token, num_of_days=1, dimension1="URL")
                api_calls += 1
                device_payload = fetch_live_insights(token, num_of_days=1, dimension1="Device")
                api_calls += 1

                os_payload = None
                browser_os_payload = None
                country_payload = None
                channel_source_payload = None

                if resolved_profile == "full":
                    browser_os_payload = fetch_live_insights(token, num_of_days=1, dimension1="Browser", dimension2="OS")
                    api_calls += 1
                    country_payload = fetch_live_insights(token, num_of_days=1, dimension1="Country")
                    api_calls += 1
                    channel_source_payload = fetch_live_insights(token, num_of_days=1, dimension1="Channel", dimension2="Source")
                    api_calls += 1
                elif args.conditional_os or os.environ.get("CLARITY_ENABLE_CONDITIONAL_OS") == "1":
                    prelim_devices = {r["key"]: r for r in parse_clarity_payload(device_payload, "Device")}
                    if _should_trigger_os_breakdown(prelim_devices):
                        print("🔍 Device anomaly threshold crossed; fetching conditional OS breakdown...")
                        os_payload = fetch_live_insights(token, num_of_days=1, dimension1="OS")
                        api_calls += 1
            except ClarityAPIError as exc:
                print(f"❌ {exc}", file=sys.stderr)
                return 1

        snapshot = build_project_snapshot(
            project,
            url_payload,
            device_payload,
            os_payload,
            now_utc,
            api_calls,
            browser_os_payload=browser_os_payload,
            country_payload=country_payload,
            channel_source_payload=channel_source_payload,
            prior_same_day=prior_same_day,
            profile=resolved_profile,
        )
        snapshots.append(snapshot)
        upsert_history_jsonl(history_path, snapshot)
        t = snapshot["totals"]
        print(
            f"  ✓ {project['name']} ({snapshot['date_utc']}, {resolved_profile}, {api_calls} calls): "
            f"{t['human_sessions']} human sessions, {t['bot_sessions']} bot sessions "
            f"(bot share {t['bot_share']*100:.1f}%), {t['script_errors']} script errors, "
            f"{t['dead_clicks']} dead clicks, {len(snapshot['browser_os'])} browser/OS rows, "
            f"{len(snapshot['countries'])} countries, {len(snapshot['channels_sources'])} channel/source rows"
        )

    latest_doc = {
        "date_utc": now_utc.strftime("%Y-%m-%d"),
        "timestamp": now_utc.strftime("%Y-%m-%d %H:%M:%S UTC"),
        "projects": snapshots,
        "primary": snapshots[0] if snapshots else None,
    }
    latest_path.write_text(json.dumps(latest_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"✅ Saved Clarity telemetry to {latest_path} and {history_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
