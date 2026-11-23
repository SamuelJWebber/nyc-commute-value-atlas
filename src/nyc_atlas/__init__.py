"""NYC Commute & Value Atlas: public-data livability scoring, fair-value OLS, and Pareto frontier."""

from .scoring import (
    AtlasResult,
    FairValueRegression,
    NeighborhoodRecord,
    NormalizationBounds,
    ScoredNeighborhood,
    ScoreWeights,
    compute_bounds,
    compute_pareto_flags,
    compute_subscores,
    fit_fair_value_ols,
    load_benchmark,
    min_max_scale,
    score_atlas,
    score_neighborhoods,
)

__version__ = "0.2.0"

__all__ = [
    "__version__",
    "AtlasResult",
    "FairValueRegression",
    "NeighborhoodRecord",
    "NormalizationBounds",
    "ScoreWeights",
    "ScoredNeighborhood",
    "compute_bounds",
    "compute_pareto_flags",
    "compute_subscores",
    "fit_fair_value_ols",
    "load_benchmark",
    "min_max_scale",
    "score_atlas",
    "score_neighborhoods",
]
