import subprocess

from utils.is_plugin import is_run_plugin

def cmd_with_env(cmd,env,bin='python'):

    if is_run_plugin():
        env_path = f'/home/embryonia/miniconda3/envs/{env}/bin/{bin}'
        
        prefix = [env_path]
        # if cmd[0] == 'python':
        #     cmd = cmd[1:]
        cmd = prefix + cmd
        return cmd

    else:
        prefix = ['conda', 'run', '-n', env, bin]
        cmd = prefix + cmd
        return cmd

def run_cmd(cmd,env=None,bin='python',log=False):

    if env:
        cmd = cmd_with_env(cmd,env,bin)

    # print(cmd)
    
    if log:
        return subprocess.run(
            cmd
        )
    else:
        return subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )