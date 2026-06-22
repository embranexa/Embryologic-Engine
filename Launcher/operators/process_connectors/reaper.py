import subprocess

def connect_reaper():
    
    cmd = ['/opt/REAPER/reaper', '-nosplash', '-noactivate']
    subprocess.Popen(cmd)

    return True