#!/usr/bin/env python3
"""
clarity_client.py - Microsoft Clarity Data Export API v1 Client & Schema Normalizer.

Queries https://www.clarity.ms/export-data/api/v1/project-live-insights within
the 10 requests/day quota, normalizes Clarity's metric list into per-dimension
records (Url, Device, OS, Browser+OS, Country, Channel+Source), and computes
safe human/bot traffic ratios.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Sequence

CLARITY_EXPORT_ENDPOINT = "https://www.clarity.ms/export-data/api/v1/project-live-insights"
DEFAULT_TIMEOUT = 30

# Default project configuration (extensible for additional Clarity tokens later)
DEFAULT_PROJECTS: list[dict[str, Any]] = [
    {
        "id": "dr-sumaiya-com",
        "name": "DrSumaiya.com",
        "domain": "https://drsumaiya.com",
        "hosts": ["drsumaiya.com", "www.drsumaiya.com"],
        "token_env": "CLARITY_API_TOKEN",
        "critical_paths": ["/", "/inquiry-form/", "/form/"],
    }
]

COUNT_RATE_METRICS: dict[str, str] = {
    "DeadClickCount": "dead_clicks",
    "ExcessiveScroll": "excessive_scrolls",
    "RageClickCount": "rage_clicks",
    "QuickbackClick": "quickback_clicks",
    "ScriptErrorCount": "script_errors",
    "ErrorClickCount": "error_clicks",
}


class ClarityAPIError(RuntimeError):
    """Raised when the Clarity Data Export API returns an HTTP or transport error."""

    def __init__(self, status_code: int | None, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code


def load_projects_config() -> list[dict[str, Any]]:
    """Return configured Clarity projects, allowing override via CLARITY_PROJECTS_JSON."""
    raw = os.environ.get("CLARITY_PROJECTS_JSON", "").strip()
    if not raw:
        return [dict(p) for p in DEFAULT_PROJECTS]
    parsed = json.loads(raw)
    if not isinstance(parsed, list):
        raise ValueError("CLARITY_PROJECTS_JSON must be a JSON array of project configs.")
    return parsed


def _to_int(value: Any, default: int = 0) -> int:
    if value is None or value == "":
        return default
    try:
        return int(round(float(value)))
    except (TypeError, ValueError):
        return default


def _to_float(value: Any, default: float = 0.0) -> float:
    if value is None or value == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def compute_bot_metrics(human_sessions: int, bot_sessions: int) -> tuple[float, float]:
    """
    Return (bot_share, bot_to_human_ratio).

    In Clarity's API, totalBotSessionCount is separate from totalSessionCount
    (human sessions), so bot_share = bots / (humans + bots) stays in [0, 1].
    """
    total_all = human_sessions + bot_sessions
    bot_share = round(bot_sessions / total_all, 4) if total_all > 0 else 0.0
    bot_to_human_ratio = round(bot_sessions / max(human_sessions, 1), 4)
    return bot_share, bot_to_human_ratio


def fetch_live_insights(
    token: str,
    num_of_days: int = 1,
    dimension1: str | None = None,
    dimension2: str | None = None,
    dimension3: str | None = None,
    timeout: int = DEFAULT_TIMEOUT,
) -> list[dict[str, Any]]:
    """Fetch a single project-live-insights export payload from Microsoft Clarity."""
    if not token:
        raise ClarityAPIError(None, "Clarity API token is empty.")
    if num_of_days not in (1, 2, 3):
        raise ValueError("Clarity API numOfDays must be 1, 2, or 3.")

    params: dict[str, str] = {"numOfDays": str(num_of_days)}
    if dimension1:
        params["dimension1"] = dimension1
    if dimension2:
        params["dimension2"] = dimension2
    if dimension3:
        params["dimension3"] = dimension3

    url = f"{CLARITY_EXPORT_ENDPOINT}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token.strip()}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="GET",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8")
            data = json.loads(body)
            if not isinstance(data, list):
                raise ClarityAPIError(resp.status, f"Unexpected Clarity payload type: {type(data).__name__}")
            return data
    except urllib.error.HTTPError as exc:
        err_body = ""
        try:
            err_body = exc.read().decode("utf-8", errors="replace").strip()
        except Exception:
            pass
        if exc.code == 429:
            msg = f"Clarity API daily quota exceeded (HTTP 429): {err_body or exc.reason}"
        elif exc.code in (401, 403):
            msg = f"Clarity API authentication failed (HTTP {exc.code}): check CLARITY_API_TOKEN"
        else:
            msg = f"Clarity API HTTP {exc.code}: {err_body or exc.reason}"
        raise ClarityAPIError(exc.code, msg) from exc
    except urllib.error.URLError as exc:
        raise ClarityAPIError(None, f"Clarity API connection error: {exc.reason}") from exc


def _extract_single_dimension(row: dict[str, Any], dimension_key: str) -> str | None:
    """Resolve dimension key robustly (Clarity uses 'Url' for dimension1=URL, 'Country', etc.)."""
    if dimension_key in row and row[dimension_key] is not None:
        return str(row[dimension_key])
    lowered = dimension_key.lower()
    for key, val in row.items():
        if key.lower() == lowered and val is not None:
            return str(val)
    return None


def _extract_dimensions(
    row: dict[str, Any],
    dimension_keys: Sequence[str],
) -> tuple[str | None, dict[str, str]]:
    """Extract single or composite dimension key and individual dimension map."""
    dims: dict[str, str] = {}
    parts: list[str] = []
    for idx, dkey in enumerate(dimension_keys):
        raw_val = _extract_single_dimension(row, dkey)
        if raw_val is None:
            return None, {}
        cleaned = raw_val.strip()
        if idx == 0 and not cleaned:
            return None, {}
        display = cleaned if cleaned else "(none)"
        dims[dkey] = display
        parts.append(display)
    return " / ".join(parts), dims


def _empty_record(dim_value: str, dimensions: dict[str, str] | None = None) -> dict[str, Any]:
    rec: dict[str, Any] = {
        "key": dim_value,
        "human_sessions": 0,
        "bot_sessions": 0,
        "distinct_users": 0,
        "pages_per_session": None,
        "bot_share": 0.0,
        "bot_to_human_ratio": 0.0,
        "dead_clicks": 0,
        "dead_click_pct": 0.0,
        "excessive_scrolls": 0,
        "excessive_scroll_pct": 0.0,
        "rage_clicks": 0,
        "rage_click_pct": 0.0,
        "quickback_clicks": 0,
        "quickback_pct": 0.0,
        "script_errors": 0,
        "script_error_pct": 0.0,
        "error_clicks": 0,
        "error_click_pct": 0.0,
        "ux_sessions_base": 0,
        "average_scroll_depth": 0.0,
        "total_time_sec": 0,
        "active_time_sec": 0,
    }
    if dimensions and len(dimensions) > 1:
        rec["dimensions"] = dimensions
    return rec


def _host_matches(url_str: str, allowed_hosts: set[str] | None) -> bool:
    if not allowed_hosts:
        return True
    try:
        host = urllib.parse.urlsplit(url_str).netloc.lower()
        return host in allowed_hosts
    except Exception:
        return False


def parse_clarity_payload(
    payload: list[dict[str, Any]],
    dimension_key: str | Sequence[str] = "Url",
    allowed_hosts: list[str] | set[str] | None = None,
) -> list[dict[str, Any]]:
    """
    Merge Clarity's per-metric lists into unified records keyed by one or more dimensions.

    When dimension_key == 'Url' and allowed_hosts is provided, filters records to those hosts.
    """
    dim_keys: tuple[str, ...] = (dimension_key,) if isinstance(dimension_key, str) else tuple(dimension_key)
    is_url_dim = len(dim_keys) == 1 and dim_keys[0].lower() == "url"
    host_filter = {h.lower() for h in allowed_hosts} if (allowed_hosts and is_url_dim) else None
    merged: dict[str, dict[str, Any]] = {}

    for metric_block in payload:
        metric_name = metric_block.get("metricName")
        rows = metric_block.get("information") or []
        for row in rows:
            dim_val, dim_map = _extract_dimensions(row, dim_keys)
            if not dim_val:
                continue
            if host_filter is not None and not _host_matches(dim_val, host_filter):
                continue

            rec = merged.setdefault(dim_val, _empty_record(dim_val, dim_map))

            if metric_name == "Traffic":
                rec["human_sessions"] = _to_int(row.get("totalSessionCount"))
                rec["bot_sessions"] = _to_int(row.get("totalBotSessionCount"))
                rec["distinct_users"] = _to_int(row.get("distinctUserCount"))
                pps = row.get("pagesPerSessionPercentage")
                rec["pages_per_session"] = round(float(pps), 3) if pps is not None else None
            elif metric_name in COUNT_RATE_METRICS:
                field_prefix = COUNT_RATE_METRICS[metric_name]
                pct_field = {
                    "dead_clicks": "dead_click_pct",
                    "excessive_scrolls": "excessive_scroll_pct",
                    "rage_clicks": "rage_click_pct",
                    "quickback_clicks": "quickback_pct",
                    "script_errors": "script_error_pct",
                    "error_clicks": "error_click_pct",
                }[field_prefix]
                rec[field_prefix] = _to_int(row.get("subTotal"))
                rec[pct_field] = round(_to_float(row.get("sessionsWithMetricPercentage")), 2)
                rec["ux_sessions_base"] = max(rec["ux_sessions_base"], _to_int(row.get("sessionsCount")))
            elif metric_name == "ScrollDepth":
                rec["average_scroll_depth"] = round(_to_float(row.get("averageScrollDepth")), 2)
            elif metric_name == "EngagementTime":
                rec["total_time_sec"] = _to_int(row.get("totalTime"))
                rec["active_time_sec"] = _to_int(row.get("activeTime"))

    for rec in merged.values():
        bot_share, ratio = compute_bot_metrics(rec["human_sessions"], rec["bot_sessions"])
        rec["bot_share"] = bot_share
        rec["bot_to_human_ratio"] = ratio

    return sorted(
        merged.values(),
        key=lambda r: (r["human_sessions"], r["bot_sessions"], r["key"]),
        reverse=True,
    )
