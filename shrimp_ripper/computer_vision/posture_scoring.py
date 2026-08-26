"""Posture metric smoothing and scoring helpers."""

from statistics import median
from typing import Dict, Optional, Sequence, Tuple

PostureMetrics = Tuple[float, float, float]

ISSUE_LABELS = {
    "leaning_forward": "Leaning toward screen",
    "looking_down": "Looking down",
    "neck_craning": "Neck craning",
    "chin_drop": "Chin drifting toward chest",
}


def calculate_stable_baseline(
    samples: Sequence[PostureMetrics],
    minimum_samples: int = 15,
) -> Tuple[Optional[PostureMetrics], str]:
    """Return a median calibration baseline when samples are sufficiently stable."""
    if len(samples) < minimum_samples:
        return None, "Hold still and face the camera"

    columns = tuple(zip(*samples))
    baseline = tuple(float(median(column)) for column in columns)
    deviations = tuple(
        float(median(abs(value - center) for value in column))
        for column, center in zip(columns, baseline)
    )
    relative_forward_deviation = deviations[0] / max(baseline[0], 1e-6)
    if relative_forward_deviation > 0.1 or any(
        deviation > 0.07 for deviation in deviations[1:]
    ):
        return None, "Too much movement during calibration"

    return baseline, ""


def calculate_stable_scalar_baseline(
    samples: Sequence[float],
    minimum_samples: int = 15,
    maximum_deviation: float = 0.08,
) -> Optional[float]:
    """Return a median scalar baseline, or None when it is unavailable/noisy."""
    if len(samples) < minimum_samples:
        return None
    baseline = float(median(samples))
    deviation = float(median(abs(value - baseline) for value in samples))
    return baseline if deviation <= maximum_deviation else None


def calculate_normalized_chin_metric(
    chin_y: float,
    left_shoulder: Tuple[float, float],
    right_shoulder: Tuple[float, float],
) -> Optional[float]:
    """Return vertical chin spacing normalized by two-dimensional shoulder width."""
    shoulder_width = (
        (left_shoulder[0] - right_shoulder[0]) ** 2
        + (left_shoulder[1] - right_shoulder[1]) ** 2
    ) ** 0.5
    if shoulder_width < 1e-6:
        return None
    shoulder_mid_y = (left_shoulder[1] + right_shoulder[1]) / 2
    return (chin_y - shoulder_mid_y) / shoulder_width


def smooth_metrics(
    previous: Optional[PostureMetrics],
    current: PostureMetrics,
    alpha: float = 0.3,
) -> PostureMetrics:
    """Apply exponential smoothing to a posture metric sample."""
    if previous is None:
        return current
    return tuple(
        alpha * new_value + (1.0 - alpha) * old_value
        for old_value, new_value in zip(previous, current)
    )


def calculate_posture_score(
    metrics: PostureMetrics,
    baseline: PostureMetrics,
    chin_metric: Optional[float] = None,
    baseline_chin_metric: Optional[float] = None,
) -> Tuple[float, Dict[str, float], Optional[str]]:
    """Return an overall score, component scores, and the dominant issue."""
    forward_ratio, look_angle, crane_angle = metrics
    baseline_forward, baseline_look, baseline_crane = baseline

    forward_score = 100.0
    if forward_ratio > baseline_forward:
        forward_score = max(
            0.0,
            100.0 - (forward_ratio - baseline_forward) / baseline_forward * 500.0,
        )

    look_score = 100.0
    if look_angle > baseline_look:
        look_score = max(0.0, 100.0 - (look_angle - baseline_look) * 500.0)

    crane_score = 100.0
    if crane_angle > baseline_crane:
        crane_score = max(0.0, 100.0 - (crane_angle - baseline_crane) * 500.0)

    components = {
        "leaning_forward": forward_score,
        "looking_down": look_score,
        "neck_craning": crane_score,
    }
    if chin_metric is not None and baseline_chin_metric is not None:
        chin_score = 100.0
        if chin_metric > baseline_chin_metric:
            chin_score = max(0.0, 100.0 - (chin_metric - baseline_chin_metric) * 250.0)
        components["chin_drop"] = chin_score
    overall_score = sum(components.values()) / len(components)
    worst_issue = min(components, key=components.get)
    dominant_issue = worst_issue if components[worst_issue] < 95.0 else None
    return overall_score, components, dominant_issue


def update_bad_posture_state(
    score: float,
    threshold: float,
    was_bad: bool,
    recovery_margin: float = 5.0,
) -> bool:
    """Apply hysteresis so posture state does not flicker around the threshold."""
    if was_bad:
        return score < min(100.0, threshold + recovery_margin)
    return score < threshold


def calculate_reward_volume(
    current_score: float,
    lowest_score: float,
    baseline: float = 100.0,
    max_volume: float = 1.0,
) -> float:
    """Scale a reward tone's volume by how much of a dip has been recovered.

    Quietest right after climbing out of a dip, swelling louder as the score
    closes in on ``baseline`` (fully recovered), and always silent if the
    score never actually dipped below baseline.
    """
    recoverable_range = baseline - lowest_score
    if recoverable_range <= 0:
        return 0.0

    fraction = (current_score - lowest_score) / recoverable_range
    fraction = max(0.0, min(1.0, fraction))
    return fraction * max_volume
