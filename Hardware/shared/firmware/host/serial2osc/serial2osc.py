from common import Node,LogLevel,MsgType,configureZMQClient
# from common import *

from source_serial import Source_Serial
from sink_osc import Sink_OSC

class Serial2OSC(Node):
    def __init__(self,
                 config_level=LogLevel.LOGISTIC):
        
        super().__init__(config_level=config_level)

        self.source = Source_Serial(config_level=config_level)
        self.sink = Sink_OSC(config_level=config_level)

    def connect(self):
        if self.source.connect() and self.sink.connect():
            return True
        else:
            self.log(f'Aborting',
                     msg_type=MsgType.ERROR,
                     log_level=LogLevel.DEBUG)
            return False
        
    def act(self):
        payload = self.source.receive()
        if payload:
            
            # try:
            self.sink.send(payload)
            # except Exception as e:
                # self.log(f'Failed to send: {payload} | {e}',msg_type=MsgType.ERROR)
                # raise Exception(e)
        
if __name__ == '__main__':
    configureZMQClient(Serial2OSC).launch()