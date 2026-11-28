import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from clarity_client import compute_bot_metrics, parse_clarity_payload
from collect_clarity_insights import build_project_snapshot, upsert_history_jsonl
from correlate_anomalies import (
    analyze_clarity_and_correlate,
    compute_robust_z,
    evaluate_upptime_health,
    parse_upptime_git_commits,
)


def _sample_project():
    return {
        "id": "dr-sumaiya-com",
        "name": "DrSumaiya.com",
        "domain": "https://drsumaiya.com",
        "hosts": ["drsumaiya.com", "www.drsumaiya.com"],
        "token_env": "CLARITY_API_TOKEN",
        "critical_paths": ["/", "/inquiry-form/", "/form/"],
    }


def _make_clarity_url_payload(
    home_humans=30,
    home_bots=10,
    script_sub=0,
    script_pct=0.0,
    dead_sub=1,
    dead_pct=3.33,
    quickback_sub=0,
    quickback_pct=0.0,
    scroll=45.0,
    active_time=25,
    include_other_host=True,
):
    info_traffic = [
        {
            "totalSessionCount": home_humans,
            "totalBotSessionCount": home_bots,
            "distinctUserCount": home_humans,
            "pagesPerSessionPercentage": 1.2,
            "Url": "https://drsumaiya.com/",
        },
        {
            "totalSessionCount": 0,
            "totalBotSessionCount": 12,
            "distinctUserCount": 0,
            "pagesPerSessionPercentage": None,
            "Url": "https://drsumaiya.com/post/tag/omega-3/",
        },
    ]
    if include_other_host:
        info_traffic.append(
            {
                "totalSessionCount": 5,
                "totalBotSessionCount": 2,
                "distinctUserCount": 5,
                "pagesPerSessionPercentage": 1.0,
                "Url": "https://www.crecomy.com/en",
            }
        )

    def _ux(sub, pct):
        return [
            {
                "sessionsCount": home_humans,
                "sessionsWithMetricPercentage": pct,
                "sessionsWithoutMetricPercentage": round(100.0 - pct, 2),
                "pagesViews": sub,
                "subTotal": sub,
                "Url": "https://drsumaiya.com/",
            }
        ]

    return [
        {"metricName": "Traffic", "information": info_traffic},
        {"metricName": "DeadClickCount", "information": _ux(dead_sub, dead_pct)},
        {"metricName": "ExcessiveScroll", "information": _ux(0, 0.0)},
        {"metricName": "RageClickCount", "information": _ux(0, 0.0)},
        {"metricName": "QuickbackClick", "information": _ux(quickback_sub, quickback_pct)},
        {"metricName": "ScriptErrorCount", "information": _ux(script_sub, script_pct)},
        {"metricName": "ErrorClickCount", "information": _ux(0, 0.0)},
        {"metricName": "ScrollDepth", "information": [{"averageScrollDepth": scroll, "Url": "https://drsumaiya.com/"}]},
        {"metricName": "EngagementTime", "information": [{"totalTime": active_time + 20, "activeTime": active_time, "Url": "https://drsumaiya.com/"}]},
    ]


def _make_device_payload(
    mobile_humans=40,
    mobile_bots=20,
    mobile_dead_pct=4.0,
    pc_humans=60,
    pc_bots=25,
    pc_dead_pct=4.0,
):
    return [
        {
            "metricName": "Traffic",
            "information": [
                {"totalSessionCount": mobile_humans, "totalBotSessionCount": mobile_bots, "distinctUserCount": mobile_humans, "pagesPerSessionPercentage": 1.0, "Device": "Mobile"},
                {"totalSessionCount": pc_humans, "totalBotSessionCount": pc_bots, "distinctUserCount": pc_humans, "pagesPerSessionPercentage": 1.0, "Device": "PC"},
                {"totalSessionCount": 0, "totalBotSessionCount": 3, "distinctUserCount": 0, "pagesPerSessionPercentage": None, "Device": "Other"},
            ],
        },
        {
            "metricName": "DeadClickCount",
            "information": [
                {"sessionsCount": mobile_humans, "sessionsWithMetricPercentage": mobile_dead_pct, "subTotal": int(mobile_humans * mobile_dead_pct / 100), "Device": "Mobile"},
                {"sessionsCount": pc_humans, "sessionsWithMetricPercentage": pc_dead_pct, "subTotal": int(pc_humans * pc_dead_pct / 100), "Device": "PC"},
            ],
        },
        {
            "metricName": "ScriptErrorCount",
            "information": [
                {"sessionsCount": mobile_humans, "sessionsWithMetricPercentage": 0.0, "subTotal": 0, "Device": "Mobile"},
                {"sessionsCount": pc_humans, "sessionsWithMetricPercentage": 0.0, "subTotal": 0, "Device": "PC"},
            ],
        },
        {
            "metricName": "ScrollDepth",
            "information": [
                {"averageScrollDepth": 30.0, "Device": "Mobile"},
                {"averageScrollDepth": 40.0, "Device": "PC"},
            ],
        },
        {
            "metricName": "EngagementTime",
            "information": [
                {"totalTime": 60, "activeTime": 25, "Device": "Mobile"},
                {"totalTime": 110, "activeTime": 45, "Device": "PC"},
            ],
        },
    ]


def _make_history_days(count=10, distinct_users=100, bot_share=0.45):
    rows = []
    for i in range(count):
        rows.append(
            {
                "date_utc": f"2026-11-{i+1:02d}",
                "project_id": "dr-sumaiya-com",
                "totals": {
                    "human_sessions": distinct_users,
                    "project_distinct_users": distinct_users,
                    "bot_sessions": int(distinct_users * bot_share / (1 - bot_share)),
                    "bot_share": bot_share,
                    "script_error_pct": 0.0,
                    "dead_click_pct": 4.0,
                    "rage_click_pct": 0.0,
                    "quickback_pct": 2.0,
                    "error_click_pct": 0.0,
                    "average_scroll_depth": 40.0,
                    "average_active_time_sec": 25.0,
                },
                "devices": {
                    "Mobile": {"human_sessions": 40, "dead_click_pct": 4.0, "script_error_pct": 0.0, "rage_click_pct": 0.0, "quickback_pct": 2.0, "error_click_pct": 0.0},
                    "PC": {"human_sessions": 60, "dead_click_pct": 4.0, "script_error_pct": 0.0, "rage_click_pct": 0.0, "quickback_pct": 2.0, "error_click_pct": 0.0},
                },
            }
        )
    return rows


class ClarityCorrelationTests(unittest.TestCase):
    def test_parse_filters_hosts_and_handles_bot_only_rows(self):
        payload = _make_clarity_url_payload(home_humans=24, home_bots=29, include_other_host=True)
        parsed = parse_clarity_payload(payload, dimension_key="Url", allowed_hosts=["drsumaiya.com"])
        keys = [r["key"] for r in parsed]
        self.assertIn("https://drsumaiya.com/", keys)
        self.assertIn("https://drsumaiya.com/post/tag/omega-3/", keys)
        self.assertNotIn("https://www.crecomy.com/en", keys)

        home = next(r for r in parsed if r["key"] == "https://drsumaiya.com/")
        self.assertAlmostEqual(home["bot_share"], 29 / 53, places=4)
        self.assertAlmostEqual(home["bot_to_human_ratio"], 29 / 24, places=4)

        bot_only = next(r for r in parsed if r["key"].endswith("omega-3/"))
        self.assertEqual(bot_only["human_sessions"], 0)
        self.assertEqual(bot_only["bot_share"], 1.0)
        self.assertEqual(bot_only["bot_to_human_ratio"], 12.0)

    def test_compute_bot_metrics_zero_safe(self):
        share, ratio = compute_bot_metrics(0, 0)
        self.assertEqual(share, 0.0)
        self.assertEqual(ratio, 0.0)

    def test_upsert_history_deduplicates_same_date(self):
        with tempfile.TemporaryDirectory() as tmp:
            hist_path = Path(tmp) / "history.jsonl"
            now = datetime(2026, 11, 28, 2, 0, tzinfo=timezone.utc)
            snap1 = build_project_snapshot(
                _sample_project(),
                _make_clarity_url_payload(home_humans=10),
                _make_device_payload(),
                None,
                now,
                2,
            )
            snap2 = build_project_snapshot(
                _sample_project(),
                _make_clarity_url_payload(home_humans=25),
                _make_device_payload(),
                None,
                now,
                2,
            )
            upsert_history_jsonl(hist_path, snap1)
            records = upsert_history_jsonl(hist_path, snap2)
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["totals"]["human_sessions"], 25)

    def test_robust_z_cold_start_and_zero_mad(self):
        cold = compute_robust_z(10.0, [0.0, 0.0, 0.0], min_mad=1.0)
        self.assertIsNone(cold["z_score"])

        zero_mad = compute_robust_z(8.0, [0.0] * 10, min_mad=1.0)
        self.assertGreater(zero_mad["z_score"], 5.0)

    def test_parse_upptime_git_commits_and_latency_spike(self):
        commits = [
            "🟩 DrSumaiya.com is up (200 in 950 ms) [skip ci]",
            "🟥 DrSumaiya.com is down (502 in 120 ms) [skip ci]",
            "🟩 DrSumaiya.com is up (200 in 2200 ms) [skip ci]",
            "🟥 DrSumaiya.com is down (502 in 150 ms) [skip ci]",
            "🟩 DrSumaiya.com is up (200 in 200 ms) [skip ci]",
        ]
        parsed = parse_upptime_git_commits(commits)
        self.assertEqual(parsed["checks_24h"], 5)
        self.assertEqual(parsed["down_checks_24h"], 2)
        self.assertEqual(parsed["transitions_24h"], 4)
        self.assertEqual(parsed["p95_ms_24h"], 2200)

        summary = [
            {"slug": "dr-sumaiya-com", "name": "DrSumaiya.com", "url": "https://drsumaiya.com", "status": "up", "timeDay": 850, "timeWeek": 250},
        ]
        health = evaluate_upptime_health(summary, git_stats_by_slug={"dr-sumaiya-com": parsed})
        self.assertEqual(len(health["latency_spikes"]), 1)
        self.assertEqual(len(health["flapping_or_down"]), 1)

    def test_correlation_silent_frontend_breakage(self):
        now = datetime(2026, 11, 28, 2, 0, tzinfo=timezone.utc)
        snap = build_project_snapshot(
            _sample_project(),
            _make_clarity_url_payload(home_humans=50, script_sub=8, script_pct=14.0),
            _make_device_payload(),
            None,
            now,
            2,
        )
        upptime_ok = {"all_up": True, "endpoints": [{"slug": "dr-sumaiya-com", "name": "DrSumaiya.com", "status": "up", "time_day_ms": 200, "time_week_ms": 220, "latency_spike": False, "flapping_or_down": False}], "latency_spikes": [], "flapping_or_down": []}
        report = analyze_clarity_and_correlate(snap, _make_history_days(10), upptime_ok)
        ids = {c["id"] for c in report["correlations"]}
        self.assertIn("silent-frontend-breakage", ids)
        self.assertEqual(report["overall_status"], "critical")

    def test_correlation_mobile_regression(self):
        now = datetime(2026, 11, 28, 2, 0, tzinfo=timezone.utc)
        snap = build_project_snapshot(
            _sample_project(),
            _make_clarity_url_payload(home_humans=50),
            _make_device_payload(mobile_humans=40, mobile_dead_pct=25.0, pc_humans=60, pc_dead_pct=3.0),
            None,
            now,
            2,
        )
        upptime_ok = {"all_up": True, "endpoints": [], "latency_spikes": [], "flapping_or_down": []}
        report = analyze_clarity_and_correlate(snap, _make_history_days(10), upptime_ok)
        ids = {c["id"] for c in report["correlations"]}
        self.assertIn("mobile-ux-regression", ids)

    def test_correlation_bot_surge_with_latency(self):
        now = datetime(2026, 11, 28, 2, 0, tzinfo=timezone.utc)
        snap = build_project_snapshot(
            _sample_project(),
            _make_clarity_url_payload(home_humans=20, home_bots=120),
            _make_device_payload(),
            None,
            now,
            2,
        )
        upptime_slow = {
            "all_up": True,
            "endpoints": [{"slug": "dr-sumaiya-com", "name": "DrSumaiya.com", "status": "up", "time_day_ms": 1200, "time_week_ms": 250, "latency_spike": True, "flapping_or_down": False}],
            "latency_spikes": [{"slug": "dr-sumaiya-com", "name": "DrSumaiya.com"}],
            "flapping_or_down": [],
        }
        report = analyze_clarity_and_correlate(snap, _make_history_days(10), upptime_slow)
        ids = {c["id"] for c in report["correlations"]}
        self.assertIn("bot-surge-latency", ids)

    def test_correlation_tracking_loss_vs_origin_views(self):
        now = datetime(2026, 11, 28, 2, 0, tzinfo=timezone.utc)
        snap = build_project_snapshot(
            _sample_project(),
            _make_clarity_url_payload(home_humans=0, home_bots=10),
            _make_device_payload(mobile_humans=0, pc_humans=0),
            None,
            now,
            2,
        )
        upptime_ok = {"all_up": True, "endpoints": [], "latency_spikes": [], "flapping_or_down": []}
        pop_stable = {"sites": [{"slug": "dr-sumaiya-com", "views_24h": 85, "views_7d": 700}]}
        report = analyze_clarity_and_correlate(snap, _make_history_days(10, distinct_users=100), upptime_ok, popularity_doc=pop_stable)
        ids = {c["id"] for c in report["correlations"]}
        self.assertIn("clarity-tracking-loss", ids)

    def test_multi_dimension_parsing_and_empty_source(self):
        browser_os_payload = [
            {
                "metricName": "Traffic",
                "information": [
                    {"totalSessionCount": 23, "totalBotSessionCount": 2, "distinctUserCount": 23, "pagesPerSessionPercentage": 1.0, "Browser": "MobileSafari", "OS": "IOS"}
                ],
            },
            {
                "metricName": "DeadClickCount",
                "information": [
                    {"sessionsCount": 23, "sessionsWithMetricPercentage": 30.0, "subTotal": 9, "Browser": "MobileSafari", "OS": "IOS"}
                ],
            },
        ]
        channel_payload = [
            {
                "metricName": "Traffic",
                "information": [
                    {"totalSessionCount": 10, "totalBotSessionCount": 0, "distinctUserCount": 10, "pagesPerSessionPercentage": 1.0, "Channel": "Other", "Source": ""}
                ],
            }
        ]
        b_rows = parse_clarity_payload(browser_os_payload, dimension_key=("Browser", "OS"))
        self.assertEqual(b_rows[0]["key"], "MobileSafari / IOS")
        self.assertEqual(b_rows[0]["dimensions"], {"Browser": "MobileSafari", "OS": "IOS"})

        ch_rows = parse_clarity_payload(channel_payload, dimension_key=("Channel", "Source"))
        self.assertEqual(ch_rows[0]["key"], "Other / (none)")

        now = datetime(2026, 11, 28, 14, 0, tzinfo=timezone.utc)
        snap_full = build_project_snapshot(
            _sample_project(),
            _make_clarity_url_payload(home_humans=50),
            _make_device_payload(),
            None,
            now,
            5,
            browser_os_payload=browser_os_payload,
            country_payload=[{"metricName": "Traffic", "information": [{"totalSessionCount": 15, "totalBotSessionCount": 50, "distinctUserCount": 15, "Country": "United States"}]}],
            channel_source_payload=channel_payload,
            profile="full",
        )
        # Subsequent same-day core run should preserve full dimensions
        snap_core = build_project_snapshot(
            _sample_project(),
            _make_clarity_url_payload(home_humans=52),
            _make_device_payload(),
            None,
            now,
            2,
            prior_same_day=snap_full,
            profile="core",
        )
        self.assertEqual(len(snap_core["browser_os"]), 1)
        self.assertEqual(snap_core["countries"][0]["key"], "United States")

        upptime_ok = {"all_up": True, "endpoints": [], "latency_spikes": [], "flapping_or_down": []}
        report = analyze_clarity_and_correlate(snap_full, _make_history_days(10), upptime_ok)
        ids = {c["id"] for c in report["correlations"]}
        self.assertIn("browser-os-ux-regression", ids)
        self.assertEqual(report["bot_countries"][0]["key"], "United States")


if __name__ == "__main__":
    unittest.main()
