from common import Loggable,LogLevel,MsgType

import serial
import time, random
class Source_Serial(Loggable):
    def __init__(self,
                 port='/dev/ttyUSB0',
                 baud=115200,
                 timeout=.1,
                 config_level=LogLevel.LOGISTIC):
        
        super().__init__(config_level=config_level)

        self.port = port
        self.baud = baud
        self.timeout = timeout

    def connect(self):
        try:
            self.ser = serial.Serial(
                self.port,
                self.baud,
                timeout=self.timeout
            )
            self.log(f'Connected to {self.port} at {self.baud} baud',
                msg_type=MsgType.SUCCESS,
                log_level=LogLevel.DEBUG)
            return True

        except Exception as e:
            self.log(f'Failed to connect to {self.port} | {e}',
                msg_type=MsgType.ERROR,
                log_level=LogLevel.DEBUG)
            return False
        
    def receive(self):
        raw = self.ser.readline()

        # print(repr(raw))

        if not raw:
            return None

        payload = raw.decode(errors='ignore').strip()

        if not payload:
            return None

        try:
            return self.parse(payload)
        except Exception as e:
            self.log(f'Failed to parse: {payload} | {e}',msg_type=MsgType.ERROR)
            raise Exception(e)
    
    # placeholder
    def parse(self, payload_raw):
        DELIMITER = ','
        # DELIMITER = '|'
        values = payload_raw.split(DELIMITER)
        payload = {
            '/heel':values[0],
            '/toe':values[1]
        }
        return payload
