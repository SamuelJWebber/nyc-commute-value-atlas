"""Offline unit tests for public Socrata/MTA and Citi Bike GBFS fetch utilities.

Zero live network calls are made during tests.
"""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any
from urllib.request import Request

import pytest

from nyc_atlas import fetch


def test_user_agent_is_honest_and_contains_no_email() -> None:
    assert "nyc-commute-value-atlas" in fetch.USER_AGENT
    assert "SamuelJWebber/nyc-commute-value-atlas" in fetch.USER_AGENT
    assert "@" not in fetch.USER_AGENT


def test_socrata_url_builders_target_verified_public_endpoints() -> None:
    wait_url = fetch.build_mta_wait_assessment_url(start_month="2025-06-01", limit=250)
    assert wait_url.startswith("https://data.ny.gov/resource/s666-h6b7.json?")
    assert "2025-06-01" in wait_url
    assert "%24limit=250" in wait_url

    inc_url = fetch.build_mta_major_incidents_url(start_month="2025-06-01", limit=100)
    assert inc_url.startswith("https://data.ny.gov/resource/ereg-mcvp.json?")
    assert "%24limit=100" in inc_url

    url_311 = fetch.build_nyc_311_summary_url(since_iso="2025-06-01T00:00:00.000", limit=500)
    assert url_311.startswith("https://data.cityofnewyork.us/resource/erm2-nwe9.json?")
    assert "HEAT" in url_311
    assert "Noise" in url_311


def test_request_headers_include_optional_app_token_only_when_provided(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("NYC_OPEN_DATA_APP_TOKEN", raising=False)
    headers = fetch.build_request_headers()
    assert headers["User-Agent"] == fetch.USER_AGENT
    assert headers["Accept"] == "application/json"
    assert "X-App-Token" not in headers

    with_token = fetch.build_request_headers(app_token="demo-token")
    assert with_token["X-App-Token"] == "demo-token"


def test_mta_and_311_and_gbfs_summarizers() -> None:
    wait_summary = fetch.summarize_mta_wait_rows(
        [
            {"line": "7", "wait_assessment": "0.864"},
            {"line": "7", "wait_assessment": "84.0"},
            {"line": "L", "wait_assessment": 0.85},
            {"line": "", "wait_assessment": 0.9},
            {"line": "G", "wait_assessment": "not-a-number"},
        ]
    )
    assert wait_summary == {"7": 85.2, "L": 85.0}

    inc_summary = fetch.summarize_mta_incident_rows(
        [
            {"line": "7", "count": "3"},
            {"line": "7", "count": 2},
            {"subway_line": "R", "incidents": "9"},
        ]
    )
    assert inc_summary == {"7": 5, "R": 9}

    nyc311_summary = fetch.summarize_311_rows(
        [
            {"borough": "QUEENS", "complaint_type": "Noise - Residential", "total_count": "120"},
            {"borough": "QUEENS", "complaint_type": "HEAT/HOT WATER", "total_count": "80"},
            {"borough": "BROOKLYN", "complaint_type": "Noise - Construction", "total_count": "45"},
            {"borough": "MANHATTAN", "complaint_type": "Unrelated Type", "total_count": "999"},
        ]
    )
    assert nyc311_summary == {
        "Brooklyn": {"noise": 0, "heat": 0, "construction": 45, "total": 45},
        "Queens": {"noise": 120, "heat": 80, "construction": 0, "total": 200},
    }

    gbfs_info = {
        "data": {
            "stations": [
                {"station_id": "1"},
                {"station_id": "2"},
                {"station_id": "3"},
                {"station_id": "4"},
            ]
        }
    }
    gbfs_status = {
        "last_updated": 1763850000,
        "data": {
            "stations": [
                {"station_id": "1", "is_installed": 1, "is_renting": 1, "is_returning": 1, "num_bikes_available": 5, "num_docks_available": 10},
                {"station_id": "2", "is_installed": 1, "is_renting": 1, "is_returning": 1, "num_bikes_available": 0, "num_docks_available": 18},
                {"station_id": "3", "is_installed": 1, "is_renting": 1, "is_returning": 1, "num_bikes_available": 9, "num_docks_available": 4},
                {"station_id": "4", "is_installed": 0, "is_renting": 0, "is_returning": 0, "num_bikes_available": 0, "num_docks_available": 0},
            ]
        },
    }
    gbfs = fetch.summarize_citibike_gbfs(gbfs_info, gbfs_status)
    assert gbfs["known_stations"] == 4
    assert gbfs["active_stations"] == 3
    assert gbfs["balanced_stations"] == 2
    assert gbfs["balanced_dock_pct"] == pytest.approx(66.67, abs=1e-2)
    assert gbfs["total_bikes_available"] == 14
    assert gbfs["total_docks_available"] == 32


def test_fetch_live_snapshot_offline_with_mock_opener(tmp_path: Path) -> None:
    seen_urls: list[str] = []
    seen_ua: list[str] = []

    def fake_opener(req: Request, timeout: float = 20.0) -> io.BytesIO:
        assert timeout > 0
        seen_urls.append(req.full_url)
        seen_ua.append(req.get_header("User-agent") or "")
        payload: Any
        if "s666-h6b7" in req.full_url:
            payload = [{"line": "7", "wait_assessment": 0.86}]
        elif "ereg-mcvp" in req.full_url:
            payload = [{"line": "7", "count": 4}]
        elif "erm2-nwe9" in req.full_url:
            payload = [{"borough": "QUEENS", "complaint_type": "HEAT/HOT WATER", "total_count": 50}]
        elif "station_information" in req.full_url:
            payload = {"data": {"stations": [{"station_id": "10"}]}}
        elif "station_status" in req.full_url:
            payload = {
                "last_updated": 1763850000,
                "data": {
                    "stations": [
                        {
                            "station_id": "10",
                            "is_installed": 1,
                            "is_renting": 1,
                            "is_returning": 1,
                            "num_bikes_available": 4,
                            "num_docks_available": 6,
                        }
                    ]
                },
            }
        else:
            raise AssertionError(f"Unexpected URL: {req.full_url}")
        return io.BytesIO(json.dumps(payload).encode("utf-8"))

    out_path = fetch.fetch_live_snapshot(
        tmp_path, snapshot_date="2026-11-22", opener=fake_opener
    )
    assert out_path == tmp_path / "nyc_live_snapshot_2026-11-22.json"
    assert len(seen_urls) == 5
    assert all(ua == fetch.USER_AGENT for ua in seen_ua)

    saved = json.loads(out_path.read_text(encoding="utf-8"))
    assert saved["provenance"] == "live-public-api-snapshot"
    assert saved["snapshot_date"] == "2026-11-22"
    assert saved["data"]["mta_wait_assessment_by_line"] == {"7": 86.0}
    assert saved["data"]["citibike_gbfs_summary"]["balanced_dock_pct"] == 100.0


def test_cli_dry_run_is_offline(capsys: pytest.CaptureFixture[str]) -> None:
    rc = fetch.main(["--dry-run"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["user_agent"] == fetch.USER_AGENT
    assert set(out["urls"]) == {
        "mta_wait_assessment",
        "mta_major_incidents",
        "nyc_311",
        "citibike_station_info",
        "citibike_station_status",
    }
