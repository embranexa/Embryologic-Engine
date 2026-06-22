from windows.monitors.base import Window_Monitor

PROCESSES = ['MediaPipe','Reaper','TouchDesigner','TidalCycles']

class Window_Monitor_Processes(Window_Monitor):
    def __init__(self,router):
        super().__init__(router,
                         target_type='processes',
                         targets=PROCESSES)
