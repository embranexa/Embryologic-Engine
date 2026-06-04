import subprocess

def clean_serial():
    # cmd = ['conda', 'run', '-n', 'sensor', 'python', 'operators/clean_serial.py']
    ENV_PATH = '/home/embryonia/miniconda3/envs/sensor/bin/python'

    cmd = [
       ENV_PATH,
       'operators/clean_serial.py'
    ]   
    subprocess.run(cmd)

if __name__=='__main__':
    clean_serial()