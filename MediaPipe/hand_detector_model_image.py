# https://github.com/google-ai-edge/mediapipe/issues/6204#issuecomment-3747733552

from pipeline import Processor


import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
import cv2
# MP_HANDS = mediapipe.solutions.hands
# MP_HANDS = mediapipe.tasks.python.vision.HandLandmarker

class Hand_Keypoint_Extractor(Processor):
    def __init__(self):
        super().__init__()

    def connect(self):

        model_path = "hand_landmarker.task"

        base_options = python.BaseOptions(model_asset_path=model_path)
        options = vision.HandLandmarkerOptions(
            base_options=base_options,
            num_hands=2,
            min_hand_detection_confidence=0.5,
            running_mode=vision.RunningMode.IMAGE
        )
        self.landmarker = vision.HandLandmarker.create_from_options(options)


    def close(self):
        self.landmarker.close()

    def process(self,frame) -> ['frame','result']:

        rgb_image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_image)

        result = self.landmarker.detect(mp_image)

        return frame,result
    
HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),        # Thumb
    (0, 5), (5, 6), (6, 7), (7, 8),        # Index
    (0, 9), (9, 10), (10, 11), (11, 12),   # Middle
    (0, 13), (13, 14), (14, 15), (15, 16), # Ring
    (0, 17), (17, 18), (18, 19), (19, 20), # Pinky
    (5, 9), (9, 13), (13, 17)              # Palm connections
]

import numpy as np
class Keypoint_Drawer(Processor):
    def __init__(self):
        super().__init__()

    @staticmethod
    def to_pixel(x_norm: float, y_norm: float, w: int, h: int) -> tuple[int, int]:
        # keep to [0,1] to avoid occasional out-of-range artifacts
        x = min(max(x_norm, 0.0), 1.0)
        y = min(max(y_norm, 0.0), 1.0)
        return int(x * w), int(y * h)

    @staticmethod
    def draw_hand_landmarks_tasks_only(
        image_bgr: np.ndarray,
        hand_landmarks_list,
        connections=HAND_CONNECTIONS,
        draw_points=True,
        draw_connections=True,
        point_radius=3,
        point_thickness=-1,
        line_thickness=2,
    ):
        annotated = image_bgr.copy()
        h, w = annotated.shape[:2]

        for hand_landmarks in hand_landmarks_list:
            # Convert normalized landmarks to pixel coords
            pts = [Keypoint_Drawer.to_pixel(lm.x, lm.y, w, h) for lm in hand_landmarks]
            # print(len(pts))

            if draw_connections:
                for a, b in connections:
                    cv2.line(annotated, pts[a], pts[b], (0, 255, 0), line_thickness)

            if draw_points:
                for (x, y) in pts:
                    cv2.circle(annotated, (x, y), point_radius, (0, 0, 255), point_thickness)

        return annotated

    # override issue?
    def process(self,frame,result) -> 'frame':

        keypoints = result.hand_landmarks
        if keypoints:
            frame = Keypoint_Drawer.draw_hand_landmarks_tasks_only(frame, keypoints)
            # self.log(len(keypoints))

        return frame
