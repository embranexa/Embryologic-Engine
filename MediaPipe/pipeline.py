
# ========== [ PIPELINE ] ==========

from loggable import Loggable, MsgType
from abc import abstractmethod
class Node(Loggable):
    def __init__(self):
        super().__init__()

    @abstractmethod
    def connect(self) -> None:
        pass

    def connect_full(self) -> None:
        try:
            self.connect()
            self.log('Connected',msg_type=MsgType.SUCCESS)
        except Exception as e:
            self.log(f'Failed to connect: {e}',msg_type=MsgType.ERROR)


    @abstractmethod
    def close(self) -> None:
        pass

    def close_full(self) -> None:
        try:
            self.close()
            self.log('Closed',msg_type=MsgType.SUCCESS)
        except Exception as e:
            self.log(f'Failed to close: {e}',msg_type=MsgType.ERROR)

# ========== [ 1. SOURCES ] ==========

class Source(Node):
    def __init__(self):
        super().__init__()

    @abstractmethod
    def produce(self) -> 'frame':
        return None

import cv2
class Web_Cam_Source(Source):
    def __init__(self,webcam='/dev/video0'):
        super().__init__()

        self.webcam = webcam

    def connect(self):

        # Replace with your webcam device (e.g., /dev/video0 on Linux)


        self.cap = cv2.VideoCapture(self.webcam)
        if not self.cap.isOpened():
            raise RuntimeError(f"Failed to open webcam: {self.webcam}")

        # makes FPS wayyyy faster
        self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'MJPG'))

        # BREAKS ??
        # self.log(self.get_attributes())
        # return

        # Apply settings HERE
        # self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        # self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 360)
        # self.cap.set(cv2.CAP_PROP_FPS, 60)

        attributes = {
            'width':self.cap.get(cv2.CAP_PROP_FRAME_WIDTH),
            'height':self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT),
            'fps':self.cap.get(cv2.CAP_PROP_FPS)
        }

        self.log(attributes)

        return

        # cap = cv2.VideoCapture(self.webcam)
        cap = cv2.VideoCapture(0)
        cap.set(3, 1280)  # Set width to 1280 (720p)
        cap.set(4, 720)   # Set height to 720 (720p)

        self.cap = cap

    def close(self):
        self.cap.release()

    def produce(self):
        ret, frame = self.cap.read()
        terminate = not ret

        # mirror frame
        frame = cv2.flip(frame, 1)

        return frame, terminate

    def get_attributes(self):
        width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = int(self.cap.get(cv2.CAP_PROP_FPS))

        return {
            'width':width,
            'height':height,
            'fps':fps
        }

# ========== [ 2. PROCESSORS ] ==========

class Processor(Node):
    def __init__(self):
        super().__init__()

    @abstractmethod
    def process(self,frame) -> tuple['frame','keypoints']:
        return [None]*2

# ========== [ 3. KEYPOINT SINKS ] ==========

import time

class Sink_Keypoint(Node):
    def __init__(self):
        super().__init__()

    @staticmethod
    def extract_side(hand):
        hand_side = hand[0].category_name.lower()
        return 'right' if hand_side == 'left' else 'left'

    @abstractmethod
    def consume(self,result) -> None:

        # self.log(result)

        hands = [Sink_Keypoint.extract_side(hand) for hand in result.handedness]
        # print(result)
        # return

        for hand_side in ['right','left']:
            prefix = f'/{hand_side}'
            side_active = 1 if hand_side in hands else 0
            self.send(address=f'{prefix}/active', 
                        payload=side_active)
            

        for hand_index,hand_side in enumerate(hands):

            # hand_side = result.handedness[hand_index][0].category_name.lower()
            # hand_side = Sink_Keypoint.mirror(hand_side)
            prefix = f'/{hand_side}'
            
            for landmark_index, landmark in enumerate(result.hand_landmarks[hand_index]):
                for axis in ['x','y','z']:
                    value = eval(f'landmark.{axis}')
                    self.send(address=f'{prefix}/landmark/{landmark_index}/{axis}', 
                                payload=value)
                    # self.send(address=f'{prefix}/landmark/{landmark_index}', 
                    #             payload=[landmark.x, landmark.y, landmark.z])
            
            for landmark_index, landmark in enumerate(result.hand_world_landmarks[hand_index]):
                for axis in ['x','y','z']:
                    value = eval(f'landmark.{axis}')
                    self.send(address=f'{prefix}/world/{landmark_index}/{axis}', 
                                payload=value)
            

class Log_Streamer_Sink(Sink_Keypoint):
    def __init__(self):
        super().__init__()

    def send(self,address,payload):
        self.log(f'{address} {payload}',msg_type=MsgType.SENDING)

    def consume(self,result):
        super().consume(result)
        
        print()
        print()

class OSC_Sink_Keypoint(Sink_Keypoint):
    def __init__(self,host='127.0.0.1',port=8002):
        super().__init__()

        self.host,self.port = host,port

    def connect(self):
        from pythonosc import udp_client
        self.client = udp_client.SimpleUDPClient(self.host, self.port)

    def send(self,address,payload):
        self.client.send_message(address, payload)
        # self.log(f'{address} {payload}',msg_type=MsgType.SENDING)
        if (address == '/right/active' or address == '/left/active') and payload == 1:
            self.log(f'SENDING DATA {time.time():.2f}',msg_type=MsgType.ACTING)

    def consume(self,result):
        super().consume(result)
        # self.log(f'sending result',msg_type=MsgType.SENDING)
        

# ========== [ 4. VIDEO SINKS ] ==========

class Sink_Video(Node):
    def __init__(self):
        super().__init__()

    @abstractmethod
    def consume(self,frame,keypoints) -> None:
        pass


class Display_Cam_Sink(Sink_Video):
    def __init__(self):
        super().__init__()

    def connect(self):
        from hand_detector_model import Keypoint_Drawer
        self.processor = Keypoint_Drawer()

    def consume(self,frame,result) -> bool:

        frame = self.processor.process(frame,result)
        
        cv2.imshow('MediaPipe Hand Tracking', frame)

        # signal terminate
        if cv2.waitKey(1) & 0xFF == ord('q'):
            return True

DEFAULT_ATTRIBUTES = {
    'width':640,
    'height':480,
    'fps':30
}


class Virtual_Cam_Sink(Sink_Video):
    def __init__(self,device='/dev/video2'):
        super().__init__()

        self.device = device

    def connect(self,
                attributes=DEFAULT_ATTRIBUTES):

        width,height,fps = attributes.values()
        
        import pyvirtualcam
        self.cam = pyvirtualcam.Camera(device=self.device,
                                       width=width,
                                        height=height,
                                        fps=fps)

    def consume(self,frame,keypoints):

        # resolve blue tint
        frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        self.cam.send(frame)
