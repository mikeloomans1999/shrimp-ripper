"""
Function for computer vision logic using the mediapipe and opencv library and the face model.
"""

import json
import logging
import os
import time
from typing import Optional, Tuple

import cv2
import numpy as np
from shrimp_ripper.utils import get_resource_path
from shrimp_ripper.computer_vision.touch_detection import is_hand_touching_face
from shrimp_ripper.computer_vision.posture_scoring import (
    PostureMetrics,
    calculate_normalized_chin_metric,
    calculate_stable_baseline,
    calculate_stable_scalar_baseline,
    calculate_posture_score,
    smooth_metrics,
)


CALIBRATION_TARGET_SAMPLES = 30
CALIBRATION_MIN_SAMPLES = 15
CALIBRATION_MAX_FRAMES = 90
CHIN_LANDMARK_INDEX = 152
FACE_DETECTION_INTERVAL = 0.5

LOGGER = logging.getLogger(__name__)

mp = None
python = None
vision = None


def list_available_cameras():
    """Returns a list of available camera indices, suppressing noisy driver warnings."""
    available_cameras = []

    # Silence stderr temporarily to avoid noisy OpenCV/driver warnings during probing
    try:
        null_fd = os.open(os.devnull, os.O_RDWR)
        old_stderr = os.dup(2)
        os.dup2(null_fd, 2)
    except Exception:
        null_fd = old_stderr = None

    try:
        # Try first 5 indices
        for i in range(5):
            try:
                cap = cv2.VideoCapture(i)
                if cap is not None and cap.isOpened():
                    available_cameras.append(i)
                    cap.release()
            except Exception:
                pass
    finally:
        if old_stderr is not None:
            os.dup2(old_stderr, 2)
            os.close(old_stderr)
        if null_fd is not None:
            os.close(null_fd)

    return available_cameras


drawing_utils = None
drawing_styles = None


def _load_mediapipe_tasks():
    """Load MediaPipe task modules only when an analyzer is constructed."""
    global python, vision
    if python is None:
        from mediapipe.tasks import python as mediapipe_python

        python = mediapipe_python
    if vision is None:
        from mediapipe.tasks.python import vision as mediapipe_vision

        vision = mediapipe_vision


def _load_mediapipe_core():
    """Load MediaPipe image primitives only when processing a frame."""
    global mp
    if mp is None:
        import mediapipe as mediapipe_module

        mp = mediapipe_module


def _load_drawing_utilities():
    """Load optional landmark drawing helpers on first use."""
    global drawing_styles, drawing_utils
    if drawing_utils is not None and drawing_styles is not None:
        return
    try:
        from mediapipe.tasks.python.vision import drawing_styles as styles
        from mediapipe.tasks.python.vision import drawing_utils as utils

        drawing_styles = styles
        drawing_utils = utils
    except ImportError:
        drawing_styles = False
        drawing_utils = False


class PostureAnalyzer:
    def __init__(self, camera_index=0):
        _load_mediapipe_tasks()
        self.cap = cv2.VideoCapture(camera_index)
        if not self.cap.isOpened():
            # Try alternative backend if default fails
            self.cap = (
                cv2.VideoCapture(camera_index, cv2.CAP_DSHOW)
                if os.name == "nt"
                else cv2.VideoCapture(camera_index)
            )

        self.fps = 0.2
        self.last_frame_time = 0
        self.baseline_eye_dist = 0.25  # Eye width normalized by shoulder width
        self.baseline_nose_ratio = 0.5  # Default baseline (nose_v_dist / eye_dist)

        # Initialize MediaPipe Pose Landmarker
        model_path = get_resource_path("shrimp_ripper/models/pose_landmarker.task")

        base_options = python.BaseOptions(model_asset_path=model_path)
        options = vision.PoseLandmarkerOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.IMAGE,
            num_poses=1,
            min_pose_detection_confidence=0.5,
            min_pose_presence_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self.detector = vision.PoseLandmarker.create_from_options(options)

        self.face_detector = None
        try:
            face_model_path = get_resource_path("shrimp_ripper/models/face_landmarker.task")
            face_options = vision.FaceLandmarkerOptions(
                base_options=python.BaseOptions(model_asset_path=face_model_path),
                running_mode=vision.RunningMode.IMAGE,
                num_faces=1,
                min_face_detection_confidence=0.5,
                min_face_presence_confidence=0.5,
                min_tracking_confidence=0.5,
            )
            self.face_detector = vision.FaceLandmarker.create_from_options(face_options)
        except (OSError, RuntimeError, ValueError) as exc:
            LOGGER.warning("Chin detection is unavailable: %s", exc)

        self.in_rest_mode = False
        self.normal_fps = 0.5
        self.rest_fps = 0.2  # Check every 5 seconds when resting
        self.baseline_look_down_angle = 0.0
        self.baseline_craning_angle = 0.0
        self.smoothed_metrics = None
        self.last_calibration_error = ""
        self.baseline_chin_metric: Optional[float] = None
        self.smoothed_chin_metric: Optional[float] = None
        self.cached_chin_metric: Optional[float] = None
        self.last_face_detection_time = 0.0
        self.last_detection_time = time.time()

    def set_fps(self, fps):
        self.fps = fps
        self.normal_fps = fps

    def _get_metrics(self, frame):
        _load_mediapipe_core()

        # Handle non-square images by padding to square to avoid MediaPipe
        # projection warnings and potential detection failures on some platforms.
        h, w = frame.shape[:2]
        if h != w:
            size = max(h, w)
            pad_h = (size - h) // 2
            pad_w = (size - w) // 2
            input_frame = cv2.copyMakeBorder(
                frame,
                pad_h,
                size - h - pad_h,
                pad_w,
                size - w - pad_w,
                cv2.BORDER_CONSTANT,
                value=[0, 0, 0],
            )
        else:
            size = h
            pad_h = pad_w = 0
            input_frame = frame

        rgb_frame = cv2.cvtColor(input_frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
        detection_result = self.detector.detect(mp_image)

        if not detection_result.pose_landmarks:
            return None, None

        # Transform landmarks back to original image coordinates
        landmarks = detection_result.pose_landmarks[0]
        adjusted_landmarks = []
        for lm in landmarks:
            # Normalized coordinates in square image -> original image coordinates
            new_x = (lm.x * size - pad_w) / w
            new_y = (lm.y * size - pad_h) / h
            # We create a simple object with the same attributes as NormalizedLandmark
            # to avoid complex imports, as PoseLandmarkerResult expects an object with these.
            # MediaPipe's detect() returns objects that are compatible with this structure.
            adjusted_lm = type(
                "AdjustedLandmark",
                (),
                {
                    "x": new_x,
                    "y": new_y,
                    "z": lm.z,  # z-scale is relative to square width, which is fine
                    "visibility": lm.visibility,
                    "presence": lm.presence,
                },
            )()
            adjusted_landmarks.append(adjusted_lm)

        landmarks = adjusted_landmarks
        # Also update the result object for drawing functions
        detection_result.pose_landmarks[0] = adjusted_landmarks

        nose = adjusted_landmarks[0]
        left_eye = adjusted_landmarks[2]
        right_eye = adjusted_landmarks[5]
        left_shoulder = adjusted_landmarks[11]
        right_shoulder = adjusted_landmarks[12]

        # Check if eyes and nose are detected with sufficient confidence
        # Reduced thresholds (from 0.7/0.6 to 0.5) to be less restrictive
        if (
            landmarks[2].presence < 0.5
            or landmarks[5].presence < 0.5
            or landmarks[0].presence < 0.5
            or landmarks[2].visibility < 0.5
            or landmarks[5].visibility < 0.5
            or landmarks[0].visibility < 0.5
            or landmarks[11].presence < 0.4
            or landmarks[12].presence < 0.4
            or landmarks[11].visibility < 0.4
            or landmarks[12].visibility < 0.4
        ):
            return None, detection_result

        # Check if looking away: nose should be between eyes horizontally
        eye_min_x = min(left_eye.x, right_eye.x)
        eye_max_x = max(left_eye.x, right_eye.x)
        eye_width = eye_max_x - eye_min_x
        eye_mid_x = (left_eye.x + right_eye.x) / 2
        if eye_width < 1e-6 or abs(nose.x - eye_mid_x) > eye_width * 0.65:
            return None, detection_result

        # Eye distance (2D)
        eye_dist = (
            (left_eye.x - right_eye.x) ** 2 + (left_eye.y - right_eye.y) ** 2
        ) ** 0.5
        shoulder_dist = (
            (left_shoulder.x - right_shoulder.x) ** 2
            + (left_shoulder.y - right_shoulder.y) ** 2
        ) ** 0.5
        if shoulder_dist < 1e-6 or eye_dist < 1e-6:
            return None, detection_result

        # Camera-distance changes affect both measurements, so this ratio is
        # substantially more stable than raw eye distance.
        forward_ratio = eye_dist / shoulder_dist

        # Looking down angle (using vertical distance between nose and eye midpoint)
        eye_mid_y = (left_eye.y + right_eye.y) / 2
        nose_v_dist = nose.y - eye_mid_y
        look_down_angle = np.arctan2(nose_v_dist, eye_dist)

        # Craning angle (angle between eyes and shoulders in Y-Z plane)
        eye_mid_z = (left_eye.z + right_eye.z) / 2
        shoulder_mid_y = (left_shoulder.y + right_shoulder.y) / 2
        shoulder_mid_z = (left_shoulder.z + right_shoulder.z) / 2

        dy = shoulder_mid_y - eye_mid_y  # positive
        dz = eye_mid_z - shoulder_mid_z  # negative if eyes are forward
        craning_angle = np.arctan2(-dz, dy)

        return (forward_ratio, look_down_angle, craning_angle), detection_result

    def _get_chin_metric(self, frame, pose_result, force=False):
        """Measure chin-to-shoulder spacing, normalized by shoulder width."""
        if self.face_detector is None or not pose_result.pose_landmarks:
            return None

        _load_mediapipe_core()
        current_time = time.time()
        if (
            not force
            and current_time - self.last_face_detection_time < FACE_DETECTION_INTERVAL
        ):
            return self.cached_chin_metric

        self.last_face_detection_time = current_time

        # Handle non-square images by padding to square for consistency with pose detection
        h, w = frame.shape[:2]
        if h != w:
            size = max(h, w)
            pad_h = (size - h) // 2
            pad_w = (size - w) // 2
            input_frame = cv2.copyMakeBorder(
                frame,
                pad_h,
                size - h - pad_h,
                pad_w,
                size - w - pad_w,
                cv2.BORDER_CONSTANT,
                value=[0, 0, 0],
            )
        else:
            size = h
            pad_h = pad_w = 0
            input_frame = frame

        rgb_frame = cv2.cvtColor(input_frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
        try:
            face_result = self.face_detector.detect(mp_image)
        except RuntimeError as exc:
            LOGGER.warning("Disabling chin detection after inference failure: %s", exc)
            self.face_detector.close()
            self.face_detector = None
            self.cached_chin_metric = None
            return None

        if not face_result.face_landmarks:
            self.cached_chin_metric = None
            return None

        face_landmarks = face_result.face_landmarks[0]
        if len(face_landmarks) <= CHIN_LANDMARK_INDEX:
            self.cached_chin_metric = None
            return None

        chin = face_landmarks[CHIN_LANDMARK_INDEX]
        # Transform chin landmark back to original image coordinates
        chin_y_orig = (chin.y * size - pad_h) / h

        pose_landmarks = pose_result.pose_landmarks[0]
        left_shoulder = pose_landmarks[11]
        right_shoulder = pose_landmarks[12]

        self.cached_chin_metric = calculate_normalized_chin_metric(
            chin_y_orig,
            (left_shoulder.x, left_shoulder.y),
            (right_shoulder.x, right_shoulder.y),
        )
        return self.cached_chin_metric

    def calibrate(self):
        """Build a stable baseline from multiple high-confidence frames."""
        samples = []
        chin_samples = []
        self.last_calibration_error = ""

        for _ in range(CALIBRATION_MAX_FRAMES):
            ret, frame = self.cap.read()
            if not ret:
                # Freshly opened cameras often need a moment before they
                # deliver frames (driver/buffer warm-up). Without pacing this,
                # a camera that isn't ready yet burns through the whole frame
                # budget in milliseconds and calibration fails outright on
                # the very first "Start Tracking" click.
                time.sleep(0.05)
                continue
            metrics, pose_result = self._get_metrics(frame)
            if metrics is not None:
                samples.append(metrics)
                chin_metric = self._get_chin_metric(frame, pose_result, force=True)
                if chin_metric is not None:
                    chin_samples.append(chin_metric)
            if len(samples) >= CALIBRATION_TARGET_SAMPLES:
                break

        baseline, self.last_calibration_error = calculate_stable_baseline(
            samples, CALIBRATION_MIN_SAMPLES
        )
        if baseline is None:
            return None

        (
            self.baseline_eye_dist,
            self.baseline_look_down_angle,
            self.baseline_craning_angle,
        ) = baseline
        self.baseline_chin_metric = calculate_stable_scalar_baseline(
            chin_samples, CALIBRATION_MIN_SAMPLES
        )
        self.smoothed_metrics = None
        self.smoothed_chin_metric = None
        return (
            self.baseline_look_down_angle,
            self.baseline_eye_dist,
            self.baseline_craning_angle,
        )

    def draw_landmarks_on_image(self, rgb_image, detection_result):
        if not detection_result or not detection_result.pose_landmarks:
            return rgb_image

        pose_landmarks_list = detection_result.pose_landmarks
        annotated_image = np.copy(rgb_image)

        # Loop through the detected poses to visualize.
        for idx in range(len(pose_landmarks_list)):
            pose_landmarks = pose_landmarks_list[idx]

            _load_drawing_utilities()
            if drawing_utils and drawing_styles:
                drawing_utils.draw_landmarks(
                    image=annotated_image,
                    landmark_list=pose_landmarks,
                    connections=vision.PoseLandmarksConnections.POSE_LANDMARKS,
                    landmark_drawing_spec=drawing_styles.get_default_pose_landmarks_style(),
                )
            else:
                # Fallback: Draw key landmarks if drawing_utils is not available
                h, w, _ = annotated_image.shape
                for lm in pose_landmarks:
                    cx, cy = int(lm.x * w), int(lm.y * h)
                    cv2.circle(annotated_image, (cx, cy), 1, (0, 255, 0), -1)

        return annotated_image

    def get_frame_data(self, draw_landmarks=True):
        ret, frame = self.cap.read()
        if not ret:
            return None

        # Limit FPS based on current mode
        current_time = time.time()
        target_fps = self.rest_fps if self.in_rest_mode else self.fps
        if current_time - self.last_frame_time < (1.0 / target_fps):
            return None
        self.last_frame_time = current_time

        metrics, result = self._get_metrics(frame)

        data = {
            "eyes": [],
            "nose": {},
            "score": None,
            "component_scores": {},
            "posture_issue": None,
            "shoulders": [],
            "in_rest_mode": self.in_rest_mode,
            "face_touching": False,
            "face_touch_hand": None,
        }

        if metrics and result:
            self.last_detection_time = time.time()
            self.in_rest_mode = False
            data["in_rest_mode"] = False
            self.smoothed_metrics = smooth_metrics(self.smoothed_metrics, metrics)
            forward_ratio, look_angle, crane_angle = self.smoothed_metrics
            chin_metric = self._get_chin_metric(frame, result)
            if chin_metric is not None:
                if self.smoothed_chin_metric is None:
                    self.smoothed_chin_metric = chin_metric
                else:
                    self.smoothed_chin_metric = (
                        0.3 * chin_metric + 0.7 * self.smoothed_chin_metric
                    )
            h, w, _ = frame.shape
            landmarks = result.pose_landmarks[0]

            nose = landmarks[0]
            left_eye = landmarks[2]
            right_eye = landmarks[5]
            left_shoulder = landmarks[11]
            right_shoulder = landmarks[12]
            # Wrists and finger tips (hand proximity via Pose landmarker)
            left_wrist = landmarks[15] if len(landmarks) > 15 else None
            right_wrist = landmarks[16] if len(landmarks) > 16 else None
            left_pinky = landmarks[17] if len(landmarks) > 17 else None
            right_pinky = landmarks[18] if len(landmarks) > 18 else None
            left_index = landmarks[19] if len(landmarks) > 19 else None
            right_index = landmarks[20] if len(landmarks) > 20 else None
            left_thumb = landmarks[21] if len(landmarks) > 21 else None
            right_thumb = landmarks[22] if len(landmarks) > 22 else None

            data["eyes"] = [
                {"x": int(left_eye.x * w), "y": int(left_eye.y * h)},
                {"x": int(right_eye.x * w), "y": int(right_eye.y * h)},
            ]
            data["nose"] = {"x": int(nose.x * w), "y": int(nose.y * h)}
            data["shoulders"] = [
                {"x": int(left_shoulder.x * w), "y": int(left_shoulder.y * h)},
                {"x": int(right_shoulder.x * w), "y": int(right_shoulder.y * h)},
            ]

            # Draw landmarks for debug
            if draw_landmarks:
                frame = self.draw_landmarks_on_image(frame, result)

            # Face-touch detection (heuristic using fingertips/thumb/wrist vs nose distance)
            left_points = [
                p
                for p in [left_index, left_thumb, left_pinky, left_wrist]
                if p is not None
            ]
            right_points = [
                p
                for p in [right_index, right_thumb, right_pinky, right_wrist]
                if p is not None
            ]
            touching, which = is_hand_touching_face(
                nose=nose,
                left_eye=left_eye,
                right_eye=right_eye,
                left_hand_points=left_points,
                right_hand_points=right_points,
                threshold_scale=1.3,
            )
            data["face_touching"] = bool(touching)
            data["face_touch_hand"] = which

            # Optional: overlay a subtle indicator if touching face
            if touching and draw_landmarks:
                cv2.putText(
                    frame,
                    "FACE TOUCH",
                    (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.9,
                    (0, 0, 255),
                    2,
                )

            score, component_scores, posture_issue = calculate_posture_score(
                (forward_ratio, look_angle, crane_angle),
                (
                    self.baseline_eye_dist,
                    self.baseline_look_down_angle,
                    self.baseline_craning_angle,
                ),
                self.smoothed_chin_metric,
                self.baseline_chin_metric,
            )
            data["score"] = score
            data["component_scores"] = component_scores
            data["posture_issue"] = posture_issue
        else:
            # Only switch to rest mode if it's been a while since last detection (10 seconds)
            if not self.in_rest_mode and current_time - self.last_detection_time > 10:
                self.in_rest_mode = True

            if self.in_rest_mode:
                self.smoothed_metrics = None
                self.smoothed_chin_metric = None
            data["in_rest_mode"] = self.in_rest_mode

            # Still try to draw landmarks if we have a result (but maybe not enough for metrics)
            if draw_landmarks and result:
                frame = self.draw_landmarks_on_image(frame, result)

        return frame, data

    def release(self):
        self.cap.release()
        self.detector.close()
        if self.face_detector is not None:
            self.face_detector.close()


def main():
    analyzer = PostureAnalyzer()
    try:
        while True:
            result = analyzer.get_frame_data()
            if result:
                frame, data = result
                print(f"Data: {json.dumps(data)}")
                cv2.imshow("Shrimp Ripper Debug", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
    finally:
        analyzer.release()
        cv2.destroyAllWindows()


if (
    __name__ == "__main__"
):  # This can pretty much function as main as well, but there is some disagreement on what is supposed to be main to I implemented main.py for comptability.
    main()
