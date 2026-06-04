from windows.monitor import Window_Monitor

PROCESSES = ['MediaPipe','Reaper','TouchDesigner']

class Window_Monitor_Processes(Window_Monitor):
    def __init__(self,router):
        super().__init__(router,
                         title='Monitor Processes',
                         processes=PROCESSES,
                         operator='monitor_processes')
