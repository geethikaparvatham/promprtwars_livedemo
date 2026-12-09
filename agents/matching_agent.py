"""Matching Agent responsible for retrieving and scoring opposite-type item candidates."""

from __future__ import annotations

from typing import Any

import matching


class MatchingAgent:
    """Identifies candidate lost/found matches using weighted multi-signal scoring."""

    def search_matches(self, item_id: int, *, force_recompute: bool = False) -> list[dict[str, Any]]:
        """Find top candidate matches for an item without exposing hidden details."""
        return matching.find_matches(item_id, force_recompute=force_recompute)

    def score_candidate(self, lost_item: dict[str, Any], found_item: dict[str, Any]) -> dict[str, Any]:
        """Compute heuristic 4-factor match score (35% image, 30% text, 20% location, 15% time)."""
        return matching.score_pair(lost_item, found_item)
