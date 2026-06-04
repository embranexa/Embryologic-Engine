from enum import Enum, unique

@unique
class Msg(Enum):
    INFO = 'RESET'
    ERROR = 'RED'
    SUCCESS = 'GREEN'
    ANALYTICS = 'BLUE'
    ACTING = 'CYAN'
    CACHE_ANALYTICS = 'MAGENTA'
    WARNING = 'YELLOW'

COLOR2TERMINAL = {
    'RED': '\033[31m',
    'GREEN': '\033[32m',
    'YELLOW': '\033[33m',
    'BLUE': '\033[34m',
    'MAGENTA': '\033[35m',
    'CYAN': '\033[36m',
    'RESET': '\033[0m',  # reset to default
}

TYPE2SYMBOL = {
    'SUCCESS':'S',
    'ACTING':'A',
    'WARNING':'W',
    'ERROR':'E',
    'INFO':'I',
    'METRICS':'M',
    'ANALYTICS':'M',
    'CACHE_ANALYTICS':'P'
}

import psutil
import os

def is_run_plugin():
    parent = psutil.Process(os.getppid())
    return 'launcher' in parent.name().lower() or 'python' in parent.name().lower()

class Loggable:
    def __init__(self) -> None:
        self.state = 'PLUGIN' if is_run_plugin() else 'STANDALONE'

    def log(self,msg,msg_type=Msg.INFO):
        if self.state == 'STANDALONE':
            self.log_standalone(msg,msg_type)
        else:
            self.log_plugin(msg,msg_type)

    def log_standalone(self,msg,msg_type=Msg.INFO):
        # Format: \033[<style>;<fg>;<bg>m

        label = self.__class__.__name__
        
        color = COLOR2TERMINAL[msg_type.value]
        rst = COLOR2TERMINAL['RESET']

        print(f'{color}[{label}] {msg}{rst}')

    def log_plugin(self,msg,msg_type=Msg.INFO):

        label = self.__class__.__name__

        symbol = TYPE2SYMBOL[msg_type.name]

        print(f'{symbol}*[{label}] {msg}')