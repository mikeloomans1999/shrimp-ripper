"""
Pure helper utilities for detecting when a hand is close to the face using
normalized landmark coordinates. This module deliberately avoids importing
MediaPipe to keep it easy to unit test.

All coordinates are expected to be normalized floats in [0, 1]. Any object
with attributes `x` and `y` (or dictionary keys 'x' and 'y') can be used.
"""

from typing import Optional, Tuple, Any
import math


def _xy(point: Any) -> Tuple[float, float]:
    """Extract x, y from a landmark-like object or dict."""
    if point is None:
        return float("inf"), float("inf")
    if hasattr(point, "x") and hasattr(point, "y"):
        return float(point.x), float(point.y)
    if isinstance(point, dict):
        return float(point.get("x", float("inf"))), float(point.get("y", float("inf")))
    # Fallback: try indexing
    try:
        return float(point[0]), float(point[1])
    except Exception:
        return float("inf"), float("inf")


def is_hand_touching_face(
    nose: Any,
    left_eye: Any,
    right_eye: Any,
    left_wrist: Optional[Any] = None,
    right_wrist: Optional[Any] = None,
    left_hand_points: Optional[list[Any]] = None,
    right_hand_points: Optional[list[Any]] = None,
    threshold_scale: float = 1.0,
) -> Tuple[bool, Optional[str]]:
    """
    Heuristic: a hand is considered touching the face if the 2D distance between
    ANY provided hand point (fingertips, thumb, wrist, etc.) and the nose is smaller
    than `threshold_scale * eye_dist`, where `eye_dist` is the inter-ocular distance
    (left_eye-right_eye).

    Backwards compatible: if only `left_wrist`/`right_wrist` are provided, they will
    be used as the sole hand points.

    Returns (touching: bool, hand: 'left'|'right'|None).
    """
    lx, ly = _xy(left_eye)
    rx, ry = _xy(right_eye)
    nx, ny = _xy(nose)

    # Compute eye distance as a scale-invariant reference
    eye_dist = math.hypot(lx - rx, ly - ry)
    if not math.isfinite(eye_dist) or eye_dist <= 0:
        return False, None

    thresh = threshold_scale * eye_dist

    best_hand = None
    best_dist = float("inf")

    # Prepare candidate points per hand
    left_candidates = []
    right_candidates = []

    if left_hand_points:
        left_candidates.extend(left_hand_points)
    if right_hand_points:
        right_candidates.extend(right_hand_points)

    # Backward-compatibility: include wrists if provided
    if left_wrist is not None:
        left_candidates.append(left_wrist)
    if right_wrist is not None:
        right_candidates.append(right_wrist)

    for hand_name, points in (("left", left_candidates), ("right", right_candidates)):
        for p in points:
            wx, wy = _xy(p)
            if not (math.isfinite(wx) and math.isfinite(wy)):
                continue
            d = math.hypot(wx - nx, wy - ny)
            if d < best_dist:
                best_dist = d
                best_hand = hand_name

    if best_dist < thresh:
        return True, best_hand
    return False, None
