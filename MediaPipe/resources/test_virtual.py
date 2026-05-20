import pyvirtualcam
import numpy as np

DEVICE_INDEX = 2
# DEVICE_INDEX = 0

DEVICE_NAME = f'/dev/video{DEVICE_INDEX}'

with pyvirtualcam.Camera(device=DEVICE_NAME, width=640, height=480, fps=30) as cam:
    while True:
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        frame[:] = (0, 255, 0)  # green
        cam.send(frame)
        cam.sleep_until_next_frame()