import subprocess

def connect_reaper():
    
    cmd = '/opt/REAPER/reaper'
    subprocess.Popen(cmd)

    return True