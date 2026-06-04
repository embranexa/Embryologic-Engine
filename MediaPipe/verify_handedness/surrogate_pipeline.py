from pipeline import Source, Processor, Sink_Video
from abc import abstractmethod


class Blank(Source):
    def __init__(self, width=640, height=480):
        super().__init__()
        self.width = width
        self.height = height

    @abstractmethod
    def produce(self) -> 'frame':
        # Create blank frame
        frame = np.zeros((self.height, self.width, 3), dtype=np.uint8)
        
        terminate = False  # Always produce frames

        return frame, terminate


    def get_attributes(self):
        # doesn't do anything
        return {
            'width': self.width,
            'height': self.height,
            'fps': 5  # Synthetic, can be set as needed
        }


import numpy as np
import cv2
import random
import math

from collections import deque

from loggable import MsgType

# SQUARE = LEFT = GREEN
class Handedness_Verifier_Surrogate_v1(Processor):
    def __init__(self, history=10):
        super().__init__()
        # Store last N frames of hand positions for smoothing
        self.history = history
        self.last_positions = deque(maxlen=history)  # Each entry: {'square': (x, y), 'circle': (x, y)}

    def verify_handedness(self, result):
        # Save current positions
        square_x, _ = result['square']['coords']
        circle_x, _ = result['circle']['coords']
        self.last_positions.append({'square': square_x, 'circle': circle_x})

        # Compute average x for each hand over history for stability (optional)
        avg_square_x = np.mean([pos['square'] for pos in self.last_positions])
        avg_circle_x = np.mean([pos['circle'] for pos in self.last_positions])

        # Decide which is left/right based on x position (leftmost is left hand)
        if avg_square_x < avg_circle_x:
            # Square is left, circle is right
            result['square']['handedness'] = 'left'
            result['circle']['handedness'] = 'right'
        else:
            # Circle is left, square is right
            result['square']['handedness'] = 'right'
            result['circle']['handedness'] = 'left'

        return result

import numpy as np

class Handedness_Verifier_Surrogate(Processor):
    def __init__(self):
        super().__init__()
        # Store previous frame's hand info: {id: {'coords': (x, y), 'handedness': 'left'/'right'}}
        self.prev_hands = {}

    def verify_handedness(self, result):
        # Extract current hand data
        hands = [
            {'label': 'square', 'coords': np.array(result['square']['coords']), 'handedness': result['square']['handedness']},
            {'label': 'circle', 'coords': np.array(result['circle']['coords']), 'handedness': result['circle']['handedness']}
        ]

        # If no previous hands, initialize
        if not self.prev_hands:
            self.prev_hands = {
                'square': {'coords': hands[0]['coords'], 'handedness': hands[0]['handedness']},
                'circle': {'coords': hands[1]['coords'], 'handedness': hands[1]['handedness']}
            }
            return result

        # Match current hands to previous hands by minimal distance
        prev_coords = [self.prev_hands['square']['coords'], self.prev_hands['circle']['coords']]
        curr_coords = [h['coords'] for h in hands]
        dists = np.linalg.norm(np.array(prev_coords)[:, None, :] - np.array(curr_coords)[None, :, :], axis=2)

        # Hungarian algorithm for optimal assignment (since only 2 hands, can do manually)
        if dists[0,0] + dists[1,1] <= dists[0,1] + dists[1,0]:
            assignment = [0, 1]
        else:
            assignment = [1, 0]

        # For each previous hand, check if the handedness label is consistent
        corrected = {}
        for prev_label, curr_idx in zip(['square', 'circle'], assignment):
            prev_hand = self.prev_hands[prev_label]
            curr_hand = hands[curr_idx]
            # If the current handedness label disagrees with previous, but the hand is closest, keep previous label
            if curr_hand['handedness'] != prev_hand['handedness']:
                # Overwrite with previous label
                curr_hand['handedness'] = prev_hand['handedness']
            corrected[curr_hand['label']] = {
                'coords': tuple(curr_hand['coords']),
                'handedness': curr_hand['handedness']
            }

        # Update previous hands for next frame
        self.prev_hands = {
            'square': corrected['square'],
            'circle': corrected['circle']
        }

        return corrected

class Centroid_Landmark_Generator(Source):
    def __init__(self, width=640, height=480, square_size=40, circle_radius=20):
        super().__init__()
        self.width = width
        self.height = height
        self.square_size = square_size
        self.circle_radius = circle_radius

        # Parameters for circular motion
        self.square_angle = random.uniform(0, 2 * math.pi)
        self.circle_angle = random.uniform(0, 2 * math.pi)
        self.square_radius = min(width, height) // 3
        self.circle_radius_motion = min(width, height) // 4

        # Centers for the orbits
        self.square_center = (width // 2 - 80, height // 2)
        self.circle_center = (width // 2 + 80, height // 2)

        # For drunken walk
        self.square_noise = [0, 0]
        self.circle_noise = [0, 0]

        self.handedness_verifier = Handedness_Verifier_Surrogate()

    @staticmethod
    def noisify_handedness(threshold=.95):
        return random.random()<.95

    def extract_landmarks(self,frame=None):
        # Update angles for smooth circular motion
        self.square_angle += 0.03 + random.uniform(-0.01, 0.01)
        self.circle_angle += 0.025 + random.uniform(-0.01, 0.01)

        # Drunken walk noise (small random jitter)
        self.square_noise[0] += random.uniform(-2, 2)
        self.square_noise[1] += random.uniform(-2, 2)
        self.circle_noise[0] += random.uniform(-2, 2)
        self.circle_noise[1] += random.uniform(-2, 2)

        # Clamp noise to reasonable bounds
        self.square_noise[0] = np.clip(self.square_noise[0], -20, 20)
        self.square_noise[1] = np.clip(self.square_noise[1], -20, 20)
        self.circle_noise[0] = np.clip(self.circle_noise[0], -20, 20)
        self.circle_noise[1] = np.clip(self.circle_noise[1], -20, 20)

        # Calculate positions
        square_x = int(self.square_center[0] + self.square_radius * math.cos(self.square_angle) + self.square_noise[0])
        square_y = int(self.square_center[1] + self.square_radius * math.sin(self.square_angle) + self.square_noise[1])
        circle_x = int(self.circle_center[0] + self.circle_radius_motion * math.cos(self.circle_angle) + self.circle_noise[0])
        circle_y = int(self.circle_center[1] + self.circle_radius_motion * math.sin(self.circle_angle) + self.circle_noise[1])

        # SQUARE SHOULD ALWAYS BE LEFT -> GREEN
        square_is_left = Centroid_Landmark_Generator.noisify_handedness()

        result = {
            'square':{
                'coords':(square_x, square_y),
                'handedness':'left' if square_is_left else 'right'
            },
            'circle':{
                'coords':(circle_x, circle_y),
                'handedness':'right' if square_is_left else 'left'
            }
        }

        return result

    def process(self, frame):

        result = self.extract_landmarks(frame)

        violated = False
        if result['square']['handedness'] == 'right':
            violated = True

        result = self.handedness_verifier.verify_handedness(result)

        if violated:
            if result['square']['handedness'] == 'right':
                self.log('HANDEDNESS VIOLATED',msg_type=MsgType.ERROR)
            else:
                self.log('HANDEDNESS CORRECTED',msg_type=MsgType.SUCCESS)

        return frame, result

class Centroid_Drawer(Processor):
    def __init__(self, width=640, height=480, square_size=40, circle_radius=20):
        super().__init__()
        self.width = width
        self.height = height
        self.square_size = square_size
        self.circle_radius = circle_radius

    def process(self,frame,result) -> 'frame':

        square_x,square_y = result['square']['coords']
        circle_x,circle_y = result['circle']['coords']

        GREEN = (0, 255, 0)
        RED = (0, 0, 255)

        def get_color(shape):
            return GREEN if result[shape]['handedness'] == 'left' else RED

        # Draw square (left hand)
        top_left = (square_x, square_y)
        bottom_right = (square_x + self.square_size, square_y + self.square_size)
        cv2.rectangle(frame, top_left, bottom_right, get_color('square'), -1)  # Green square

        # Draw circle (right hand)
        center = (circle_x, circle_y)
        cv2.circle(frame, center, self.circle_radius, get_color('circle'), -1)  # Red circle

        return frame

class Display_Centroids(Sink_Video):
    def __init__(self):
        super().__init__()

        self.processor = Centroid_Drawer()

    def consume(self,frame,result=None) -> bool:

        frame = self.processor.process(frame,result)

        cv2.imshow('Centroids', frame)

        # signal terminate
        if cv2.waitKey(1) & 0xFF == ord('q'):
            return True