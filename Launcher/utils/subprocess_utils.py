import subprocess

def run_py(name,args):
    cmd = ['python3',f'{name}.py'] + args
    run_cmd_with_logs(cmd)

def run_cmd(cmd):
    return subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )

def run_cmd_with_env(cmd,env):
    cmd = ['conda', 'run', '-n', env] + cmd
    return run_cmd(cmd)

def run_cmd_with_logs(cmd):
    print('[SUBPROCESS]', cmd)
    
    return subprocess.run(
        cmd
    )

def run_cmd_with_env_and_logs(cmd,env):
    cmd = ['conda', 'run', '-n', env] + cmd
    return run_cmd_with_logs(cmd)