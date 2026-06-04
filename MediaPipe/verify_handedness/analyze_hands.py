'''

1. Display Mode
python mp.py --mode display

2. Virtual Webcam Mode
- sudo modprobe v4l2loopback
- python mp.py --mode loopback
- [TD] Video Device In TOP = /dev/video1


'''
# ========== [ ARGS ] ==========

import argparse
def register_args():

    # Parse user parameters
    parser = argparse.ArgumentParser(description='MediaPipe Hand Tracking with Mode Switching')
    parser.add_argument('--mode', type=str, choices=['handedness','debug', 'td'], default='handedness',
                        help='Mode to run the app: "debug" (show video locally) or "td" (send to virtual webcam)')
    # parser.add_argument('--virtualcam_device', type=str, default='/dev/video1',
    #                     help='Virtual webcam device path (default: /dev/video1)')
    # parser.add_argument('--osc_host', type=str, default='127.0.0.1',
    #                     help='OSC host to send keypoints (default: 127.0.0.1)')
    # parser.add_argument('--osc_port', type=int, default=8000,
    #                     help='OSC port to send keypoints (default: 8000)')
    args = parser.parse_args()

    return args

# ========== [ MAIN APP ] ==========

from pipeline import *
from surrogate_pipeline import *
from hand_detector_model import Hand_Keypoint_Extractor
import traceback

class Hand_Sensor(Node):
    def __init__(self):
        super().__init__()

        self.args = register_args()

        self.log(f'Configuring in {self.args.mode} mode',msg_type=MsgType.ACTING)

        self.pipeline = Hand_Sensor.configure_pipeline(self.args)

        self.running = True

    @staticmethod
    def configure_pipeline(args):

        if args.mode == 'handedness':

            pipeline = {
                'source_video':Blank(),
                'processor':Centroid_Landmark_Generator(),
                # 'sink_keypoints':Log_Streamer_Sink(),
                'sink_video':Display_Centroids(),
            }
            return pipeline

        elif args.mode == 'debug':
            sink_keypoints = Log_Streamer_Sink
            sink_video = Display_Cam_Sink
        elif args.mode == 'td':
            sink_keypoints = OSC_Sink_Keypoint
            sink_video = Virtual_Cam_Sink

        pipeline = {
            'source_video':Web_Cam_Source(),
            'processor':Hand_Keypoint_Extractor(),
            'sink_keypoints':sink_keypoints(),
            'sink_video':sink_video(),
        }

        return pipeline

    def connect(self):
        # for node in self.pipeline.values():
        #     node.connect_full()
        # return

        for node in ['source_video','processor','sink_keypoints']:
            self.pipeline[node].connect_full()

        if self.args.mode == 'td':
            # configure virtual cam w/ webcam's dimensions/fps
            attributes = self.pipeline['source_video'].get_attributes()
            self.pipeline['sink_video'].connect(attributes)
        else:
            self.pipeline['sink_video'].connect_full()

    def close(self):
        for node in self.pipeline.values():
            node.close_full()
        cv2.destroyAllWindows()

    def stream(self):
        
        self.connect_full()

        # while self.cap.isOpened():
        while self.running:
            try:
                self.process_frame()
            except KeyboardInterrupt:
                self.log(f'Disrupting stream',msg_type=MsgType.ACTING)
                self.terminate()
            except Exception as e:
                self.log(f'Failed to process frame: {e} | {traceback.format_exc()}',msg_type=MsgType.ERROR)
                self.terminate()

        self.close_full()

    def terminate(self):
        self.log('Terminating',msg_type=MsgType.ACTING)
        self.running = False

    def process_frame(self):

        # 1. produce video stream
        frame, terminate = self.pipeline['source_video'].produce()
        if terminate:
            return self.terminate()

        # 2. extract keypoints from video stream
        frame,result = self.pipeline['processor'].process(frame)

        # 3. consume keypoints
        # self.pipeline['sink_keypoints'].consume(result)

        # 4. consume video
        terminate = self.pipeline['sink_video'].consume(frame,result)
        if terminate:
            self.terminate()

        time.sleep(.01)

if __name__=='__main__':
    import os
    os.system('cls')
    
    Hand_Sensor().stream()