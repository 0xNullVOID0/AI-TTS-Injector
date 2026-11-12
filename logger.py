import sys
import re
import colorama
from datetime import datetime

colorama.init(autoreset=True)

ANSI_SGR_REGEX = re.compile(r"\x1b\[[0-9;]*m")
ANSI_RESET = "\x1b[0m"


def _is_reset(code):
    return code in ("\x1b[0m", "\x1b[39m", "\x1b[49m", "\x1b[22m", "\x1b[23m", "\x1b[24m", "\x1b[25m", "\x1b[27m", "\x1b[28m", "\x1b[29m")


def _reset_colors(message):
    """Keep each line self-contained: reset before newlines and after each write."""
    parts = []
    color = None
    position = 0

    for match in ANSI_SGR_REGEX.finditer(message):
        chunk = message[position:match.start()]
        if color is not None:
            chunk = chunk.replace("\n", f"{ANSI_RESET}\n{color}")
        parts.append(chunk)

        code = match.group()
        parts.append(code)
        color = None if _is_reset(code) else code
        position = match.end()

    tail = message[position:]
    if color is not None:
        tail = tail.replace("\n", f"{ANSI_RESET}\n{color}")
        parts.append(tail)
        parts.append(ANSI_RESET)
    else:
        parts.append(tail)

    return "".join(parts)

class ConsoleLogger:
    def __init__(self, log_filename="LOGC.log"):
        # store original streams so we can still print to the actual terminal
        self.terminal_out = sys.stdout
        self.terminal_err = sys.stderr

        # open log in append mode with UTF-8 to support OCR text characters
        self.log_file = open(log_filename, "a", encoding="utf-8")

        # session seperator
        self.log_file.write(f"\n--- SESSION STARTED: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} ---\n")
        self.log_file.flush()


    def write(self, message):
        message = _reset_colors(message)

        self.terminal_out.write(message)
        self.log_file.write(message)
        self.log_file.flush() # flush instantly so crashes or freezes don't prevent saving

    def flush(self):
        # required for Python stream compatibility
        self.terminal_out.flush()
        self.log_file.flush()




def log(log_filename="LOGC.log"):
    # Hijacks and captures all stdout and stderr globally across all scripts/modules
    sys.stdout = ConsoleLogger(log_filename)
    sys.stderr = sys.stdout
    
    
    
    
# import logging
# import colorama

# colorama.init(autoreset=True)

# class ColoredFormatter(logging.Formatter):
#     # Koppel jouw ANSI-codes aan de standaard logging levels
#     COLORS = {
#         logging.DEBUG: "\033[90m",     # Grijs
#         logging.INFO: "\033[36m",      # Cyaan
#         logging.WARNING: "\033[33m",   # Geel
#         logging.ERROR: "\033[31m",     # Rood
#         logging.CRITICAL: "\033[91m",  # Bright Red
#     }

#     def format(self, record):
#         color = self.COLORS.get(record.levelno, "\033[0m")
#         reset = "\033[0m"
#         # Voeg automatisch kleur toe aan de log-message
#         record.msg = f"{color}{record.msg}{reset}"
#         return super().format(record)

# # Setup de logger
# handler = logging.StreamHandler()
# handler.setFormatter(ColoredFormatter("%(asctime)s [%(levelname)s] %(message)s"))

# logger = logging.getLogger("AutomationBot")
# logger.setLevel(logging.DEBUG)
# logger.addHandler(handler)

# # Testen maar:
# logger.info("Systeem opgestart, scherm scannen...")
# logger.warning("Laadtijd liep op...")
# logger.error("Doelvenster niet gevonden!")