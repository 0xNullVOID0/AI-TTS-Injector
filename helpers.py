import colorama
from enum import Enum

colorama.init(autoreset=True, strip=False)

# TODO use coloroma?
class Color(Enum):
    # Default
    BLACK = "\033[30m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"
    WHITE = "\033[37m"

# TODO add orange, purple. other more colors./ differentiate window events from the rest of normal info cuz rn it dominates and bloats it

    # Bright
    BRIGHT_BLACK = "\033[90m" 
    BRIGHT_RED = "\033[91m"
    BRIGHT_GREEN = "\033[92m"
    BRIGHT_YELLOW = "\033[93m"
    BRIGHT_BLUE = "\033[94m"
    BRIGHT_MAGENTA = "\033[95m"
    BRIGHT_CYAN = "\033[96m"
    BRIGHT_WHITE = "\033[97m"
    
    # Type coded    
    SUCCESS = "\033[32m"      
    WARNING = "\033[33m"      # Notice
    INFO = "\033[36m"         # Running/Status
    ERROR = "\033[31m"        
    INPUT = "\033[95m"        
    
    # Style
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RESET = "\033[0m"

def pprint(string: str, color: Color = Color.INFO) -> None:
    print(f"{color.value}{string}")


# for c in Color:
#     pprint("DIT IS RANDOM KLEUR TEKST hoi, hoe gaat het ermee. dit lees je nu in andere kleuren", c)


# Verify cuda stuff for ocr debugging
def debug_cuda():
    import os
    import torch
    print(f"CUDA status: {torch.cuda.is_available()}")
    print(f"DEBUG: Torch sees GPU: {torch.cuda.is_available()}")
    print(f"DEBUG: Torch device name: {torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'None'}")
    print(f"DEBUG: Python executable: {os.sys.executable}")