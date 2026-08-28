from unittest.mock import patch, MagicMock
import numpy as np

from shrimp_ripper.computer_vision.cv_logic import (
    CALIBRATION_MAX_FRAMES,
    list_available_cameras,
)


class TestListAvailableCameras:
    @patch("shrimp_ripper.computer_vision.cv_logic.cv2")
    def test_returns_available_camera_indices(self, mock_cv2):
        mock_cap = MagicMock()
        mock_cap.isOpened.return_value = True
        mock_cap.release = MagicMock()
        mock_cv2.VideoCapture.return_value = mock_cap

        cameras = list_available_cameras()
        assert isinstance(cameras, list)
        assert 0 in cameras

    @patch("shrimp_ripper.computer_vision.cv_logic.cv2")
    def test_no_cameras_available(self, mock_cv2):
        mock_cap = MagicMock()
        mock_cap.isOpened.return_value = False
        mock_cv2.VideoCapture.return_value = mock_cap

        cameras = list_available_cameras()
        assert cameras == []

    @patch("shrimp_ripper.computer_vision.cv_logic.cv2")
    def test_camera_exception_handled(self, mock_cv2):
        mock_cv2.VideoCapture.side_effect = Exception("Camera error")

        cameras = list_available_cameras()
        assert cameras == []

    @patch("shrimp_ripper.computer_vision.cv_logic.cv2")
    def test_probes_up_to_5_indices(self, mock_cv2):
        call_count = {"count": 0}

        def mock_capture(index):
            call_count["count"] += 1
            cap = MagicMock()
            cap.isOpened.return_value = index == 0 or index == 2
            return cap

        mock_cv2.VideoCapture.side_effect = mock_capture

        cameras = list_available_cameras()
        assert call_count["count"] == 5
        assert 0 in cameras
        assert 2 in cameras


class TestPostureAnalyzerCameraSetup:
    @patch("shrimp_ripper.computer_vision.cv_logic.vision")
    @patch("shrimp_ripper.computer_vision.cv_logic.python")
    @patch("shrimp_ripper.computer_vision.cv_logic.cv2")
    def test_analyzer_creates_with_default_camera(
        self, mock_cv2, mock_python, mock_vision
    ):
        from shrimp_ripper.computer_vision.cv_logic import PostureAnalyzer

        mock_cap = MagicMock()
        mock_cap.isOpened.return_value = True
        mock_cv2.VideoCapture.return_value = mock_cap

        mock_detector = MagicMock()
        mock_vision.PoseLandmarker.create_from_options.return_value = mock_detector
        mock_vision.PoseLandmarkerOptions.return_value = MagicMock()

        analyzer = PostureAnalyzer(camera_index=0)
        mock_cv2.VideoCapture.assert_called_with(0)
        assert analyzer.cap is mock_cap

    @patch("shrimp_ripper.computer_vision.cv_logic.vision")
    @patch("shrimp_ripper.computer_vision.cv_logic.python")
    @patch("shrimp_ripper.computer_vision.cv_logic.cv2")
    def test_analyzer_uses_custom_camera_index(
        self, mock_cv2, mock_python, mock_vision
    ):
        from shrimp_ripper.computer_vision.cv_logic import PostureAnalyzer

        mock_cap = MagicMock()
        mock_cap.isOpened.return_value = True
        mock_cv2.VideoCapture.return_value = mock_cap

        mock_detector = MagicMock()
        mock_vision.PoseLandmarker.create_from_options.return_value = mock_detector
        mock_vision.PoseLandmarkerOptions.return_value = MagicMock()

        analyzer = PostureAnalyzer(camera_index=2)
        mock_cv2.VideoCapture.assert_called_with(2)
        assert analyzer.cap is mock_cap

    @patch("shrimp_ripper.computer_vision.cv_logic.vision")
    @patch("shrimp_ripper.computer_vision.cv_logic.python")
    @patch("shrimp_ripper.computer_vision.cv_logic.cv2")
    def test_set_fps(self, mock_cv2, mock_python, mock_vision):
        from shrimp_ripper.computer_vision.cv_logic import PostureAnalyzer

        mock_cap = MagicMock()
        mock_cap.isOpened.return_value = True
        mock_cv2.VideoCapture.return_value = mock_cap

        mock_detector = MagicMock()
        mock_vision.PoseLandmarker.create_from_options.return_value = mock_detector
        mock_vision.PoseLandmarkerOptions.return_value = MagicMock()

        analyzer = PostureAnalyzer(camera_index=0)
        analyzer.set_fps(10)
        assert analyzer.fps == 10
        assert analyzer.normal_fps == 10

    @patch("shrimp_ripper.computer_vision.cv_logic.vision")
    @patch("shrimp_ripper.computer_vision.cv_logic.python")
    @patch("shrimp_ripper.computer_vision.cv_logic.cv2")
    def test_release(self, mock_cv2, mock_python, mock_vision):
        from shrimp_ripper.computer_vision.cv_logic import PostureAnalyzer

        mock_cap = MagicMock()
        mock_cap.isOpened.return_value = True
        mock_cv2.VideoCapture.return_value = mock_cap

        mock_detector = MagicMock()
        mock_vision.PoseLandmarker.create_from_options.return_value = mock_detector
        mock_vision.PoseLandmarkerOptions.return_value = MagicMock()

        analyzer = PostureAnalyzer(camera_index=0)
        analyzer.release()
        mock_cap.release.assert_called_once()
        mock_detector.close.assert_called_once()

    @patch("shrimp_ripper.computer_vision.cv_logic.vision")
    @patch("shrimp_ripper.computer_vision.cv_logic.python")
    @patch("shrimp_ripper.computer_vision.cv_logic.cv2")
    def test_get_frame_data_no_frame(self, mock_cv2, mock_python, mock_vision):
        from shrimp_ripper.computer_vision.cv_logic import PostureAnalyzer

        mock_cap = MagicMock()
        mock_cap.isOpened.return_value = True
        mock_cap.read.return_value = (False, None)
        mock_cv2.VideoCapture.return_value = mock_cap

        mock_detector = MagicMock()
        mock_vision.PoseLandmarker.create_from_options.return_value = mock_detector
        mock_vision.PoseLandmarkerOptions.return_value = MagicMock()

        analyzer = PostureAnalyzer(camera_index=0)
        analyzer.last_frame_time = 0
        result = analyzer.get_frame_data()
        assert result is None

    @patch("shrimp_ripper.computer_vision.cv_logic.mp")
    @patch("shrimp_ripper.computer_vision.cv_logic.vision")
    @patch("shrimp_ripper.computer_vision.cv_logic.python")
    @patch("shrimp_ripper.computer_vision.cv_logic.cv2")
    def test_get_frame_data_no_landmark(
        self, mock_cv2, mock_python, mock_vision, mock_mp
    ):
        from shrimp_ripper.computer_vision.cv_logic import PostureAnalyzer

        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        mock_cap = MagicMock()
        mock_cap.isOpened.return_value = True
        mock_cap.read.return_value = (True, frame)
        mock_cv2.VideoCapture.return_value = mock_cap
        mock_cv2.cvtColor.side_effect = lambda f, code: f

        mock_detector = MagicMock()
        mock_result = MagicMock()
        mock_result.pose_landmarks = []
        mock_detector.detect.return_value = mock_result
        mock_vision.PoseLandmarker.create_from_options.return_value = mock_detector
        mock_vision.PoseLandmarkerOptions.return_value = MagicMock()

        analyzer = PostureAnalyzer(camera_index=0)
        analyzer.last_frame_time = 0
        result = analyzer.get_frame_data(draw_landmarks=False)
        assert result is not None
        _, data = result
        assert data["score"] is None
        assert data["in_rest_mode"] is True

    @patch("shrimp_ripper.computer_vision.cv_logic.time.sleep")
    @patch("shrimp_ripper.computer_vision.cv_logic.vision")
    @patch("shrimp_ripper.computer_vision.cv_logic.python")
    @patch("shrimp_ripper.computer_vision.cv_logic.cv2")
    def test_calibrate_no_frame(self, mock_cv2, mock_python, mock_vision, mock_sleep):
        from shrimp_ripper.computer_vision.cv_logic import PostureAnalyzer

        mock_cap = MagicMock()
        mock_cap.isOpened.return_value = True
        mock_cap.read.return_value = (False, None)
        mock_cv2.VideoCapture.return_value = mock_cap

        mock_detector = MagicMock()
        mock_vision.PoseLandmarker.create_from_options.return_value = mock_detector
        mock_vision.PoseLandmarkerOptions.return_value = MagicMock()

        analyzer = PostureAnalyzer(camera_index=0)
        result = analyzer.calibrate()
        assert result is None
        # Failed reads should be paced so a not-yet-ready camera gets real
        # wall-clock warm-up time instead of burning the frame budget instantly.
        assert mock_sleep.call_count == CALIBRATION_MAX_FRAMES
