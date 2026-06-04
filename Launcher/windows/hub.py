from PySide6.QtWidgets import QLabel, QVBoxLayout, QHBoxLayout
from windows.base import Window_Base,OPERATORS_DIR

COMMANDS = [
    'connect',
    'connect_no_sensors',
    'disconnect',
    'monitor_processes',
    'monitor_sensors',
    'decomposite_audio',
    'load_song',
    # 'clear_log',
    # 'exit',
]

class Window_Hub(Window_Base):
    def __init__(self,router):
        super().__init__(router,title='Embra Nexa')
            
    def hydrate(self):

        horizontal = QHBoxLayout()
        self.layout.addLayout(horizontal)
        
        self.generate_command_panel(horizontal)
        self.generate_feedback_panel(horizontal)
        self.generate_exit_button(hub=True)

    def generate_command_panel(self,stack):
        command_panel = Window_Base.generate_panel(stack)

        Window_Base.generate_label(
            stack=command_panel,
            text='Commands'
        )

        for cmd in COMMANDS:
            btn = Window_Base.generate_button(stack=command_panel,
                                              text=cmd.replace('_',' ').title(),
                                            callback=self.map_cmd(cmd))

        command_panel.addStretch()  # Pushes content to the top

    def map_cmd(self,cmd):

        if cmd in ['connect','disconnect']:
            operator_path = f'{cmd}'
            return lambda: self.run_py_operator(operator_path)
        
        elif cmd == 'connect_no_sensors':
            operator_path = f'connect'
            args = ['--ignore-devices']
            return lambda: self.run_py_operator(operator_path,args)

        elif cmd in ['monitor_processes','monitor_sensors','decomposite_audio','load_song']:
            return lambda: self.router.route2window(cmd)
        
        elif cmd == 'clear_log':
            return self.flush_feedback_container
        
        elif cmd == 'exit':
            return lambda: self.router.close()
        
        else:
            return lambda: print(f'NOT IMPLEMENTED: {cmd}')