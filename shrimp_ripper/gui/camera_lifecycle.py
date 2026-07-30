"""Camera ownership helpers that do not depend on the GUI toolkit."""

from typing import Any, Optional, Protocol, Tuple


class CalibratingAnalyzer(Protocol):
    """Interface required for calibration camera lifecycle management."""

    def calibrate(self) -> Any:
        """Capture the user's calibration baseline."""

    def release(self) -> None:
        """Release the camera and detector resources."""


def calibrate_and_manage_camera(
    analyzer: CalibratingAnalyzer, keep_camera_open: bool
) -> Tuple[Any, Optional[CalibratingAnalyzer]]:
    """Calibrate and retain the analyzer only when tracking will follow."""
    try:
        result = analyzer.calibrate()
    except Exception:
        analyzer.release()
        raise

    retain_analyzer = keep_camera_open and result is not None
    if not retain_analyzer:
        analyzer.release()

    return result, analyzer if retain_analyzer else None
