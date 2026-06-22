from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QLabel
from windows.base import Window_Base

STATUS2COLOR = {
    'DEFAULT':'#808080',
    'OFFLINE':'#ff3860',
    'ONLINE':'#39ff14'
}

class Window_Monitor(Window_Base):
    def __init__(self,router,target_type,targets,poller_interval=500):
        self.target_type = target_type
        self.processes = targets
        self.poller_interval = poller_interval

        title = f'Monitor {self.target_type}'.title()
        super().__init__(router,title)

    # ======= [ UI ] =======

    def hydrate(self):

        self.generate_status_indicator_panel(self.horizontal)
        self.generate_exit_button()

        self.spawn_poller()

    def update_status(self,process,status):
        status_indicator = self.process_indicators[process]
        color_hex = STATUS2COLOR[status]
        Window_Monitor.change_color(status_indicator,color_hex)

    @staticmethod
    def change_color(widget,color_hex):
        style_sheet = f'background-color: {color_hex}; border-radius: 12px; border: 2px solid #222;'
        widget.setStyleSheet(style_sheet)

    def generate_status_indicator_panel(self,stack):

        indicator_panel = Window_Base.generate_panel(stack,layout='horizontal')

        self.process_indicators = {
            process:self.generate_status_indicator(stack=indicator_panel,process_name=process)
            for process in self.processes
        }
            
    def generate_status_indicator(self,stack,process_name,size=100):
        
        container = Window_Base.generate_panel(stack)
        
        Window_Base.generate_label(container,process_name)

        box = QLabel()
        box.setFixedSize(size, size)
        Window_Monitor.change_color(box, STATUS2COLOR['DEFAULT'])
        container.addWidget(box, alignment=Qt.AlignCenter)

        container.addStretch()
        
        return box
    
    # ======= [ MONITOR SUBPROCESS ] =======

    def spawn_poller(self):
        self.poll_timer = QTimer(self.page)
        self.poll_timer.setInterval(self.poller_interval)
        self.poll_timer.timeout.connect(self.monitor_process_indicators)
        
    def on_activated(self):
        self.poll_timer.start()

    def on_deactivated(self):
        self.poll_timer.stop()

    def monitor_process_indicators(self):

        def callback_logs(line):
            # print(line)
            try:
                process,status = line.split('|')
                status = 'ONLINE' if int(status) else 'OFFLINE'
                self.update_status(process,status)
            except:
                print(f'Window_Monitor.monitor_process_indicators(): Failed to parse line: {line}')
            
        self.run_py_operator(f'monitors.{self.target_type}',
                     callback_logs=callback_logs,
                     callback_finished=None)