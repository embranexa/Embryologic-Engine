from enum import Enum, unique

# The @unique decorator ensures no duplicate values in the enum
@unique
class LogLevel(Enum):
    LOGISTIC = 0
    DEBUG = 1
    INTERPRETED = 2
    VERBOSE = 3

    def passthrough(self,config_level):
        return self.value >= config_level.value
    
@unique
class MsgType(Enum):
    INFO = 'RESET'
    ERROR = 'RED'
    SUCCESS = 'GREEN'
    SENDING = 'BLUE'
    RECEIVING = 'YELLOW'
    ACTING = 'CYAN'
    MAGENTA = 'MAGENTA'

COLOR_MAP = {
    'RED': '\033[31m',
    'GREEN': '\033[32m',
    'YELLOW': '\033[33m',
    'BLUE': '\033[34m',
    'MAGENTA': '\033[35m',
    'CYAN': '\033[36m',
    'RESET': '\033[0m',  # reset to default
}

class Loggable:
    def __init__(self,config_level=LogLevel.VERBOSE) -> None:
        self.config_level=config_level

        self.log(f'Launching with log level: {self.config_level.value}',log_level=LogLevel.LOGISTIC)

    def log(self,msg,log_level=LogLevel.VERBOSE,msg_type=MsgType.INFO):
        # Format: \033[<style>;<fg>;<bg>m

        # statement is not below config log level threshold -> ignore
        if not self.config_level.passthrough(log_level):
            return
        
        color = COLOR_MAP[msg_type.value]
        rst = COLOR_MAP['RESET']

        label = self.__class__.__name__

        print(f'{color}[{label}] {msg}{rst}')