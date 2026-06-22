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
        num_assets_processed = func(*args, **kwargs)       # 2. Execute function
        end_time = time.perf_counter()      # 3. Stop timer
        run_time = end_time - start_time    # 4. Calculate duration

        run_time_per = run_time / num_assets_processed
        self.log(f'Finished {func.__name__!r} in {run_time:.2f}s ({run_time_per:.2f}s/song)',Msg.ANALYTICS)

        return num_assets_processed
    return wrapper_timer

import traceback
def catch_errors(func):
    @functools.wraps(func)
    def wrapper_catch_errors(*args, **kwargs):
        self = args[0]

        try:    
            num_assets_processed = func(*args, **kwargs)
            self.log(f'Complete',Msg.SUCCESS)
            return State.SUCCESS,num_assets_processed
        except Exception as e:

            message = e
            # message = traceback.format_exc()

            self.log(f'Failed: {message}',Msg.ERROR)

            return State.ERROR,1
    return wrapper_catch_errors
