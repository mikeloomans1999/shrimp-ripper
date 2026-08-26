"""Shared safeguards for the headless test suite."""

import cv2
import pytest


@pytest.fixture(autouse=True)
def prevent_real_camera_access(monkeypatch):
    """Fail immediately if a test attempts to open physical camera hardware."""

    def reject_camera_access(*args, **kwargs):
        raise AssertionError("Tests must mock cv2.VideoCapture; camera access is disabled")

    monkeypatch.setattr(cv2, "VideoCapture", reject_camera_access)
