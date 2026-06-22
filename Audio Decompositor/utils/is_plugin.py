import psutil
import os

def is_run_plugin():
    parent = psutil.Process(os.getppid())
    # You can check parent.name() or parent.cmdline()
    # Example: check if parent is 'python' or your GUI exe
    return 'launcher' in parent.name().lower() or 'python' in parent.name().lower()