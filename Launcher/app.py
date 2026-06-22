from PySide6.QtWidgets import QApplication, QMainWindow, QStackedWidget
from PySide6.QtGui import QGuiApplication

from windows import *

class Router(QMainWindow):
    def __init__(self,app):
        super().__init__()

        self.app = app

        self.windows = {
            'hub':Window_Hub,
            'monitor_processes':Window_Monitor_Processes,
            'monitor_sensors':Window_Monitor_Sensors,
            'monitor_optimizers':Window_Monitor_Optimizers,
            'monitor_hardware':Window_Monitor_Hardware,
            'decomposite_audio':Window_Decomposite_Audio,
            'load_song':Window_Load_Song,
        }
        
        self.load_stylesheet()
        self.configure()
        self.stack_windows()
        self.show()
        self.position_gui()

    def position_gui(self,monitor_index=0):
        screen = QGuiApplication.screens()[monitor_index]
        geo = screen.geometry()

        x = geo.x() + (geo.width() - self.width()) // 2
        y = geo.y() + (geo.height() - self.height()) // 2 - 200

        self.move(x, y)

    def load_stylesheet(self):

        # Set cyberpunk palette
        # Load stylesheet from external file
        try:
            with open('assets/stylesheet.css', 'r') as f:
                self.setStyleSheet(f.read())
        except Exception as e:
            print(f'Failed to load stylesheet: {e}')

    def configure(self):
        self.setWindowTitle('Embra Nexa')
        self.setGeometry(100, 100, 1000, 220)

        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)
        
    def stack_windows(self):
        self.window_instances = []
        for name, window_cls in self.windows.items():
            window_instance = window_cls(self)
            self.window_instances.append(window_instance)
            self.add_window_to_stack(window_instance)
        # Connect signal after all windows are added
        self.stack.currentChanged.connect(self.on_window_changed)

    def on_window_changed(self, index):
        # Deactivate all, then activate the current one
        for i, window in enumerate(self.window_instances):
            if hasattr(window, 'on_deactivated'):
                window.on_deactivated()
        current_window = self.window_instances[index]
        if hasattr(current_window, 'on_activated'):
            current_window.on_activated()

    def route2window(self,window):
        window_index = list(self.windows.keys()).index(window)
        self.stack.setCurrentIndex(window_index)

    def add_window_to_stack(self,window):
        self.stack.addWidget(window.page)

    def close(self):
        self.app.close()

class App:
    def __init__(self,args):
        self.app = App.spawn_app(args)
        self.router = Router(self)

    @staticmethod
    def spawn_app(args):
        app = QApplication(args)
        app.setApplicationName('EmbraNexa')
        app.setApplicationDisplayName('Embra Nexa')
        app.setDesktopFileName('EmbraNexa')  # IMPORTANT for GNOME matching
        return app

    def connect(self):
        self.app.exec()

    def close(self):
        self.app.quit()