from __future__ import annotations

import ctypes
import threading
from collections.abc import Callable
from ctypes import wintypes
from enum import Enum, auto
from typing import NamedTuple

import mouse
import keyboard as kb
import win32api
import win32con

from autoplay import autoplay_loop
from config_handler import config
from window_handler import Window


# POINT structure for GetCursorPos
class POINT(ctypes.Structure): _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]

class Action(Enum):
    NAME = auto()
    TEXT = auto()
    SET_TARGET_WINDOW = auto()
    LEFT = auto()
    RIGHT = auto()
    UP = auto()
    DOWN = auto()
    START_OCR = auto()
    DISABLE_OCR = auto()
    TESTING = auto()
    SPEED_UP = auto()
    SPEED_DOWN = auto()


class Keybind(NamedTuple):
    action: Action  # enum passed to on_trigger, its .name doubles as the KEYBINDS key in config.json
    default: str    # default keybind, gets overridden by custom binds from config.json
    on_release: bool = False  # fire on key release instead of key press(to prevent multiple triggers when holding down a key, for more precise step adjustments)

class _MkbHandler:
    KEYBIND_ACTIONS = (
        Keybind(Action.NAME, "shift+["),
        Keybind(Action.TEXT, "shift+]"),
        Keybind(Action.SET_TARGET_WINDOW, "shift+'"),
        Keybind(Action.LEFT, "left"),
        Keybind(Action.RIGHT, "right"),
        Keybind(Action.UP, "up"),
        Keybind(Action.DOWN, "down"),
        Keybind(Action.START_OCR, "shift+up"),
        Keybind(Action.DISABLE_OCR, "shift+down"),
        Keybind(Action.TESTING, "shift+t", True),

        Keybind(Action.SPEED_UP, "alt+page up", True),
        Keybind(Action.SPEED_DOWN, "alt+page down", True),
    )

    def __init__(self) -> None:
        self.keybinds = config.get("KEYBINDS")

    def set_keybinds(self, trigger: Callable[[Action], None]) -> None:
        # Keybinds from config.json override the defaults per action
        configured = self.keybinds or {}
        
        for keybind in self.KEYBIND_ACTIONS:
            hotkey = configured.get(keybind.action.name) or keybind.default
            
            try: # the keyboard library passes args through opaquely, so the enum member reaches the trigger intact
                kb.add_hotkey(hotkey, trigger, args=(keybind.action,), trigger_on_release=keybind.on_release)
            except Exception as exc:  # fallback to default keybind if the configured one is invalid
                print(f"Keybind {keybind.action.name} '{hotkey}' was not accepted: {exc}")
                if hotkey != keybind.default:
                    kb.add_hotkey(keybind.default, trigger, args=(keybind.action,), trigger_on_release=keybind.on_release)


    def set_mousebinds(self, trigger: Callable[[], None]) -> None:
        mouse.on_click(trigger)

    def set_autoplay_hook(self, func: Callable[[Window | None], None]) -> None:
        return
        # keybind hook for autoplay keybind events
        kb.hook(lambda e: self.on_key_event(e, config.target_window, func))

    def on_key_event(self, event: kb.KeyboardEvent, window: Window | None = config.target_window, func: Callable[[Window | None], None] | None = None) -> None:
        # get ocr function from main file
        # start_ocr_callback = ocr_func
        return

        # TODO fix this autoplay this, improve
        # if autoplay key pressed/toggled
        if event.name == 'scroll lock' and event.event_type == kb.KEY_UP:
            autoplay_key_toggled = win32api.GetKeyState(0x91) & 1  # scroll lock key code

            if autoplay_key_toggled and window:
                # only if OCR is ON
                if config.ocr:
                    # if autoplay not on then start its thread
                    if not config.autoplay:
                        config.autoplay = True
                        # spawn the auto clicker loop in a background thread
                        autoplay_worker = threading.Thread(target=autoplay_loop, args=[window], daemon=True)
                        autoplay_worker.start()
                elif config.auto_keypress:
                    if config.target_window:
                        window.send_background_key(win32con.VK_RIGHT)


            elif not autoplay_key_toggled:
                config.autoplay = False





mkb = _MkbHandler()
