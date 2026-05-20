from enum import Enum, unique

@unique
class Msg(Enum):
    INFO = 'RESET'
    ERROR = 'RED'
    SUCCESS = 'GREEN'
    ANALYTICS = 'BLUE'
    # RECEIVING = 'YELLOW'
    ACTING = 'CYAN'
    # ANALYTICS = 'MAGENTA'

class Loggable:
    def __init__(self) -> None:

        self.color_map = {
            'RED': "\033[31m",
            'GREEN': "\033[32m",
            'YELLOW': "\033[33m",
            'BLUE': "\033[34m",
            'MAGENTA': "\033[35m",
            'CYAN': "\033[36m",
            'RESET': "\033[0m",  # reset to default
        }

        # self.log('Launching')

    def log(self,msg,msg_type=Msg.INFO):
        # Format: \033[<style>;<fg>;<bg>m
        
        color = self.color_map[msg_type.value]
        rst = self.color_map['RESET']

        label = self.__class__.__name__

        print(f"{color}[{label}] {msg}{rst}")