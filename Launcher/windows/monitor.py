from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QLabel, QHBoxLayout, QVBoxLayout, QSizePolicy, QWidget
from windows.base import Window_Base,OPERATORS_DIR

STATUS2COLOR = {
    'DEFAULT':'#808080',
    'OFFLINE':'#ff3860',
    'ONLINE':'#39ff14'
}

class Window_Monitor(Window_Base):
    def __init__(self,router,title,processes,operator):
        self.processes = processes
        self.operator = operator
        super().__init__(router,title)

    def hydrate(self):

        horizontal = QHBoxLayout()
        self.layout.addLayout(horizontal)
        
        self.generate_status_indicator_stack(horizontal)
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

    def generate_status_indicator_stack(self,stack,size=100):

        self.process_indicators = {}
        for process in self.processes:
            container_widget, status_indicator = self.generate_status_indicator(process, size)
            self.process_indicators[process] = status_indicator
            stack.addWidget(container_widget)
            
    def generate_status_indicator(self,process_name,size=100):
        # Create a QWidget container for border
        container_widget = QWidget()
        container_widget.setStyleSheet(
            "QWidget {"
            "  border: 3px solid #00fff7;"
            "  border-radius: 16px;"
            "  background-color: #181828;"
            "  padding: 12px;"
            "}"
        )
        container_widget.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

        container = QVBoxLayout()
        container.setContentsMargins(0, 0, 0, 0)
        container.setSpacing(8)

        label = QLabel(process_name)
        label.setAlignment(Qt.AlignTop | Qt.AlignCenter)
        label.setStyleSheet("color: #39ff14; font-size: 18px; font-weight: bold;")
        container.addWidget(label)

        status_indicator = QLabel()
        status_indicator.setFixedSize(size, size)
        Window_Monitor.change_color(status_indicator, STATUS2COLOR['DEFAULT'])
        status_indicator.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        status_indicator.setAlignment(Qt.AlignCenter)
        container.addWidget(status_indicator)

        container_widget.setLayout(container)

        return container_widget, status_indicator
    
    def spawn_poller(self):
        self.poll_timer = QTimer(self.page)
        self.poll_timer.setInterval(500)
        self.poll_timer.timeout.connect(self.monitor_process_indicators)
        
    def on_activated(self):
        self.poll_timer.start()

    def on_deactivated(self):
        self.poll_timer.stop()

    def monitor_process_indicators(self):

        def callback_logs(line):
            try:
                process,status = line.split('|')
                status = 'ONLINE' if int(status) else 'OFFLINE'
                self.update_status(process,status)
            except:
                print(f'Window_Monitor.monitor_process_indicators(): Failed to parse line: {line}')
            
        self.run_py_operator(self.operator,
                     callback_logs=callback_logs,
                     callback_finished=None)