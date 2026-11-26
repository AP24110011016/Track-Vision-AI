"""
Ranking generated candidates and comparing the ranking with human preference.

rank_candidates: sort by TVS (highest first); ties are broken by brand
colour score, then quality score, then id so the order is deterministic.

spearman_rank_correlation: measures how well the automatic ranking agrees
with a human ranking (+1 = same order, 0 = unrelated, -1 = reversed).
Implemented with NumPy (average ranks for ties) to avoid extra dependencies.
"""
import numpy as np


def rank_candidates(candidates):
    """candidates: list of dicts with keys id, tvs_score, brand_colour_score, quality_score."""
    def sort_key(item):
        return (
            -(item.get("tvs_score") if item.get("tvs_score") is not None else -1),
            -(item.get("brand_colour_score") or 0),
            -(item.get("quality_score") or 0),
            item.get("id", 0),
        )
    ordered = sorted(candidates, key=sort_key)
    for position, item in enumerate(ordered, start=1):
        item["rank"] = position
    return ordered


def _average_ranks(values):
    values = np.asarray(values, dtype=float)
    order = values.argsort()
    ranks = np.empty(len(values), dtype=float)
    ranks[order] = np.arange(1, len(values) + 1)
    for unique_value in np.unique(values):  # average the ranks of tied values
        tied = values == unique_value
        ranks[tied] = ranks[tied].mean()
    return ranks


def spearman_rank_correlation(automatic_scores, human_scores):
    """Return Spearman's rho, or None if fewer than 3 pairs or no variation."""
    if len(automatic_scores) != len(human_scores) or len(automatic_scores) < 3:
        return None
    rank_a = _average_ranks(automatic_scores)
    rank_b = _average_ranks(human_scores)
    if rank_a.std() == 0 or rank_b.std() == 0:
        return None
    return round(float(np.corrcoef(rank_a, rank_b)[0, 1]), 4)
