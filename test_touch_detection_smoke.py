from shrimp_ripper.computer_vision.touch_detection import is_hand_touching_face


class P:
    def __init__(self, x, y):
        self.x = x
        self.y = y


def run():
    nose = P(0.5, 0.5)
    le = P(0.4, 0.5)
    re = P(0.6, 0.5)

    # Baseline wrist near nose
    rw = P(0.52, 0.5)
    print("case1 wrist-near", is_hand_touching_face(nose, le, re, right_wrist=rw))

    # Wrist far should not trigger
    rw_far = P(0.9, 0.1)
    print("case2 wrist-far", is_hand_touching_face(nose, le, re, right_wrist=rw_far))

    # Left wrist near should trigger
    lw = P(0.49, 0.49)
    print(
        "case3 left-wrist-near",
        is_hand_touching_face(nose, le, re, left_wrist=lw, right_wrist=rw_far),
    )

    # Fingertip near with wrist far should still trigger (less strict)
    r_index_near = P(0.68, 0.5)  # 0.18 away (eye_dist=0.2), within threshold
    print(
        "case4 right-index-near+wr-far",
        is_hand_touching_face(
            nose, le, re, right_wrist=rw_far, right_hand_points=[r_index_near]
        ),
    )

    # Fingertip slightly further out should now trigger with scale 1.3
    r_index_at_1_1 = P(0.72, 0.5)  # 0.22 away, scale 1.1 equivalent
    print(
        "case5 at scale 1.1",
        is_hand_touching_face(
            nose, le, re, right_hand_points=[r_index_at_1_1], threshold_scale=1.3
        ),
    )

    # Fingertip way out should still not trigger
    r_index_way_out = P(0.8, 0.5)  # 0.3 away, scale 1.5 equivalent
    print(
        "case6 way out",
        is_hand_touching_face(
            nose, le, re, right_hand_points=[r_index_way_out], threshold_scale=1.3
        ),
    )


if __name__ == "__main__":
    run()
