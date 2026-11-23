"""Unit tests for NYC neighborhood scoring, OLS fair-value regression, and Pareto frontier."""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from nyc_atlas.scoring import (
    DEFAULT_HUB,
    TRANSFER_PENALTY_MIN,
    WORK_HUBS,
    HubCommute,
    NeighborhoodRecord,
    ScoreWeights,
    compute_pareto_flags,
    compute_subscores,
    fit_fair_value_ols,
    load_benchmark,
    min_max_scale,
    score_atlas,
    score_neighborhoods,
)

FIXTURE_PATH = Path(__file__).resolve().parents[1] / "data" / "fixtures" / "nyc_neighborhoods_benchmark.json"


def _make_record(
    rec_id: str,
    *,
    borough: str = "Queens",
    wait: float = 82.0,
    incidents: float = 5.0,
    complaints: float = 80.0,
    bike_avail: float = 85.0,
    bike_dens: float = 15.0,
    rent: float = 3000.0,
    midtown: int = 22,
    hub_commutes: dict[str, HubCommute] | None = None,
) -> NeighborhoodRecord:
    return NeighborhoodRecord(
        id=rec_id,
        name=rec_id.replace("-", " ").title(),
        borough=borough,
        subway_lines=("7",),
        midtown_commute_min=midtown,
        mta_wait_assessment_pct=wait,
        mta_incidents_per_10k=incidents,
        nyc311_noise_per_1k=complaints * 0.5,
        nyc311_heat_per_1k=complaints * 0.3,
        nyc311_construction_per_1k=complaints * 0.2,
        nyc311_per_1k_pop=complaints,
        citibike_dock_avail_pct=bike_avail,
        citibike_stations_per_sqkm=bike_dens,
        median_asking_rent_usd=rent,
        hub_commutes=hub_commutes or {},
    )


def test_min_max_scale_bounds_inversion_and_degenerate() -> None:
    assert min_max_scale(10.0, 10.0, 20.0) == pytest.approx(0.0)
    assert min_max_scale(20.0, 10.0, 20.0) == pytest.approx(100.0)
    assert min_max_scale(15.0, 10.0, 20.0) == pytest.approx(50.0)
    assert min_max_scale(12.0, 10.0, 20.0, invert=True) == pytest.approx(80.0)
    assert min_max_scale(5.0, 10.0, 20.0) == pytest.approx(0.0)
    assert min_max_scale(25.0, 10.0, 20.0) == pytest.approx(100.0)
    # Constant cohort falls back to neutral 50.0.
    assert min_max_scale(10.0, 10.0, 10.0) == pytest.approx(50.0)
    assert min_max_scale(10.0, 10.0, 10.0, invert=True) == pytest.approx(50.0)


def test_score_weights_validation_and_normalization() -> None:
    w_t, w_s, w_b, w_c = ScoreWeights(30, 25, 20, 25).normalized()
    assert math.isclose(w_t + w_s + w_b + w_c, 1.0, abs_tol=1e-12)
    assert w_t == pytest.approx(0.30)
    assert w_s == pytest.approx(0.25)
    assert w_b == pytest.approx(0.20)
    assert w_c == pytest.approx(0.25)
    assert ScoreWeights().normalized() == pytest.approx((0.30, 0.25, 0.20, 0.25))

    with pytest.raises(ValueError, match="non-negative"):
        ScoreWeights(-1, 50, 25, 25).normalized()
    with pytest.raises(ValueError, match="strictly positive"):
        ScoreWeights(0, 0, 0, 0).normalized()
    with pytest.raises(ValueError, match="finite"):
        ScoreWeights(float("nan"), 1, 1, 1).normalized()


def test_fit_fair_value_ols_exact_line_and_normal_equations() -> None:
    xs = [10.0, 25.0, 50.0, 75.0, 90.0]
    ys = [1200.0 + 32.5 * x for x in xs]
    reg = fit_fair_value_ols(xs, ys)
    assert reg.n == 5
    assert reg.intercept == pytest.approx(1200.0, abs=1e-9)
    assert reg.slope == pytest.approx(32.5, abs=1e-9)
    assert reg.r_squared == pytest.approx(1.0, abs=1e-12)
    assert reg.rmse == pytest.approx(0.0, abs=1e-12)

    # Noisy data still obeys OLS normal equations: sum(e_i) == 0 and sum(e_i * x_i) == 0.
    noisy_y = [1800.0, 2100.0, 2950.0, 3400.0, 4600.0]
    reg_noisy = fit_fair_value_ols(xs, noisy_y)
    residuals = [y - reg_noisy.predict(x) for x, y in zip(xs, noisy_y)]
    assert sum(residuals) == pytest.approx(0.0, abs=1e-9)
    assert sum(e * x for e, x in zip(residuals, xs)) == pytest.approx(0.0, abs=1e-8)
    assert 0.0 <= reg_noisy.r_squared <= 1.0
    assert reg_noisy.rmse > 0.0


def test_fit_fair_value_ols_edge_cases() -> None:
    empty = fit_fair_value_ols([], [])
    assert empty.n == 0 and empty.slope == 0.0 and empty.intercept == 0.0

    single = fit_fair_value_ols([50.0], [3200.0])
    assert single.n == 1 and single.slope == 0.0 and single.intercept == 3200.0

    flat_x = fit_fair_value_ols([50.0, 50.0, 50.0], [2000.0, 3000.0, 4000.0])
    assert flat_x.slope == 0.0
    assert flat_x.intercept == pytest.approx(3000.0)
    assert flat_x.r_squared == 0.0

    with pytest.raises(ValueError, match="identical length"):
        fit_fair_value_ols([1.0, 2.0], [1.0])


def test_compute_pareto_flags_dominance_and_ties() -> None:
    # A: cheapest ($2000, score 40) -> Pareto
    # B: dominates C ($2500, score 75) -> Pareto
    # C: dominated by B ($2700, score 70) -> NOT Pareto
    # D: exact tie with B ($2500, score 75) -> Pareto
    # E: highest score ($3800, score 90) -> Pareto
    # F: higher rent & same score as E ($4200, score 90) -> NOT Pareto
    rents = [2000.0, 2500.0, 2700.0, 2500.0, 3800.0, 4200.0]
    scores = [40.0, 75.0, 70.0, 75.0, 90.0, 90.0]
    flags = compute_pareto_flags(rents, scores)
    assert flags == [True, True, False, True, True, False]


def test_single_dimension_weights_and_anchored_filter_bounds() -> None:
    records = [
        _make_record(
            "a",
            borough="Queens",
            wait=86.0,
            incidents=3.0,
            complaints=60.0,
            bike_avail=80.0,
            bike_dens=15.0,
            rent=2600.0,
            midtown=15,
            hub_commutes={
                "midtown_grand_central": HubCommute(15, 0),
                "hudson_yards_penn": HubCommute(20, 1),
                "fidi_fulton": HubCommute(25, 1),
                "downtown_brooklyn": HubCommute(28, 1),
            },
        ),
        _make_record(
            "b",
            borough="Manhattan",
            wait=80.0,
            incidents=6.0,
            complaints=110.0,
            bike_avail=95.0,
            bike_dens=40.0,
            rent=4800.0,
            midtown=10,
            hub_commutes={
                "midtown_grand_central": HubCommute(10, 0),
                "hudson_yards_penn": HubCommute(12, 0),
                "fidi_fulton": HubCommute(16, 0),
                "downtown_brooklyn": HubCommute(24, 0),
            },
        ),
        _make_record(
            "c",
            borough="Bronx",
            wait=76.0,
            incidents=8.0,
            complaints=50.0,
            bike_avail=20.0,
            bike_dens=2.0,
            rent=2100.0,
            midtown=32,
            hub_commutes={
                "midtown_grand_central": HubCommute(32, 1),
                "hudson_yards_penn": HubCommute(35, 1),
                "fidi_fulton": HubCommute(42, 0),
                "downtown_brooklyn": HubCommute(50, 1),
            },
        ),
    ]
    full_scored, _, full_bounds = score_neighborhoods(records, ScoreWeights(1, 0, 0, 0))
    for item in full_scored:
        assert item.composite_score == pytest.approx(item.transit_score, abs=1e-12)

    quiet_scored, _, _ = score_neighborhoods(records, ScoreWeights(0, 1, 0, 0))
    for item in quiet_scored:
        assert item.composite_score == pytest.approx(item.street_score, abs=1e-12)

    bike_scored, _, _ = score_neighborhoods(records, ScoreWeights(0, 0, 1, 0))
    for item in bike_scored:
        assert item.composite_score == pytest.approx(item.bike_score, abs=1e-12)

    commute_scored, _, _ = score_neighborhoods(records, ScoreWeights(0, 0, 0, 1))
    for item in commute_scored:
        assert item.composite_score == pytest.approx(item.commute_score, abs=1e-12)

    # Filtering out Manhattan ($4,800) must keep Queens's and Bronx's sub-scores anchored
    # to the full cohort bounds, while refitting OLS over the 2 remaining records.
    filtered_scored, filtered_reg, filtered_bounds = score_neighborhoods(
        records, ScoreWeights(30, 25, 20, 25), max_rent_usd=3000.0
    )
    assert filtered_bounds == full_bounds
    assert len(filtered_scored) == 2
    assert filtered_reg.n == 2
    by_id_full = {
        s.record.id: compute_subscores(s.record, full_bounds, hub=DEFAULT_HUB)
        for s in full_scored
    }
    for item in filtered_scored:
        expected_sub = by_id_full[item.record.id]
        assert item.transit_score == pytest.approx(expected_sub[0], abs=1e-12)
        assert item.street_score == pytest.approx(expected_sub[1], abs=1e-12)
        assert item.bike_score == pytest.approx(expected_sub[2], abs=1e-12)
        assert item.commute_score == pytest.approx(expected_sub[3], abs=1e-12)

    empty_scored, empty_reg, _ = score_neighborhoods(records, max_rent_usd=500.0)
    assert empty_scored == []
    assert empty_reg.n == 0


def test_hub_commute_transfer_penalty_and_max_commute_filter() -> None:
    direct = _make_record(
        "direct-22",
        rent=2900.0,
        midtown=22,
        hub_commutes={
            hub: HubCommute(22, 0) for hub in WORK_HUBS
        },
    )
    double_xfer = _make_record(
        "xfer-18",
        rent=2900.0,
        midtown=18,
        hub_commutes={
            hub: HubCommute(18, 2) for hub in WORK_HUBS
        },
    )
    # Effective minutes: direct-22 = 22 + 5*0 = 22m; xfer-18 = 18 + 5*2 = 28m
    assert direct.effective_commute_min(DEFAULT_HUB) == pytest.approx(22.0)
    assert double_xfer.effective_commute_min(DEFAULT_HUB) == pytest.approx(18.0 + 2 * TRANSFER_PENALTY_MIN)

    scored, _, _ = score_neighborhoods([direct, double_xfer], ScoreWeights(0, 0, 0, 1))
    by_id = {s.record.id: s for s in scored}
    assert by_id["direct-22"].commute_score == pytest.approx(100.0)
    assert by_id["xfer-18"].commute_score == pytest.approx(0.0)
    assert scored[0].record.id == "direct-22"

    capped, _, _ = score_neighborhoods([direct, double_xfer], max_commute_min=25.0)
    assert [s.record.id for s in capped] == ["direct-22"]

    with pytest.raises(ValueError, match="Unknown work hub"):
        score_neighborhoods([direct], hub="staten_island_ferry")
    with pytest.raises(ValueError, match="non-negative"):
        HubCommute.from_dict({"minutes": -5, "transfers": 0})


def test_work_hub_switching_shifts_rankings_across_real_benchmark() -> None:
    midtown = score_atlas(FIXTURE_PATH, hub="midtown_grand_central")
    fidi = score_atlas(FIXTURE_PATH, hub="fidi_fulton")
    bk = score_atlas(FIXTURE_PATH, hub="downtown_brooklyn")

    assert midtown.hub_label == "Midtown / Grand Central"
    assert fidi.hub_label == "FiDi / Fulton St"
    assert bk.hub_label == "Downtown Brooklyn"

    # Work-hub commute changes genuinely reorder top candidates and best-value picks.
    assert midtown.scored[0].record.id != fidi.scored[0].record.id
    bk_best_val = min(bk.scored, key=lambda s: s.value_rank)
    mid_best_val = min(midtown.scored, key=lambda s: s.value_rank)
    assert bk_best_val.record.id == "sunset-park"
    assert bk_best_val.record.id != mid_best_val.record.id

    sunset_bk = next(s for s in bk.scored if s.record.id == "sunset-park")
    sunset_mid = next(s for s in midtown.scored if s.record.id == "sunset-park")
    assert sunset_bk.effective_commute_min < sunset_mid.effective_commute_min
    assert sunset_bk.commute_score > sunset_mid.commute_score


def test_benchmark_fixture_integrity_and_pareto_invariants() -> None:
    payload, records = load_benchmark(FIXTURE_PATH)
    assert payload["schema_version"] == "0.2.0"
    assert payload["provenance_badge"] == "Fixture-proven v0.2 benchmark snapshot"
    assert payload["transfer_penalty_min"] == 5
    assert [h["id"] for h in payload["work_hubs"]] == list(WORK_HUBS)
    assert len(records) >= 20
    boroughs = {r.borough for r in records}
    assert boroughs == {"Manhattan", "Brooklyn", "Queens", "Bronx"}
    assert len({r.id for r in records}) == len(records)

    for rec in records:
        sub_sum = rec.nyc311_noise_per_1k + rec.nyc311_heat_per_1k + rec.nyc311_construction_per_1k
        assert sub_sum == pytest.approx(rec.nyc311_per_1k_pop, abs=1e-6)
        assert 0.0 <= rec.mta_wait_assessment_pct <= 100.0
        assert 0.0 <= rec.citibike_dock_avail_pct <= 100.0
        assert rec.median_asking_rent_usd > 0.0
        assert set(rec.hub_commutes.keys()) == set(WORK_HUBS)
        assert rec.hub_commutes["midtown_grand_central"].minutes == rec.midtown_commute_min

    atlas = score_atlas(FIXTURE_PATH)
    assert len(atlas.scored) == len(records)
    assert atlas.regression.slope > 0.0
    assert 0.0 < atlas.regression.r_squared < 1.0
    assert sum(s.rent_residual_usd for s in atlas.scored) == pytest.approx(0.0, abs=1e-7)

    # Verify exact Pareto invariants on the real fixture.
    pareto = atlas.pareto_frontier
    assert len(pareto) >= 4
    # Frontier ordered by ascending rent must have non-decreasing composite score.
    for prev, curr in zip(pareto, pareto[1:]):
        assert prev.record.median_asking_rent_usd <= curr.record.median_asking_rent_usd
        assert prev.composite_score <= curr.composite_score + 1e-9

    # Every non-Pareto neighborhood must be dominated by at least one Pareto neighborhood.
    for item in atlas.scored:
        if item.is_pareto:
            assert not any(
                other.record.median_asking_rent_usd <= item.record.median_asking_rent_usd
                and other.composite_score >= item.composite_score
                and (
                    other.record.median_asking_rent_usd < item.record.median_asking_rent_usd
                    or other.composite_score > item.composite_score
                )
                for other in atlas.scored
            )
        else:
            assert any(
                p.record.median_asking_rent_usd <= item.record.median_asking_rent_usd
                and p.composite_score >= item.composite_score
                and (
                    p.record.median_asking_rent_usd < item.record.median_asking_rent_usd
                    or p.composite_score > item.composite_score
                )
                for p in pareto
            )
