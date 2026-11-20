import threading
import time

from config_handler import config

start_ocr_callback = None
_worker = None

def autoplay_loop(window=None):
    print("autoplay loop started")
    
    while config.autoplay:
        current = config.target_window or window
        
        if current and config.ocr:
            current.send_background_click(current)
            if start_ocr_callback:
                start_ocr_callback(current)
        time.sleep(max(0.2, float(config.autoplay_interval or 1)))
        
    print("autoplay loop stopped")


def set_autoplay(enabled, window=None):
    global _worker
    config.autoplay = bool(enabled)
    
    if not enabled or (_worker and _worker.is_alive()):
        return
    
    _worker = threading.Thread(target=autoplay_loop, args=(window,), daemon=True)
    _worker.start()



# TODO make autoplay interval dependant on text length for appropiate response time of every function, api whatever
