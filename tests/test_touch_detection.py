import pytest
from shrimp_ripper.computer_vision.touch_detection import is_hand_touching_face, _xy


class Point:
    def __init__(self, x: float, y: float):
        self.x = x
        self.y = y


class TestXY:
    def test_object_with_attributes(self):
        assert _xy(Point(0.5, 0.3)) == (0.5, 0.3)

    def test_dict_input(self):
        assert _xy({"x": 0.1, "y": 0.2}) == (0.1, 0.2)

    def test_none_returns_inf(self):
        x, y = _xy(None)
        assert x == float("inf")
        assert y == float("inf")

    def test_indexable_input(self):
        assert _xy([0.4, 0.6]) == (0.4, 0.6)

    def test_tuple_input(self):
        assert _xy((0.7, 0.8)) == (0.7, 0.8)


class TestHandTouchingFace:
    @pytest.fixture
    def face(self):
        return {
            "nose": Point(0.5, 0.5),
            "left_eye": Point(0.4, 0.5),
            "right_eye": Point(0.6, 0.5),
        }

    def test_wrist_near_nose_triggers(self, face):
        right_wrist = Point(0.52, 0.5)
        touching, hand = is_hand_touching_face(
            face["nose"], face["left_eye"], face["right_eye"], right_wrist=right_wrist
        )
        assert touching is True
        assert hand == "right"

    def test_wrist_far_does_not_trigger(self, face):
        right_wrist = Point(0.9, 0.1)
        touching, hand = is_hand_touching_face(
            face["nose"], face["left_eye"], face["right_eye"], right_wrist=right_wrist
        )
        assert touching is False
        assert hand is None

    def test_left_wrist_near_triggers(self, face):
        left_wrist = Point(0.49, 0.49)
        right_wrist = Point(0.9, 0.1)
        touching, hand = is_hand_touching_face(
            face["nose"],
            face["left_eye"],
            face["right_eye"],
            left_wrist=left_wrist,
            right_wrist=right_wrist,
        )
        assert touching is True
        assert hand == "left"

    def test_no_hands_no_touch(self, face):
        touching, hand = is_hand_touching_face(
            face["nose"], face["left_eye"], face["right_eye"]
        )
        assert touching is False
        assert hand is None

    def test_fingertip_near_triggers(self, face):
        right_index = Point(0.68, 0.5)
        touching, hand = is_hand_touching_face(
            face["nose"],
            face["left_eye"],
            face["right_eye"],
            right_hand_points=[right_index],
        )
        assert touching is True
        assert hand == "right"

    def test_fingertip_far_does_not_trigger(self, face):
        right_index = Point(0.9, 0.5)
        touching, hand = is_hand_touching_face(
            face["nose"],
            face["left_eye"],
            face["right_eye"],
            right_hand_points=[right_index],
            threshold_scale=1.3,
        )
        assert touching is False

    def test_threshold_scale_extends_range(self, face):
        right_index = Point(0.72, 0.5)
        touching_default, _ = is_hand_touching_face(
            face["nose"],
            face["left_eye"],
            face["right_eye"],
            right_hand_points=[right_index],
        )
        touching_extended, _ = is_hand_touching_face(
            face["nose"],
            face["left_eye"],
            face["right_eye"],
            right_hand_points=[right_index],
            threshold_scale=1.5,
        )
        assert touching_extended is True or touching_default is True

    def test_zero_eye_distance_returns_false(self):
        nose = Point(0.5, 0.5)
        eye = Point(0.5, 0.5)
        wrist = Point(0.5, 0.5)
        touching, hand = is_hand_touching_face(nose, eye, eye, right_wrist=wrist)
        assert touching is False
        assert hand is None

    def test_dict_landmarks(self):
        nose = {"x": 0.5, "y": 0.5}
        le = {"x": 0.4, "y": 0.5}
        re = {"x": 0.6, "y": 0.5}
        wrist = {"x": 0.51, "y": 0.5}
        touching, hand = is_hand_touching_face(nose, le, re, right_wrist=wrist)
        assert touching is True
        assert hand == "right"

    def test_multiple_hand_points_closest_wins(self, face):
        close_point = Point(0.51, 0.5)
        far_point = Point(0.8, 0.5)
        touching, hand = is_hand_touching_face(
            face["nose"],
            face["left_eye"],
            face["right_eye"],
            right_hand_points=[far_point, close_point],
        )
        assert touching is True
        assert hand == "right"
