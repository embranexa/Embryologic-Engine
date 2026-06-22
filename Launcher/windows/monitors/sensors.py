from windows.monitors.base import Window_Monitor

SENSORS = ['Webcam','Serial']

class Window_Monitor_Sensors(Window_Monitor):
    def __init__(self,router):
        super().__init__(router,
                         target_type='sensors',
                         targets=SENSORS)
