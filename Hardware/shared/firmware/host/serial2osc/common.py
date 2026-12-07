from enum import Enum, unique
import os

# The @unique decorator ensures no duplicate values in the enum
@unique
class LogLevel(Enum):
    """
    A readable Enum mapping for standard logging levels.
    Levels are ordered by severity (lower value is less severe).
    """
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

class Loggable:
    def __init__(self,label=None,config_level=LogLevel.LOGISTIC) -> None:
        self.label=label
        self.config_level=config_level

        self.color_map = {
            'RED': "\033[31m",
            'GREEN': "\033[32m",
            'YELLOW': "\033[33m",
            'BLUE': "\033[34m",
            'MAGENTA': "\033[35m",
            'CYAN': "\033[36m",
            'RESET': "\033[0m",  # reset to default
        }
        
        self.log(f'Launching with log level: {self.config_level.value}',log_level=LogLevel.LOGISTIC)

    def log(self,msg,log_level=LogLevel.VERBOSE,msg_type=MsgType.INFO):
        # Format: \033[<style>;<fg>;<bg>m

        # statement is not below config log level threshold -> ignore
        if not self.config_level.passthrough(log_level):
            return
        
        color = self.color_map[msg_type.value]
        rst = self.color_map['RESET']

        label = self.label if self.label else self.__class__.__name__

        print(f"{color}[{label}] {msg}{rst}")

from abc import abstractmethod
import threading

class Node(Loggable):
    def __init__(self,
                 label=None,
                 config_level=LogLevel.LOGISTIC
                ) -> None:
        super().__init__(label=label,
                         config_level=config_level)

        self.running = True

    @abstractmethod
    def connect(self):
        return True

    @abstractmethod
    def act(self):
        pass

    def close(self):
        self.log('Closing',log_level=LogLevel.LOGISTIC)
        self.running = False

    def stream(self):
        try:
            while self.running:
                # self.log(f'running:{self.running}',log_level=LogLevel.VERBOSE)
                self.act()
        except KeyboardInterrupt:
            self.log('Keyboard Interrupt',log_level=LogLevel.LOGISTIC)
            self.running = False
        finally:
            self.log('Exiting main loop',log_level=LogLevel.LOGISTIC)
            self.close()
    
    # connect -> stream
    def launch(self):
        
        if self.connect():
            self.stream()
        else:
            self.log('Failed to connect (self.connect() returned False)',
                     log_level=LogLevel.LOGISTIC,
                     msg_type=MsgType.ERROR)
        
    def thread(self):
        self.thread = threading.Thread(target=self.launch, daemon=True)
        self.thread.start()

    def terminate(self):
        self.running = False

def configureZMQClient(client_class: Node, config_level_index=0):

    # clear console
    os.system('clear')
    # os.system('cls')

    # print(config_level_index)
    config_level = list(LogLevel)[config_level_index]

    if config_level_index == 0:

        import sys
        args = sys.argv
        if len(args) == 2:
            try:
                config_level_index = int(args[1])
                config_level = list(LogLevel)[config_level_index]

            except Exception as e:
                print(f'Usage: python *.py <int:0-3> | {e}')
                return

    instance = client_class(config_level=config_level)
    return instance