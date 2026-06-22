from enum import Enum, unique

COLOR2TERMINAL = {
    'RED': '\033[31m',
    'GREEN': '\033[32m',
    'YELLOW': '\033[33m',
    'BLUE': '\033[34m',
    'MAGENTA': '\033[35m',
    'CYAN': '\033[36m',
    'RESET': '\033[0m',  # reset to default
}

COLOR2HEX = {
    'RED': '#ff3860',
    'GREEN': '#39ff14',
    'YELLOW': '#ffae00',
    'BLUE': '#00aaff',
    'MAGENTA': '#ff00c8',
    'CYAN': '#00fff7',
    'RESET': '#D3D3D3',
    'DARK_GRAY': '#666666',
}

TYPE2COLOR = {
    'SUCCESS':'GREEN',
    'ACTING':'CYAN',
    'WARNING':'YELLOW',
    'ERROR':'RED',
    'INFO':'RESET',
    'METRICS':'BLUE',
    'PURPLE':'MAGENTA',
    'DISABLED':'DARK_GRAY',
}

SYMBOL2TYPE = {
    'S':'SUCCESS',
    'A':'ACTING',
    'W':'WARNING',
    'E':'ERROR',
    'I':'INFO',
    'M':'METRICS',
    'P':'PURPLE',
    'D':'DISABLED'
}

def symbol2hex(symbol):
    type = SYMBOL2TYPE[symbol]
    color = TYPE2COLOR[type]
    hex = COLOR2HEX[color]
    return hex