from utils.loggable import *

from abc import ABC, abstractmethod

class Processor(Loggable):
    def __init__(self,assets_repo,surrogate):
        super().__init__()
        self.assets_repo = assets_repo
        self.surrogate = surrogate

    @abstractmethod
    def process_batch(self):
        self.log('FUNCTION NOT IMPLEMENTED',Msg.ERROR)