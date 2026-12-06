from common import Loggable,LogLevel,MsgType

from pythonosc import udp_client
class Sink_OSC(Loggable):
    def __init__(self,
                host='127.0.0.1',
                port=8002,
                config_level=LogLevel.LOGISTIC):
        super().__init__(config_level=config_level)
    
        # OSC UDP socket
        self.host = host
        self.port = port
    
    def connect(self):
        try:
            self.client = udp_client.SimpleUDPClient(self.host, self.port)
            self.log(f'Connected UDP/OSC socket at port {self.port}',
                msg_type=MsgType.SUCCESS,
                log_level=LogLevel.DEBUG)
            return True

        except Exception as e:
            self.log(f'Failed to connect UDP/OSC socket| {e}',
                msg_type=MsgType.ERROR,
                log_level=LogLevel.DEBUG)
            return False

    def send_packet(self,address,params):
        self.client.send_message(address,float(params)) # if type==str, TD CHOP won't receive
        self.log(f'{address} {params}',
            msg_type=MsgType.SENDING)

    def send(self,payload):
        self.log(payload,msg_type=MsgType.SENDING)

        for address,params in payload.items():
            self.send_packet(address,params)

if __name__ == '__main__':
    s = Sink_OSC(config_level=LogLevel.VERBOSE)
    s.connect()
    s.send_packet('/test/1',3)