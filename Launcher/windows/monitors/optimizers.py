from windows.monitors.base import Window_Monitor

OPTIMIZERS = ['CPU Governor','Audio Buffer Size','Resource Allocation Limit']

class Window_Monitor_Optimizers(Window_Monitor):
    def __init__(self,router):
        super().__init__(router,
                         target_type='optimizers',
                         targets=OPTIMIZERS)
