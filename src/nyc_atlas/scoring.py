"""Core scoring, OLS fair-value regression, and Pareto frontier logic for NYC neighborhoods.

All calculations use pure Python stdlib so unit tests and static site builds run
deterministically with zero heavy third-party dependencies.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Sequence

TRANSIT_WAIT_WEIGHT = 0.60
TRANSIT_INCIDENTS_WEIGHT = 0.40
BIKE_DOCK_AVAIL_WEIGHT = 0.65
BIKE_DENSITY_WEIGHT = 0.35
TRANSFER_PENALTY_MIN = 5.0

DEFAULT_HUB = "midtown_grand_central"
WORK_HUB_LABELS: dict[str, str] = {
    "midtown_grand_central": "Midtown / Grand Central",
    "hudson_yards_penn": "Hudson Yards / Penn",
    "fidi_fulton": "FiDi / Fulton St",
    "downtown_brooklyn": "Downtown Brooklyn",
}
WORK_HUBS: tuple[str, ...] = tuple(WORK_HUB_LABELS.keys())


@dataclass(frozen=True)
class HubCommute:
    """In-vehicle transit duration and required transfers to one work hub."""

    minutes: int
    transfers: int = 0

    def effective_minutes(self, transfer_penalty_min: float = TRANSFER_PENALTY_MIN) -> float:
        """Return commute time plus a transfer penalty for each required transfer."""
        return float(self.minutes) + float(transfer_penalty_min) * float(self.transfers)

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> HubCommute:
        minutes = int(raw["minutes"])
        transfers = int(raw.get("transfers", 0))
        if minutes < 0 or transfers < 0:
            raise ValueError("Commute minutes and transfers must be non-negative.")
        return cls(minutes=minutes, transfers=transfers)

    def to_dict(self) -> dict[str, int]:
        return {"minutes": self.minutes, "transfers": self.transfers}


@dataclass(frozen=True)
class NeighborhoodRecord:
    """Raw observable metrics for one NYC neighborhood."""

    id: str
    name: str
    borough: str
    subway_lines: tuple[str, ...]
    midtown_commute_min: int
    mta_wait_assessment_pct: float
    mta_incidents_per_10k: float
    nyc311_noise_per_1k: float
    nyc311_heat_per_1k: float
    nyc311_construction_per_1k: float
    nyc311_per_1k_pop: float
    citibike_dock_avail_pct: float
    citibike_stations_per_sqkm: float
    median_asking_rent_usd: float
    notes: str = ""
    hub_commutes: dict[str, HubCommute] = field(default_factory=dict)

    def commute_for(self, hub: str = DEFAULT_HUB) -> HubCommute:
        """Return the commute record for the requested work hub."""
        if hub not in WORK_HUB_LABELS:
            raise ValueError(f"Unknown work hub: {hub!r}")
        if hub in self.hub_commutes:
            return self.hub_commutes[hub]
        return HubCommute(minutes=self.midtown_commute_min, transfers=0)

    def effective_commute_min(
        self,
        hub: str = DEFAULT_HUB,
        transfer_penalty_min: float = TRANSFER_PENALTY_MIN,
    ) -> float:
        """Return transfer-penalized effective commute minutes to the requested hub."""
        return self.commute_for(hub).effective_minutes(transfer_penalty_min)

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> NeighborhoodRecord:
        raw_hubs = raw.get("hub_commutes") or {}
        hub_commutes = {
            str(hub_id): HubCommute.from_dict(hub_payload)
            for hub_id, hub_payload in raw_hubs.items()
        }
        return cls(
            id=str(raw["id"]),
            name=str(raw["name"]),
            borough=str(raw["borough"]),
            subway_lines=tuple(str(line) for line in raw.get("subway_lines", ())),
            midtown_commute_min=int(raw["midtown_commute_min"]),
            mta_wait_assessment_pct=float(raw["mta_wait_assessment_pct"]),
            mta_incidents_per_10k=float(raw["mta_incidents_per_10k"]),
            nyc311_noise_per_1k=float(raw["nyc311_noise_per_1k"]),
            nyc311_heat_per_1k=float(raw["nyc311_heat_per_1k"]),
            nyc311_construction_per_1k=float(raw["nyc311_construction_per_1k"]),
            nyc311_per_1k_pop=float(raw["nyc311_per_1k_pop"]),
            citibike_dock_avail_pct=float(raw["citibike_dock_avail_pct"]),
            citibike_stations_per_sqkm=float(raw["citibike_stations_per_sqkm"]),
            median_asking_rent_usd=float(raw["median_asking_rent_usd"]),
            notes=str(raw.get("notes", "")),
            hub_commutes=hub_commutes,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "borough": self.borough,
            "subway_lines": list(self.subway_lines),
            "midtown_commute_min": self.midtown_commute_min,
            "mta_wait_assessment_pct": self.mta_wait_assessment_pct,
            "mta_incidents_per_10k": self.mta_incidents_per_10k,
            "nyc311_noise_per_1k": self.nyc311_noise_per_1k,
            "nyc311_heat_per_1k": self.nyc311_heat_per_1k,
            "nyc311_construction_per_1k": self.nyc311_construction_per_1k,
            "nyc311_per_1k_pop": self.nyc311_per_1k_pop,
            "citibike_dock_avail_pct": self.citibike_dock_avail_pct,
            "citibike_stations_per_sqkm": self.citibike_stations_per_sqkm,
            "median_asking_rent_usd": self.median_asking_rent_usd,
            "notes": self.notes,
            "hub_commutes": {
                hub_id: self.commute_for(hub_id).to_dict() for hub_id in WORK_HUBS
            },
        }


@dataclass(frozen=True)
class ScoreWeights:
    """User-adjustable relative weights for composite livability scoring."""

    transit: float = 0.30
    street: float = 0.25
    bike: float = 0.20
    commute: float = 0.25

    def normalized(self) -> tuple[float, float, float, float]:
        """Validate non-negative weights and normalize them to sum to 1.0."""
        values = (
            float(self.transit),
            float(self.street),
            float(self.bike),
            float(self.commute),
        )
        if any(not math.isfinite(v) or v < 0.0 for v in values):
            raise ValueError("Weights must be finite and non-negative.")
        total = sum(values)
        if total <= 0.0:
            raise ValueError("At least one weight must be strictly positive.")
        return (
            values[0] / total,
            values[1] / total,
            values[2] / total,
            values[3] / total,
        )


@dataclass(frozen=True)
class NormalizationBounds:
    """Cohort-wide min/max bounds so sub-scores stay anchored under filters."""

    wait_min: float
    wait_max: float
    incidents_min: float
    incidents_max: float
    complaints_min: float
    complaints_max: float
    bike_avail_min: float
    bike_avail_max: float
    bike_density_min: float
    bike_density_max: float
    rent_min: float
    rent_max: float
    hub_commute_bounds: dict[str, tuple[float, float]] = field(default_factory=dict)

    def commute_bounds(self, hub: str = DEFAULT_HUB) -> tuple[float, float]:
        """Return (min_effective_min, max_effective_min) for the requested work hub."""
        if hub not in WORK_HUB_LABELS:
            raise ValueError(f"Unknown work hub: {hub!r}")
        return self.hub_commute_bounds.get(hub, (0.0, 0.0))

    def to_dict(self) -> dict[str, Any]:
        return {
            "wait_min": self.wait_min,
            "wait_max": self.wait_max,
            "incidents_min": self.incidents_min,
            "incidents_max": self.incidents_max,
            "complaints_min": self.complaints_min,
            "complaints_max": self.complaints_max,
            "bike_avail_min": self.bike_avail_min,
            "bike_avail_max": self.bike_avail_max,
            "bike_density_min": self.bike_density_min,
            "bike_density_max": self.bike_density_max,
            "rent_min": self.rent_min,
            "rent_max": self.rent_max,
            "hub_commute_bounds": {
                hub_id: [lo, hi] for hub_id, (lo, hi) in self.hub_commute_bounds.items()
            },
        }


@dataclass(frozen=True)
class FairValueRegression:
    """Ordinary least squares fit of median_asking_rent_usd on composite_score."""

    intercept: float
    slope: float
    r_squared: float
    rmse: float
    n: int

    def predict(self, composite_score: float) -> float:
        return self.intercept + self.slope * composite_score

    def to_dict(self) -> dict[str, float | int]:
        return {
            "intercept": self.intercept,
            "slope": self.slope,
            "r_squared": self.r_squared,
            "rmse": self.rmse,
            "n": self.n,
        }


@dataclass(frozen=True)
class ScoredNeighborhood:
    """Scored neighborhood record with fair-value residual and Pareto flag."""

    record: NeighborhoodRecord
    transit_score: float
    street_score: float
    bike_score: float
    commute_score: float
    commute_hub: str
    commute_minutes: int
    commute_transfers: int
    effective_commute_min: float
    rent_index: float
    composite_score: float
    expected_rent_usd: float
    rent_residual_usd: float
    value_surplus_usd: float
    value_surplus_pct: float
    points_per_1k_rent: float
    is_pareto: bool
    rank: int
    value_rank: int


@dataclass(frozen=True)
class AtlasResult:
    """Complete scored snapshot ready for rendering or downstream inspection."""

    provenance: str
    provenance_badge: str
    snapshot_date: str
    description: str
    sources: list[dict[str, Any]]
    weights: ScoreWeights
    bounds: NormalizationBounds
    regression: FairValueRegression
    scored: list[ScoredNeighborhood]
    pareto_frontier: list[ScoredNeighborhood]
    all_records: list[NeighborhoodRecord]
    hub: str = DEFAULT_HUB
    hub_label: str = WORK_HUB_LABELS[DEFAULT_HUB]
    transfer_penalty_min: float = TRANSFER_PENALTY_MIN
    max_commute_min: float | None = None
    max_rent_usd: float | None = None


def min_max_scale(value: float, lo: float, hi: float, *, invert: bool = False) -> float:
    """Scale value into [0, 100]; returns 50.0 when hi <= lo (constant cohort)."""
    if hi <= lo:
        return 50.0
    ratio = (value - lo) / (hi - lo)
    ratio = max(0.0, min(1.0, ratio))
    if invert:
        ratio = 1.0 - ratio
    return ratio * 100.0


def compute_bounds(
    records: Sequence[NeighborhoodRecord],
    *,
    transfer_penalty_min: float = TRANSFER_PENALTY_MIN,
) -> NormalizationBounds:
    """Compute cohort-wide min/max bounds across all benchmark records."""
    if not records:
        raise ValueError("Cannot compute normalization bounds on an empty cohort.")
    waits = [r.mta_wait_assessment_pct for r in records]
    incidents = [r.mta_incidents_per_10k for r in records]
    complaints = [r.nyc311_per_1k_pop for r in records]
    bike_avails = [r.citibike_dock_avail_pct for r in records]
    bike_dens = [r.citibike_stations_per_sqkm for r in records]
    rents = [r.median_asking_rent_usd for r in records]
    hub_commute_bounds = {
        hub_id: (
            min(r.effective_commute_min(hub_id, transfer_penalty_min) for r in records),
            max(r.effective_commute_min(hub_id, transfer_penalty_min) for r in records),
        )
        for hub_id in WORK_HUBS
    }
    return NormalizationBounds(
        wait_min=min(waits),
        wait_max=max(waits),
        incidents_min=min(incidents),
        incidents_max=max(incidents),
        complaints_min=min(complaints),
        complaints_max=max(complaints),
        bike_avail_min=min(bike_avails),
        bike_avail_max=max(bike_avails),
        bike_density_min=min(bike_dens),
        bike_density_max=max(bike_dens),
        rent_min=min(rents),
        rent_max=max(rents),
        hub_commute_bounds=hub_commute_bounds,
    )


def compute_subscores(
    record: NeighborhoodRecord,
    bounds: NormalizationBounds,
    *,
    hub: str = DEFAULT_HUB,
    transfer_penalty_min: float = TRANSFER_PENALTY_MIN,
) -> tuple[float, float, float, float, float]:
    """Return (transit_score, street_score, bike_score, commute_score, rent_index) in [0, 100]."""
    wait_norm = min_max_scale(record.mta_wait_assessment_pct, bounds.wait_min, bounds.wait_max)
    inc_norm = min_max_scale(
        record.mta_incidents_per_10k, bounds.incidents_min, bounds.incidents_max, invert=True
    )
    transit_score = TRANSIT_WAIT_WEIGHT * wait_norm + TRANSIT_INCIDENTS_WEIGHT * inc_norm

    street_score = min_max_scale(
        record.nyc311_per_1k_pop, bounds.complaints_min, bounds.complaints_max, invert=True
    )

    avail_norm = min_max_scale(
        record.citibike_dock_avail_pct, bounds.bike_avail_min, bounds.bike_avail_max
    )
    dens_norm = min_max_scale(
        record.citibike_stations_per_sqkm, bounds.bike_density_min, bounds.bike_density_max
    )
    bike_score = BIKE_DOCK_AVAIL_WEIGHT * avail_norm + BIKE_DENSITY_WEIGHT * dens_norm

    c_lo, c_hi = bounds.commute_bounds(hub)
    eff_commute = record.effective_commute_min(hub, transfer_penalty_min)
    commute_score = min_max_scale(eff_commute, c_lo, c_hi, invert=True)

    rent_index = min_max_scale(record.median_asking_rent_usd, bounds.rent_min, bounds.rent_max)
    return transit_score, street_score, bike_score, commute_score, rent_index


def fit_fair_value_ols(xs: Sequence[float], ys: Sequence[float]) -> FairValueRegression:
    """Fit ordinary least squares line y = intercept + slope * x."""
    if len(xs) != len(ys):
        raise ValueError("xs and ys must have identical length.")
    n = len(xs)
    if n == 0:
        return FairValueRegression(intercept=0.0, slope=0.0, r_squared=0.0, rmse=0.0, n=0)

    x_mean = sum(xs) / n
    y_mean = sum(ys) / n
    s_xx = sum((x - x_mean) ** 2 for x in xs)
    s_yy = sum((y - y_mean) ** 2 for y in ys)

    if n < 2 or s_xx <= 1e-12:
        rmse = math.sqrt(s_yy / n)
        return FairValueRegression(
            intercept=y_mean, slope=0.0, r_squared=0.0, rmse=rmse, n=n
        )

    s_xy = sum((x - x_mean) * (y - y_mean) for x, y in zip(xs, ys))
    slope = s_xy / s_xx
    intercept = y_mean - slope * x_mean
    sse = sum((y - (intercept + slope * x)) ** 2 for x, y in zip(xs, ys))
    if s_yy <= 1e-12:
        r_squared = 1.0 if sse <= 1e-12 else 0.0
    else:
        r_squared = max(0.0, min(1.0, 1.0 - sse / s_yy))
    rmse = math.sqrt(sse / n)
    return FairValueRegression(
        intercept=intercept,
        slope=slope,
        r_squared=r_squared,
        rmse=rmse,
        n=n,
    )


def compute_pareto_flags(rents: Sequence[float], scores: Sequence[float]) -> list[bool]:
    """Return True for every non-dominated (low rent, high composite score) point.

    Point i is dominated iff there exists another point j with:
        rents[j] <= rents[i] and scores[j] >= scores[i]
    and at least one strict inequality.
    """
    if len(rents) != len(scores):
        raise ValueError("rents and scores must have identical length.")
    n = len(rents)
    flags = [True] * n
    eps = 1e-9
    for i in range(n):
        ri, si = rents[i], scores[i]
        for j in range(n):
            if i == j:
                continue
            rj, sj = rents[j], scores[j]
            if rj <= ri + eps and sj >= si - eps and (rj < ri - eps or sj > si + eps):
                flags[i] = False
                break
    return flags


def score_neighborhoods(
    records: Sequence[NeighborhoodRecord],
    weights: ScoreWeights | None = None,
    *,
    hub: str = DEFAULT_HUB,
    max_rent_usd: float | None = None,
    max_commute_min: float | None = None,
    boroughs: Iterable[str] | None = None,
    bounds: NormalizationBounds | None = None,
    transfer_penalty_min: float = TRANSFER_PENALTY_MIN,
) -> tuple[list[ScoredNeighborhood], FairValueRegression, NormalizationBounds]:
    """Score neighborhoods, fit OLS fair-value rent model, and flag Pareto-optimal values.

    Normalization bounds default to the full `records` cohort so filtering by max rent,
    max effective commute, or borough keeps sub-scores anchored, while OLS fair-value
    residuals and Pareto dominance are computed over the active filtered set.
    """
    if not records:
        raise ValueError("At least one neighborhood record is required.")
    if hub not in WORK_HUB_LABELS:
        raise ValueError(f"Unknown work hub: {hub!r}")
    if not math.isfinite(transfer_penalty_min) or transfer_penalty_min < 0.0:
        raise ValueError("transfer_penalty_min must be finite and non-negative.")

    active_weights = weights or ScoreWeights()
    w_t, w_s, w_b, w_c = active_weights.normalized()
    cohort_bounds = bounds or compute_bounds(records, transfer_penalty_min=transfer_penalty_min)

    allowed_boroughs = {b.strip() for b in boroughs} if boroughs is not None else None
    filtered = [
        rec
        for rec in records
        if (max_rent_usd is None or rec.median_asking_rent_usd <= max_rent_usd)
        and (
            max_commute_min is None
            or rec.effective_commute_min(hub, transfer_penalty_min) <= max_commute_min
        )
        and (allowed_boroughs is None or rec.borough in allowed_boroughs)
    ]

    if not filtered:
        empty_reg = FairValueRegression(intercept=0.0, slope=0.0, r_squared=0.0, rmse=0.0, n=0)
        return [], empty_reg, cohort_bounds

    pre_scored: list[
        tuple[NeighborhoodRecord, float, float, float, float, int, int, float, float, float]
    ] = []
    for rec in filtered:
        t_s, s_s, b_s, c_s, r_idx = compute_subscores(
            rec, cohort_bounds, hub=hub, transfer_penalty_min=transfer_penalty_min
        )
        hc = rec.commute_for(hub)
        eff_min = hc.effective_minutes(transfer_penalty_min)
        comp = w_t * t_s + w_s * s_s + w_b * b_s + w_c * c_s
        pre_scored.append(
            (rec, t_s, s_s, b_s, c_s, hc.minutes, hc.transfers, eff_min, r_idx, comp)
        )

    xs = [item[9] for item in pre_scored]
    ys = [item[0].median_asking_rent_usd for item in pre_scored]
    regression = fit_fair_value_ols(xs, ys)
    pareto_flags = compute_pareto_flags(ys, xs)

    # Compute rank orders deterministically.
    comp_order = sorted(
        range(len(pre_scored)),
        key=lambda idx: (
            -round(pre_scored[idx][9], 9),
            pre_scored[idx][0].median_asking_rent_usd,
            pre_scored[idx][0].name,
        ),
    )
    comp_ranks = {idx: rank + 1 for rank, idx in enumerate(comp_order)}

    surpluses = [
        regression.predict(pre_scored[idx][9]) - pre_scored[idx][0].median_asking_rent_usd
        for idx in range(len(pre_scored))
    ]
    val_order = sorted(
        range(len(pre_scored)),
        key=lambda idx: (
            -round(surpluses[idx], 9),
            -round(pre_scored[idx][9], 9),
            pre_scored[idx][0].name,
        ),
    )
    val_ranks = {idx: rank + 1 for rank, idx in enumerate(val_order)}

    results: list[ScoredNeighborhood] = []
    for idx, (rec, t_s, s_s, b_s, c_s, c_min, c_xfers, eff_min, r_idx, comp) in enumerate(
        pre_scored
    ):
        expected = regression.predict(comp)
        residual = rec.median_asking_rent_usd - expected
        surplus = -residual
        surplus_pct = (surplus / expected * 100.0) if expected > 0.0 else 0.0
        pts_per_1k = (
            comp / (rec.median_asking_rent_usd / 1000.0)
            if rec.median_asking_rent_usd > 0.0
            else 0.0
        )
        results.append(
            ScoredNeighborhood(
                record=rec,
                transit_score=t_s,
                street_score=s_s,
                bike_score=b_s,
                commute_score=c_s,
                commute_hub=hub,
                commute_minutes=c_min,
                commute_transfers=c_xfers,
                effective_commute_min=eff_min,
                rent_index=r_idx,
                composite_score=comp,
                expected_rent_usd=expected,
                rent_residual_usd=residual,
                value_surplus_usd=surplus,
                value_surplus_pct=surplus_pct,
                points_per_1k_rent=pts_per_1k,
                is_pareto=pareto_flags[idx],
                rank=comp_ranks[idx],
                value_rank=val_ranks[idx],
            )
        )

    results.sort(key=lambda item: item.rank)
    return results, regression, cohort_bounds


def load_benchmark(path: Path | str) -> tuple[dict[str, Any], list[NeighborhoodRecord]]:
    """Load a benchmark or live snapshot JSON file and parse neighborhood records."""
    raw_path = Path(path)
    payload = json.loads(raw_path.read_text(encoding="utf-8"))
    records = [NeighborhoodRecord.from_dict(item) for item in payload["neighborhoods"]]
    return payload, records


def score_atlas(
    path: Path | str,
    weights: ScoreWeights | None = None,
    *,
    hub: str = DEFAULT_HUB,
    max_rent_usd: float | None = None,
    max_commute_min: float | None = None,
    boroughs: Iterable[str] | None = None,
) -> AtlasResult:
    """Load a snapshot JSON file and return a complete scored AtlasResult."""
    payload, records = load_benchmark(path)
    transfer_penalty_min = float(payload.get("transfer_penalty_min", TRANSFER_PENALTY_MIN))
    active_weights = weights or ScoreWeights()
    scored, regression, bounds = score_neighborhoods(
        records,
        active_weights,
        hub=hub,
        max_rent_usd=max_rent_usd,
        max_commute_min=max_commute_min,
        boroughs=boroughs,
        transfer_penalty_min=transfer_penalty_min,
    )
    pareto = sorted(
        (item for item in scored if item.is_pareto),
        key=lambda item: (item.record.median_asking_rent_usd, -item.composite_score),
    )
    return AtlasResult(
        provenance=str(payload.get("provenance", "unknown")),
        provenance_badge=str(
            payload.get("provenance_badge", "Fixture-proven v0.2 benchmark snapshot")
        ),
        snapshot_date=str(payload.get("snapshot_date", "")),
        description=str(payload.get("description", "")),
        sources=list(payload.get("sources", [])),
        weights=active_weights,
        bounds=bounds,
        regression=regression,
        scored=scored,
        pareto_frontier=pareto,
        all_records=records,
        hub=hub,
        hub_label=WORK_HUB_LABELS[hub],
        transfer_penalty_min=transfer_penalty_min,
        max_commute_min=max_commute_min,
        max_rent_usd=max_rent_usd,
    )
