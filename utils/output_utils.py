import time
from colorama import init, Fore, Back, Style

init(autoreset=True)

def cprint(*parts):
    delay = 0.02
    color_map = {
        'black': Fore.BLACK, 'red': Fore.RED, 'green': Fore.GREEN,
        'yellow': Fore.YELLOW, 'blue': Fore.BLUE, 'magenta': Fore.MAGENTA,
        'cyan': Fore.CYAN, 'white': Fore.WHITE, None: ''
    }

    back_map = {
        'black': Back.BLACK, 'red': Back.RED, 'green': Back.GREEN,
        'yellow': Back.YELLOW, 'blue': Back.BLUE, 'magenta': Back.MAGENTA,
        'cyan': Back.CYAN, 'white': Back.WHITE, None: ''
    }

    style_map = {
        'dim' : Style.DIM, 'bright' : Style.BRIGHT, 'normal': Style.NORMAL
    }

    for text, color, back, style in parts:
        for char in text:
            print(f"{style_map.get(style)}{color_map.get(color)}{back_map.get(back)}{char}", end='', flush=True)
            time.sleep(delay)

    print()
    time.sleep(delay * 10)