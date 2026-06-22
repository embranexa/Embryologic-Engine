import subprocess

def connect_tidalcycles():
    
    path = '/home/embryonia/Desktop/Embryologic_Engine/TidalCycles'
    cmd = ['code',path]
    subprocess.Popen(cmd)

    return True