from PySide6.QtCore import Qt, QProcess
from PySide6.QtWidgets import QLabel, QVBoxLayout, QGridLayout, QHBoxLayout, QWidget, QSizePolicy, QPushButton, QTextEdit
from PySide6.QtGui import QFont

from abc import abstractmethod
from pathlib import Path

from utils.loggable import symbol2hex


OPERATORS_DIR = Path('operators')
ARG_DELIMETER = '*'

class Window_Base:
    def __init__(self,router,title) -> None:
        self.router = router
        
        self.page = QWidget()
        self.layout = QVBoxLayout()

        self.generate_label(self.layout,title)

        self.horizontal = QHBoxLayout()
        self.layout.addLayout(self.horizontal)

        self.feedback_container = self.generate_feedback_container()
        self.process = None

        self.hydrate()
        
        self.page.setLayout(self.layout)

    def on_activated(self):
        pass

    def on_deactivated(self):
        pass

    @abstractmethod
    def hydrate(self):
        pass
    
    # ======= [ UI ] =======
    
    @staticmethod
    def generate_label(stack,text,alignment='center',font_size=10):
        label = QLabel(text)

        if alignment=='center':
            label.setAlignment(Qt.AlignTop | Qt.AlignCenter)

        # Set font size
        font = QFont()
        font.setPointSize(font_size)  # Set the desired font size (e.g., 18)
        label.setFont(font)

        stack.addWidget(label)
        return label

    @staticmethod
    def generate_button(stack,text,callback,width=None,font_size=None):
        btn = QPushButton(text)
        btn.clicked.connect(callback)

        if width:
            btn.setFixedWidth(width)

        if font_size:
            font = QFont()
            font.setPointSize(font_size)  # Set font size to 16 points
            btn.setFont(font)

        stack.addWidget(btn)
        return btn
    
    def generate_exit_button(self,hub=False):

        text = 'Exit' if hub else 'Back'
        if hub:
            callback = lambda: self.router.close()
        else:
            callback = lambda: self.router.route2window('hub')

        Window_Base.generate_button(
            stack=self.layout,
            text=text,
            callback=callback
        )
    
    @staticmethod
    def generate_panel(stack,layout='vertical',bordered=True,grid_coords=None):
        panel_widget = QWidget()

        if layout == 'vertical':
            panel_layout = QVBoxLayout(panel_widget)
        elif layout == 'horizontal':
            panel_layout = QHBoxLayout(panel_widget)
        elif layout == 'grid':
            panel_layout = QGridLayout(panel_widget)
        else:
            raise Exception('wrong layout type specified')

        if bordered:
            panel_layout.setContentsMargins(12, 12, 12, 12)
            panel_layout.setSpacing(8)

            panel_widget.setObjectName('panel')
        else:
            panel_layout.setContentsMargins(0,0,0,0)
            panel_layout.setSpacing(4)

        if not grid_coords:
            stack.addWidget(panel_widget)
        else:
            row, col = grid_coords
            stack.addWidget(panel_widget, row, col)

        return panel_layout

    # ======= [ FEEDBACK PROCESSING ] =======
    
    @staticmethod
    def generate_feedback_container():
        feedback_container = QTextEdit()
        feedback_container.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        feedback_container.setMinimumWidth(200)  
        feedback_container.setReadOnly(True)  # Prevent editing, but allow selection/copy

        feedback_container.setObjectName('shell')

        return feedback_container
    
    def generate_feedback_panel(self,stack):
        panel_layout = Window_Base.generate_panel(stack)

        Window_Base.generate_label(
            stack=panel_layout,
            text='Log Stream'
        )
        panel_layout.addWidget(self.feedback_container)
        Window_Base.generate_button(
            stack=panel_layout,
            text='Clear Log',
            callback=self.flush_feedback_container
        )

    @staticmethod
    def colorize_log_line(line):
        line = line.split(ARG_DELIMETER)
        args = line[:-1]
        msg = line[-1]
        if len(args):
            symbol = args[0].upper()
        else:
            symbol = 'I'
        color = symbol2hex(symbol)
        return f'<span style="color:{color};">{msg}</span>'

    def stream_feedback(self,line,shell_target=None):
        html_line = Window_Base.colorize_log_line(line)

        if not shell_target:
            shell_target = self.feedback_container

        shell_target.append(html_line)

    def flush_feedback_container(self,shell_target=None):

        if not shell_target:
            shell_target = self.feedback_container

        shell_target.setText('')
    
    # ======= [ SUBPROCESS ] =======

    def run_py_operator(self,operator,
                        args=[],
                        callback_logs=None,
                        callback_finished=None):
        
        operator_path = f'{OPERATORS_DIR.as_posix()}.{operator}'
        
        cmd = ['-m', operator_path] + args
        self.run_cmd(cmd,
                     callback_logs=callback_logs,
                     callback_finished=callback_finished)

    def run_py_script(self,operator,
                        args=[],
                        operator_dir=Path(),
                        callback_logs=None,
                        callback_finished=None):
        
        operator_dir = operator_dir.as_posix()

        operator_path = f'{operator_dir}/{operator}'
        
        cmd = [operator_path] + args
        self.run_cmd(cmd,
                     operator_dir=operator_dir,
                     callback_logs=callback_logs,
                     callback_finished=callback_finished)

    def run_cmd(self, cmd,
                operator_dir='',
                callback_logs=None,
                callback_finished=None):
        
        callback_logs = callback_logs or self.stream_feedback
        callback_finished = callback_finished or self.callback_finished

        # If a process is already running, terminate it
        if hasattr(self, 'process') and self.process is not None:
            self.process.kill()
            self.process = None

        self.process = QProcess(self.page)

        # self.process.setProgram('python')
        # self.process.setArguments([cmd])

        import sys
        self.process.setProgram(sys.executable)

        cmd = ['-u'] + cmd
        self.process.setArguments(cmd) # un-buffered -> log stream timed correctly

        self.process.setWorkingDirectory(operator_dir)
        self.process.setProcessChannelMode(QProcess.MergedChannels)  # Merge stdout and stderr

        def callback_logs_wrapper():
            data = self.process.readAllStandardOutput().data().decode()
            for line in data.splitlines():
                callback_logs(line)

        # Connect signals
        self.process.readyReadStandardOutput.connect(callback_logs_wrapper)
        self.process.readyReadStandardError.connect(callback_logs_wrapper)
        self.process.finished.connect(callback_finished)

        self.stream_feedback(f'Running Process: {cmd}')
        self.process.start()

    def callback_finished(self):
        data = 'Process Finished'
        self.stream_feedback(data)
        self.stream_feedback('')