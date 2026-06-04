from windows.monitor import Window_Monitor

SENSORS = ['Webcam','Serial']

class Window_Monitor_Sensors(Window_Monitor):
    def __init__(self,router):
        super().__init__(router,
                         title='Monitor Sensors',
                         processes=SENSORS,
                         operator='monitor_sensors')
