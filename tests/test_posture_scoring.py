"""Tests for smoothed posture scoring and alert hysteresis."""

import pytest

from shrimp_ripper.computer_vision.posture_scoring import (
    calculate_reward_volume,
    calculate_stable_baseline,
    calculate_stable_scalar_baseline,
    calculate_posture_score,
    calculate_normalized_chin_metric,
    smooth_metrics,
    update_bad_posture_state,
)


def test_calibration_uses_median_of_stable_samples():
    samples = [(0.25, 0.10, 0.20)] * 20 + [(0.90, 0.80, 0.70)]

    baseline, error = calculate_stable_baseline(samples)

    assert baseline == pytest.approx((0.25, 0.10, 0.20))
    assert error == ""


def test_calibration_rejects_too_few_samples():
    baseline, error = calculate_stable_baseline([(0.25, 0.10, 0.20)] * 5)

    assert baseline is None
    assert error == "Hold still and face the camera"


def test_calibration_rejects_unstable_samples():
    samples = [(0.20, 0.05, 0.10), (0.50, 0.30, 0.40)] * 10

    baseline, error = calculate_stable_baseline(samples)

    assert baseline is None
    assert error == "Too much movement during calibration"


def test_chin_calibration_is_optional_and_rejects_noise():
    assert calculate_stable_scalar_baseline([-0.5] * 20) == pytest.approx(-0.5)
    assert calculate_stable_scalar_baseline([-0.8, -0.2] * 10) is None
    assert calculate_stable_scalar_baseline([-0.5] * 5) is None


def test_chin_metric_is_normalized_by_shoulder_width():
    metric = calculate_normalized_chin_metric(
        chin_y=0.4,
        left_shoulder=(0.3, 0.6),
        right_shoulder=(0.7, 0.6),
    )

    assert metric == pytest.approx(-0.5)
    assert calculate_normalized_chin_metric(0.4, (0.5, 0.6), (0.5, 0.6)) is None


def test_metric_smoothing_reduces_single_frame_jump():
    previous = (0.25, 0.1, 0.2)
    current = (0.45, 0.3, 0.4)

    smoothed = smooth_metrics(previous, current, alpha=0.25)

    assert smoothed == pytest.approx((0.30, 0.15, 0.25))


def test_score_reports_dominant_posture_issue():
    score, components, issue = calculate_posture_score(
        metrics=(0.25, 0.30, 0.20),
        baseline=(0.25, 0.10, 0.20),
    )

    assert score < 70
    assert components["looking_down"] == pytest.approx(0.0)
    assert issue == "looking_down"


def test_good_posture_has_no_issue():
    score, _, issue = calculate_posture_score(
        metrics=(0.25, 0.10, 0.20),
        baseline=(0.25, 0.10, 0.20),
    )

    assert score == pytest.approx(100.0)
    assert issue is None


def test_chin_drop_contributes_to_score_and_explanation():
    score, components, issue = calculate_posture_score(
        metrics=(0.25, 0.10, 0.20),
        baseline=(0.25, 0.10, 0.20),
        chin_metric=-0.10,
        baseline_chin_metric=-0.50,
    )

    assert score < 80
    assert components["chin_drop"] == pytest.approx(0.0)
    assert issue == "chin_drop"


def test_hysteresis_requires_recovery_margin():
    assert update_bad_posture_state(59, 60, False)
    assert update_bad_posture_state(62, 60, True)
    assert not update_bad_posture_state(65, 60, True)


def test_reward_volume_quiet_right_after_deep_dip():
    just_recovering = calculate_reward_volume(
        current_score=41, lowest_score=40, baseline=100, max_volume=1.0
    )
    assert just_recovering == pytest.approx(1 / 60)


def test_reward_volume_swells_near_baseline():
    almost_fully_recovered = calculate_reward_volume(
        current_score=99, lowest_score=40, baseline=100, max_volume=1.0
    )
    assert almost_fully_recovered == pytest.approx(59 / 60)


def test_reward_volume_silent_without_a_dip():
    assert calculate_reward_volume(100, lowest_score=100, baseline=100) == 0.0
    assert calculate_reward_volume(100, lowest_score=105, baseline=100) == 0.0


def test_reward_volume_scales_with_max_volume_and_clamps():
    assert calculate_reward_volume(99, 40, baseline=100, max_volume=0.5) == pytest.approx(
        (59 / 60) * 0.5
    )
    # current_score above baseline or below lowest_score should still clamp to [0, max_volume]
    assert calculate_reward_volume(105, 40, baseline=100, max_volume=1.0) == 1.0
    assert calculate_reward_volume(30, 40, baseline=100, max_volume=1.0) == 0.0
