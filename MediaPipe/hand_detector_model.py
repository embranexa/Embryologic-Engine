# https://github.com/google-ai-edge/mediapipe/issues/6204#issuecomment-3747733552

from pipeline import Processor


import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
from mediapipe.tasks.python.components.containers import Category

import cv2, time
# MP_HANDS = mediapipe.solutions.hands
# MP_HANDS = mediapipe.tasks.python.vision.HandLandmarker

from loggable import MsgType

class Handedness_Verifier(Processor):
    def __init__(self):
        super().__init__()
        self.prev_hands = {}  # {"Left": landmarks, "Right": landmarks}
        self.prev_labels = {}

    @staticmethod
    def get_centroid(landmarks):
        xs = [lm.x for lm in landmarks]
        ys = [lm.y for lm in landmarks]
        return (sum(xs)/len(xs), sum(ys)/len(ys))
    
    def build_corrected_handedness(self, assigned):
        corrected = []
        for label in ["Left", "Right"]:
            if label in assigned:
                category = Category(
                    index=0 if label == "Right" else 1,
                    score=1.0,  # or keep previous score if you track it
                    display_name=label,
                    category_name=label
                )
                corrected.append([category])
        return corrected

    def log_correction(self,result):
        h = [hand[0].category_name for hand in result.handedness]
        corrected_h = [hand[0].category_name for hand in result.corrected_handedness]
        if h != corrected_h:
            self.log('CORRECTING',msg_type=MsgType.ACTING)

    def verify_handedness(self, result, enabled=True):
        result.corrected_handedness = result.handedness

        if not enabled or not result.hand_landmarks:
            self.prev_hands = {}
            return result

        curr_hands = []
        for i, hand_lms in enumerate(result.hand_landmarks):
            centroid = self.get_centroid(hand_lms)
            curr_hands.append({
                "lm": hand_lms,
                "centroid": centroid,
                "mp_label": result.handedness[i][0].category_name if result.handedness else None,
                "mp_score": result.handedness[i][0].score if result.handedness else 0
            })

        assigned = {}

        # If first frame, initialize assignment based on MediaPipe label
        if not self.prev_hands:
            for c in curr_hands:
                label = c["mp_label"]
                if label in ["Left", "Right"]:
                    assigned[label] = c["lm"]
            # If two hands and labels are ambiguous, assign by x position
            if len(curr_hands) == 2 and len(assigned) < 2:
                curr_hands.sort(key=lambda h: h["centroid"][0])
                assigned["Left"] = curr_hands[0]["lm"]
                assigned["Right"] = curr_hands[1]["lm"]
        else:
            # Match by minimal distance to previous centroids
            prev_centroids = {k: self.get_centroid(v) for k, v in self.prev_hands.items()}
            used = set()
            for curr in curr_hands:
                best_label = None
                best_dist = float('inf')
                for label, prev_c in prev_centroids.items():
                    if label in used:
                        continue
                    dx = curr["centroid"][0] - prev_c[0]
                    dy = curr["centroid"][1] - prev_c[1]
                    dist = dx*dx + dy*dy
                    if dist < best_dist:
                        best_dist = dist
                        best_label = label
                if best_label:
                    assigned[best_label] = curr["lm"]
                    used.add(best_label)
            # If a hand is new (not matched), assign by MediaPipe label
            for curr in curr_hands:
                if curr["mp_label"] in ["Left", "Right"] and curr["mp_label"] not in assigned:
                    assigned[curr["mp_label"]] = curr["lm"]

        # Update memory for next frame
        self.prev_hands = assigned

        # Build corrected handedness output
        result.corrected_handedness = self.build_corrected_handedness(self.prev_hands)

        self.log_correction(result)

        return result

class Hand_Keypoint_Extractor(Processor):
    def __init__(self):
        super().__init__()

        self.handedness_verifier = Handedness_Verifier()

    def connect(self):

        model_path = "hand_landmarker.task"

        base_options = python.BaseOptions(model_asset_path=model_path)
        options = vision.HandLandmarkerOptions(
            base_options=base_options,
            num_hands=2,
            min_hand_detection_confidence=0.6,
            # running_mode=vision.RunningMode.IMAGE
            running_mode=vision.RunningMode.VIDEO
        )
        self.landmarker = vision.HandLandmarker.create_from_options(options)


    def close(self):
        self.landmarker.close()

    def extract_landmarks(self,frame):

        rgb_image = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2RGB
        )

        mp_image = mp.Image(
            image_format=mp.ImageFormat.SRGB,
            data=rgb_image
        )

        timestamp_ms = int(time.monotonic() * 1000)

        result = self.landmarker.detect_for_video(
            mp_image,
            timestamp_ms
        )

        return result
    
    def process(self, frame):

        result = self.extract_landmarks(frame)

        # RUNS BUT LOWKEY TRASH ANALYSIS
        # result = self.verify_handedness(result)
        result = self.handedness_verifier.verify_handedness(result,enabled=False)

        return frame, result
    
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

        # draw both hands
        # keypoints = result.hand_landmarks
        # if keypoints:
        #     frame = Keypoint_Drawer.draw_hand_landmarks_tasks_only(frame, keypoints)

        # draw left hand
        
        def extract_side(hand):
            hand_side = hand[0].category_name.lower()
            return 'right' if hand_side == 'left' else 'left'
        
        # print(result)
        # handedness = result.handedness
        handedness = result.corrected_handedness
        hands = [extract_side(hand) for hand in handedness]
        try:
            index_left = hands.index('left')
            # print(hands,index_left)
            if index_left != -1:
                keypoints = [result.hand_landmarks[index_left]]
                frame = Keypoint_Drawer.draw_hand_landmarks_tasks_only(frame, keypoints)
        except ValueError:
            pass

        return frame
