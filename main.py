from logger import log
log()

# Press Double Shift to search everywhere for classes, files, tool windows, actions, and settings.
import atexit
import builtins
import ctypes
import os
import threading
import time
from ctypes import wintypes
from pathlib import Path

import keyboard
import mss
import numpy as np
import pythoncom
import win32con

import ocr
import popup_gui
from config_handler import config
from docker_manager import COMPOSE_FILE, COMPOSE_PROJECT, DockerManager
from helpers import Color, pprint
from mkb_handler import Action, mkb
from profiler import profiler
from queue_handler import q
from snipping_selector import SnippingSelector
from startup_checks import ensure_backend_ready
from voice_engine import VoiceAPI
from window_handler import Window, EVENT_WINDOW_FOCUS_CHANGED, EVENT_SYSTEM_FOREGROUND, WindowEventHook
from helpers import pprint, Color
import popup_gui

setattr(builtins, "pprint", pprint)
setattr(builtins, "Color", Color)

docker_manager = DockerManager(compose_file=COMPOSE_FILE, project_name=COMPOSE_PROJECT, 
                            compose_environment={"KOKORO_PORT": str(config.kokoro_port)},)
atexit.register(docker_manager.close)

# TODO configure pylance properly, remove ignore pyright?
# TODO add GUI for settings, config, customization like voice selection, target window selection
# TODO live translation?
# TODO pipeline CI/CD stuff
# TODO better ocr post processing and other cleaning
# TODO OCR post processing, correct size? downscaling, anti aliasing? different settings
# TODO add some sort of dictionary check and others checking for warning signs of incorrect text then send to another AI model for verification, validation/fixing
# TODO offer suno's bark compatibility / option, test it out first
# TODO orpheus-tts for default emotional layer?
# TODO hook into renpy functionality? other engine options and easy not too heavy stuff but later not prio, generalist first approach
# TODO other ocr options, and just general ocr settings for the ocr itself to adapt to the window's needs, its own text size and whatever
# TODO can still take window capture of different than intended window, fix
# TODO performance and delay testing, find bottleknecks


# module-level hook instance, set in run(), cleaned in cleanup()
hook_instance: WindowEventHook | None = None


@profiler.time_profile
def cleanup():
    if hook_instance:
        hook_instance.close()
        print("Hook removed cleanly.")

# TODO are they being unset cleanly?
atexit.register(cleanup)


# TODO remove? keep?
@profiler.time_profile
def capture_screen():
    with mss.MSS() as sct:
        # grab whole screen
        screenshot = sct.grab(sct.monitors[1])
        screenshot = np.array(screenshot)
        print(f'screenshot shape: {screenshot.shape}')
        return screenshot

# get the selected area from user
@profiler.time_profile
def select_portion(p: Action | None = None):
    # set snipped window as the target window automatically
    if not config.target_window and config.active_window and not config.active_window.is_blacklisted():
        pprint("Target window not set, using active window as target", Color.INPUT)
        title = config.active_window.title
        path = config.active_window.get_process_path() # None for elevated/protected windows
        
        config.target_window_title = title
        config.update("TARGET_WINDOW_TITLE", title)
        
        if path: # keep the old path when the new window's path is unreadable, so a working target list entry is not wiped
            config.target_window_path = path
            config.update("TARGET_WINDOW_PATH", path)
        config.target_window = config.active_window

    if config.target_window:
        pprint("Select portion of target window", Color.INFO)
        r = config.target_window.get_capture_region()
        selector = SnippingSelector(**r)  # unpack dictionary into class initializer with ** operator
        region = selector.get_selection() # returns (left, top, width, height)

        if region:
            # multi-window programs (browsers) need per-window saved selections
            name_key, text_key = config.get_window_selection_keys(config.target_window.title)

            # save selected areas to config to prevent constant repetition
            if p is Action.NAME:
                print(f"Selected name: {region}")
                config.name_selector = region
                config.update(name_key, region)
            elif p is Action.TEXT:
                config.text_selector = region
                config.update(text_key, region)
            else:
                print("ELSE KEYBIND")
    else:
        print("Target window not set")


# TODO refactor and move to mkb handler?
@profiler.time_profile
def on_trigger(p: Action):
    print(f"Keybind pressed on_trigger: {p}")
    if p is Action.SET_TARGET_WINDOW:
        if config.active_window:
            title = config.active_window.title
            path = config.active_window.get_process_path()

            # stop if on blacklist
            if config.active_window.is_blacklisted():
                return

            # TODO look at this
            config.target_window_title = title
            config.target_window_path = path
            config.update("TARGET_WINDOW_TITLE", title)
            config.update("TARGET_WINDOW_PATH", path)

            # force focus change event so proper steps for a focused target window get taken
            Window.on_focus_change(None, EVENT_SYSTEM_FOREGROUND, config.active_window.hwnd, 0, 0, 0, 0)

            # # TODO fix update right away,
            # on_left_click()
    elif p is Action.LEFT:
        # config.previous() # TODO going back like 5 audios, rewind functionality
        pass
    elif p is Action.RIGHT:
        q.skip()
    elif p is Action.DOWN:
        q.stop()
    elif p is Action.UP:
        q.start()
    elif p is Action.TESTING:
        with config.testing_lock:
            config.testing = not config.testing
            config.tested = False
            testing = config.testing
        print(f"Testing mode: {'ON' if testing else 'OFF'}")
    elif p is Action.START_OCR:
        start_ocr()

    elif p is Action.DISABLE_OCR:
        # TODO can crash here
        q.disable_ocr()
    elif p is Action.NAME or p is Action.TEXT:
        select_portion(p)
    else:
        print(f"ELSE KEYBIND: {p}")
        
# TODO fix improve
def start_ocr():
    with config.testing_lock:
        config.tested = False
    config.ocr = True

    # TODO better location? check if right like this(audio, download set)
    q.setDownloader()
    q.setAudioPlayer()

    q.start()


@profiler.time_profile
def on_left_click():
    print("Left clickie")

    if config.running and config.ocr:
        # if active window is the target window and currently not snipping(to prevent screen selection clicks triggering unwanted scans)
        if config.active_window and config.active_window == config.target_window and not config.snipping:
                time.sleep(0.5) # wait a bit for text to update before scanning # TODO think about this time.sleep here, thread blocking issues and such
                ocr.start_processing(config.target_window)


@profiler.time_profile
def run():
    global hook_instance

    # os.makedirs(config.window_captures_folder, exist_ok=True) # create folder if doesn't exist already
    os.makedirs(f"{config.window_captures_folder}", exist_ok=True) # create folder if doesn't exist already

    # use the window event hook from user32.dll
    hook_instance = WindowEventHook()

    if not hook_instance.handle:
        print("Failed to set hook")
        return

    # set mouse and keyboard binds and pass trigger functions, and make sure they're set before popup is initialized otherwise it has no access to em
    mkb.set_keybinds(on_trigger)
    mkb.set_mousebinds(on_left_click)
   
    panel = popup_gui.set_popup()  # build TK control panel on main thread for thread safety

    print(f"DEBUG mode: {config.debug}")

    # TODO add more time.sleep() in places that require it, reduce cpu spam and infinite polling?

    # Don't start if user doesn't or can't pick, setup, start or install their TTS backend API
    if config.active_tts_api == VoiceAPI.KOKORO:
        print("TTS API set to KOKORO")
        if not ensure_backend_ready(docker_manager, panel.root):
            return
    else:
        if config.active_tts_api == VoiceAPI.FISH_AUDIO:
            print("TTS API set to FISH AUDIO")

    # bind start/stop functions from queue handler to config
    config.on_start = q.start
    config.on_stop = q.stop
    start_ocr()
    
    pprint("BOOTED: backend ready, hooks and OCR started", Color.SUCCESS)

    # TK's mainloop provides the thread's native message pump (required for Win32 hooks).
    # Using a recurring root.after callback to pump pythoncom messages and keep Ctrl+C responsive.
    def pump_messages():
        pythoncom.PumpWaitingMessages()
        panel.root.after(50, pump_messages)

    try:
        panel.root.after(50, pump_messages)
        panel.bind_hotkey()  # only bind popup keybind right before mainloop, prevent pre emptive starts
        panel.root.mainloop()
            
    except KeyboardInterrupt:
        return

if __name__ == '__main__':
    run()
