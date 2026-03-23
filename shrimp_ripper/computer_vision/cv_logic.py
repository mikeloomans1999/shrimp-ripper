"""
Function for computer vision logic using the mediapipe and opencv library and the face model.
"""

import json
import os
import time

import cv2
import numpy as np
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
from shrimp_ripper.utils import get_resource_path
from shrimp_ripper.computer_vision.touch_detection import is_hand_touching_face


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


# Attempt to import drawing utilities, but provide fallback if missing
try:
    from mediapipe.tasks.python.vision import drawing_utils
    from mediapipe.tasks.python.vision import drawing_styles

    HAS_DRAWING_UTILS = True
except ImportError:
    HAS_DRAWING_UTILS = False


class PostureAnalyzer:
    def __init__(self, camera_index=0):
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
        self.baseline_eye_dist = 0.05  # Default baseline
        self.baseline_nose_ratio = 0.5  # Default baseline (nose_v_dist / eye_dist)

        # Initialize MediaPipe Pose Landmarker
        model_path = get_resource_path("pose_landmarker.task")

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

        self.in_rest_mode = False
        self.normal_fps = 0.5
        self.rest_fps = 0.2  # Check every 5 seconds when resting
        self.baseline_look_down_angle = 0.0
        self.baseline_craning_angle = 0.0

    def set_fps(self, fps):
        self.fps = fps
        self.normal_fps = fps

    def _get_metrics(self, frame):
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
        detection_result = self.detector.detect(mp_image)

        if not detection_result.pose_landmarks:
            return None, None

        landmarks = detection_result.pose_landmarks[0]

        # Landmark indices (from MediaPipe Pose):
        # 0: Nose
        # 2: Left eye
        # 5: Right eye
        # 11: Left shoulder
        # 12: Right shoulder
        nose = landmarks[0]
        left_eye = landmarks[2]
        right_eye = landmarks[5]
        left_shoulder = landmarks[11]
        right_shoulder = landmarks[12]

        # Check if eyes and nose are detected with sufficient confidence
        if (
            left_eye.presence < 0.7
            or right_eye.presence < 0.7
            or nose.presence < 0.7
            or left_eye.visibility < 0.7
            or right_eye.visibility < 0.7
            or nose.visibility < 0.7
        ):
            return None, detection_result

        # Check if looking away: nose should be between eyes horizontally
        eye_min_x = min(left_eye.x, right_eye.x)
        eye_max_x = max(left_eye.x, right_eye.x)
        eye_width = eye_max_x - eye_min_x
        if nose.x < eye_min_x - eye_width * 0.5 or nose.x > eye_max_x + eye_width * 0.5:
            return None, detection_result

        # Eye distance (2D)
        eye_dist = (
            (left_eye.x - right_eye.x) ** 2 + (left_eye.y - right_eye.y) ** 2
        ) ** 0.5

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

        return (eye_dist, look_down_angle, craning_angle), detection_result

    def calibrate(self):
        ret, frame = self.cap.read()
        if not ret:
            return None

        metrics, _ = self._get_metrics(frame)
        if metrics:
            (
                self.baseline_eye_dist,
                self.baseline_look_down_angle,
                self.baseline_craning_angle,
            ) = metrics
            # Return same signature as before to keep compatibility with app.py if possible
            return (
                self.baseline_look_down_angle,
                self.baseline_eye_dist,
                self.baseline_craning_angle,
            )
        return None

    def draw_landmarks_on_image(self, rgb_image, detection_result):
        if not detection_result or not detection_result.pose_landmarks:
            return rgb_image

        pose_landmarks_list = detection_result.pose_landmarks
        annotated_image = np.copy(rgb_image)

        # Loop through the detected poses to visualize.
        for idx in range(len(pose_landmarks_list)):
            pose_landmarks = pose_landmarks_list[idx]

            if HAS_DRAWING_UTILS:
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
            "score": 100.0,
            "shoulders": [],
            "in_rest_mode": self.in_rest_mode,
            "face_touching": False,
            "face_touch_hand": None,
        }

        if metrics and result:
            self.in_rest_mode = False
            eye_dist, look_angle, crane_angle = metrics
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

            # Score calculation
            # 1. Leaning forward: eye_dist > baseline_eye_dist
            dist_score = 100
            if eye_dist > self.baseline_eye_dist:
                dist_score = max(
                    0,
                    100
                    - (eye_dist - self.baseline_eye_dist)
                    / self.baseline_eye_dist
                    * 500,
                )

            # 2. Looking down: look_angle > baseline_look_down_angle
            look_score = 100
            if look_angle > self.baseline_look_down_angle:
                # Difference in angle (radians). 0.2 rad (~11 deg) increase results in significant drop
                look_score = max(
                    0, 100 - (look_angle - self.baseline_look_down_angle) * 500
                )

            # 3. Craning neck: crane_angle > baseline_craning_angle
            crane_score = 100
            if crane_angle > self.baseline_craning_angle:
                # 0.2 rad increase results in significant drop
                crane_score = max(
                    0, 100 - (crane_angle - self.baseline_craning_angle) * 500
                )

            data["score"] = (dist_score + look_score + crane_score) / 3
        else:
            self.in_rest_mode = True
            data["score"] = (
                100.0  # Default to good score when no one is present to avoid alerts
            )
            data["in_rest_mode"] = True

        return frame, data

    def release(self):
        self.cap.release()
        self.detector.close()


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
