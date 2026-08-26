"""Tests for camera ownership around posture calibration."""

from unittest.mock import MagicMock

import pytest

from shrimp_ripper.gui.camera_lifecycle import calibrate_and_manage_camera


def test_standalone_calibration_releases_camera():
    analyzer = MagicMock()
    analyzer.calibrate.return_value = (0.1, 0.2, 0.3)

    result, retained_analyzer = calibrate_and_manage_camera(analyzer, False)

    assert result == (0.1, 0.2, 0.3)
    analyzer.release.assert_called_once_with()
    assert retained_analyzer is None


def test_tracking_calibration_keeps_camera_open():
    analyzer = MagicMock()
    analyzer.calibrate.return_value = (0.1, 0.2, 0.3)

    _, retained_analyzer = calibrate_and_manage_camera(analyzer, True)

    analyzer.release.assert_not_called()
    assert retained_analyzer is analyzer


def test_failed_standalone_calibration_still_releases_camera():
    analyzer = MagicMock()
    analyzer.calibrate.side_effect = RuntimeError("calibration failed")

    with pytest.raises(RuntimeError, match="calibration failed"):
        calibrate_and_manage_camera(analyzer, False)

    analyzer.release.assert_called_once_with()


def test_failed_tracking_calibration_releases_camera():
    analyzer = MagicMock()
    analyzer.calibrate.return_value = None

    result, retained_analyzer = calibrate_and_manage_camera(analyzer, True)

    assert result is None
    analyzer.release.assert_called_once_with()
    assert retained_analyzer is None
