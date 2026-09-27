from windows.base import Window_Base

ROUTES = {
    'main':[
        'connect',
        # 'connect_ignore_sensors',
        'connect_ignore_medipipe',
        'disconnect',
    ],
    'monitors':[
        'processes',
        'sensors',
        'optimizers',
        'hardware'
    ],
    'audio_decompositor':[
        'decomposite_audio',
        'load_song',
    ]
}

class Window_Hub(Window_Base):
    def __init__(self,router):
        super().__init__(router,title='Embra Nexa')
            
    def hydrate(self):

        self.generate_route_panel(self.horizontal)
        self.generate_feedback_panel(self.horizontal)
        self.generate_exit_button(hub=True)

    @staticmethod
    def decode_label(label):
        return label.replace('_',' ').title()

    def generate_route_panel(self,stack):
        route_panel = Window_Base.generate_panel(stack,bordered=False)

        self.generate_main_command_panel(route_panel)
        
        for route,commands in ROUTES.items():
            if route == 'main':
                continue
            self.generate_command_panel(stack=route_panel,
                                        route=route,
                                        commands=commands)
            
    def generate_main_command_panel(self,stack):
        command_panel = Window_Base.generate_panel(stack)

        route = 'main'

        Window_Base.generate_label(
            stack=command_panel,
            text=Window_Hub.decode_label(route)
        )
        
        connect_panel = Window_Base.generate_panel(command_panel,
                                                #    vertical=False,
                                                   layout='horizontal',
                                                   bordered=False)

        self.generate_button(stack=connect_panel,
                             text='Connect',
                             callback=self.map_cmd(route,'connect'))

        # self.generate_button(stack=connect_panel,
        #                      text='Connect \n(Ignore Sensors)',
        #                      callback=self.map_cmd(route,'connect_ignore_sensors'),
        #                      width=130,
        #                      font_size=5)

        self.generate_button(stack=connect_panel,
                             text='Connect \n(No Webcam)',
                             callback=self.map_cmd(route,'connect_no_webcam'),
                             width=130,
                             font_size=5)

        self.generate_button(stack=command_panel,
                             text='Disconnect',
                             callback=self.map_cmd(route,'disconnect'))

    def generate_command_panel(self,stack,route,commands):
        command_panel = Window_Base.generate_panel(stack)

        Window_Base.generate_label(
            stack=command_panel,
            text=Window_Hub.decode_label(route)
        )

        for cmd in commands:
            Window_Base.generate_button(stack=command_panel,
                                        text=Window_Hub.decode_label(cmd),
                                        callback=self.map_cmd(route,cmd))

        command_panel.addStretch()  # Pushes content to the top

    def map_cmd(self,route,cmd):

        if route == 'monitors':
            page_name = f'monitor_{cmd}'
            return lambda: self.router.route2window(page_name)
        elif route == 'audio_decompositor':
            return lambda: self.router.route2window(cmd)

        if cmd in ['connect','disconnect']:
            return lambda: self.run_py_operator(cmd)
        
        elif cmd == 'connect_ignore_sensors':
            args = ['--ignore-devices']
            return lambda: self.run_py_operator('connect',args)
        
        elif cmd == 'connect_no_webcam':
            args = ['--no-webcam']
            return lambda: self.run_py_operator('connect',args)
        
        else:
            return lambda: print(f'NOT IMPLEMENTED: {cmd}')