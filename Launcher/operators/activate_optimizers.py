import subprocess

OPTIMIZER_ACTIVATE_CMDS = {
    'CPU Governor':'system76-power profile performance',
    'Audio Buffer Size':'pw-metadata -n settings 0 clock.force-quantum 128',
    'Resource Allocation Limit':'sudo usermod -aG audio $USER'
}

def activate_optimizers():
    print('A*Activating Optimizers')

    for optimizer,cmd in OPTIMIZER_ACTIVATE_CMDS.items():
        try:
            cmd = cmd.split(' ')
            # subprocess.run(cmd)
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception as e:
            print(f'E*Failed to activate optimizer {optimizer}: {e}')

OPTIMIZER_DE_ACTIVATE_CMDS = {
    'CPU Governor':'system76-power profile balanced',
    'Audio Buffer Size':'pw-metadata -n settings 0 clock.force-quantum 0',
    # 'Resource Allocation Limit':'sudo usermod -aG audio $USER'
}

def de_activate_optimizers():
    print('A*De-Activating Optimizers')

    for optimizer,cmd in OPTIMIZER_DE_ACTIVATE_CMDS.items():
        try:
            cmd = cmd.split(' ')
            # subprocess.run(cmd)
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception as e:
            print(f'E*Failed to activate optimizer {optimizer}: {e}')

