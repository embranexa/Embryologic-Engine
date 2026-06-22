from windows.monitors.base import Window_Monitor
from windows.base import Window_Base

import json
HARDWARE = json.load(open('windows/monitors/hardware.json','r'))

class Window_Monitor_Hardware(Window_Monitor):
    def __init__(self,router):
        
        self.metrics = HARDWARE
        for component,metrics in HARDWARE.items():
            for metric in metrics.keys():
                self.metrics[component][metric]['value'] = -2

        super().__init__(router,
                         target_type='hardware',
                         targets=HARDWARE.keys(),
                         poller_interval=1000
        )
        
    def hydrate(self):
        super().hydrate()

        self.refresh_metric_display()

    def generate_status_indicator_panel(self,stack):

        indicator_panel = Window_Base.generate_panel(stack,layout='grid')

        self.process_indicators = {}
        for idx, process in enumerate(self.processes):
            row = idx // 3
            col = idx % 3
            grid_coords = (row,col)
            metrics_shell = self.generate_status_indicator(stack=indicator_panel,
                                                                     process_name=process,
                                                                     grid_coords=grid_coords)
            self.process_indicators[process] = metrics_shell
            
    def generate_status_indicator(self,stack,process_name,grid_coords):
        
        container = Window_Base.generate_panel(stack,grid_coords=grid_coords)
        
        Window_Base.generate_label(container,process_name)

        metrics_shell = Window_Base.generate_feedback_container()
        container.addWidget(metrics_shell)

        return metrics_shell
    
    def update_metric(self, component, metric, value):

        self.metrics[component][metric]['value'] = value

    @staticmethod
    def get_signal_code(attributes):
        good_range = attributes['good_range']
        medium_range = attributes['medium_range']
        value = attributes['value']

        if value < 0:
            return 'D'
        elif value > good_range[0] and value < good_range[1]:
            return 'S'
        elif value > medium_range[0] and value < medium_range[1]:
            return 'W'
        else:
            return 'E'

    def refresh_metric_display(self):

        for component in self.metrics.keys():

            metrics_shell = self.process_indicators[component]
            
            self.flush_feedback_container(shell_target=metrics_shell)

            for metric,attributes in self.metrics[component].items():

                signal_code = Window_Monitor_Hardware.get_signal_code(attributes)

                value = attributes['value']
                unit = attributes['unit'] if signal_code != 'D' else ''

                line = f'{signal_code}*{metric.title()}: {value} {unit}'

                self.stream_feedback(
                line=line,
                shell_target=metrics_shell
            )

    def monitor_process_indicators(self):

        def callback_logs(line):
            try:
                # print(line)
                component,metric,value = line.split('|')
            except:
                print(f'Window_Monitor.monitor_process_indicators(): Failed to parse line: {line}')
                return
            
            value = float(value)
            self.update_metric(component,metric,value)
            
        self.run_py_operator(f'monitors.{self.target_type}',
                     callback_logs=callback_logs,
                     callback_finished=None)
        
        self.refresh_metric_display()