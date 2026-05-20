import functools, time
from utils.loggable import Msg

from enum import Enum, unique

@unique
class State(Enum):
    ERROR = 0
    SUCCESS = 1

    @property
    def ok(self):
        return self is State.SUCCESS

def timer(func):
    """Print the runtime of the decorated function"""
    @functools.wraps(func)
    def wrapper_timer(*args, **kwargs):
        self = args[0]

        start_time = time.perf_counter()    # 1. Start timer
        value = func(*args, **kwargs)       # 2. Execute function
        end_time = time.perf_counter()      # 3. Stop timer
        run_time = end_time - start_time    # 4. Calculate duration

        songs_path = self.assets_repo / '1_songs.txt'
        if songs_path.is_file():
            assets = list(open(songs_path, 'r'))
            run_time_per = run_time / len(assets)
            self.log(f'Finished {func.__name__!r} in {run_time:.2f}s ({run_time_per:.2f}s/song)',Msg.ANALYTICS)
        else:
            self.log(f'1_songs.txt DNE',Msg.ERROR)

        
        return run_time
    return wrapper_timer

import traceback
def catch_errors(func):
    @functools.wraps(func)
    def wrapper_catch_errors(*args, **kwargs):
        self = args[0]

        try:    
            func(*args, **kwargs)
            self.log(f'Complete',Msg.SUCCESS)
            return State.SUCCESS
        except Exception as e:
            # self.log(f'Failed: {e}',Msg.ERROR)
# 
            stack_trace = traceback.format_exc()
            self.log(f'Failed: {stack_trace}',Msg.ERROR)

            return State.ERROR
    return wrapper_catch_errors