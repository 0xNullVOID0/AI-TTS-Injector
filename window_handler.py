from __future__ import annotations

import ctypes
import os
import threading
import time
from ctypes import wintypes

import cv2
import keyboard
import mss
import numpy as np
import pywintypes
import win32api
import win32con
import win32gui
import win32process

import ocr
from config_handler import config
from helpers import Color, pprint
from profiler import profiler

EVENT_WINDOW_FOCUS_CHANGED: int = win32con.EVENT_OBJECT_FOCUS     # The ID for "Window Focus Changed" in Windows API https://learn.microsoft.com/en-us/windows/win32/winauto/event-constants
EVENT_SYSTEM_FOREGROUND: int = win32con.EVENT_SYSTEM_FOREGROUND   # The Windows constant for focus change


# TODO move all to window_handler?
# Load the Windows DLL for SetWinEventHook
user32 = ctypes.windll.user32


def _enable_dpi_awareness() -> None:
    # Tk mouse coordinates, GetWindowRect and mss must all use the same physical
    # pixels. System awareness stretches windows on monitors with a different DPI
    # than the primary, which offsets snipped regions on mixed-resolution setups.
    # Per-monitor awareness (2) keeps all three in physical pixels.
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
        print("[Window] Process DPI awareness set (per-monitor)")
    except (AttributeError, OSError):
        if hasattr(user32, "SetProcessDPIAware"):
            user32.SetProcessDPIAware()
            print("[Window] Process DPI awareness set (system, per-monitor unavailable)")
        else:
            print("[Window] DPI awareness unavailable, running DPI-unaware")


def _log_monitors() -> None:
    # debug: compare monitor layout/DPI with snipping/capture coordinates
    with mss.MSS() as sct:
        for i, m in enumerate(sct.monitors):
            print(f"[Monitor] idx={i} left={m['left']} top={m['top']} w={m['width']} h={m['height']}")
    print(f"[Monitor] process DPI={ctypes.windll.user32.GetDpiForSystem() if hasattr(ctypes.windll.user32, 'GetDpiForSystem') else 'n/a'}")


_enable_dpi_awareness()
_log_monitors()

# Define the callback types for SetWinEventHook
WinEventProcess = ctypes.WINFUNCTYPE(None, wintypes.HANDLE, wintypes.DWORD, wintypes.HWND,
                                    wintypes.LONG, wintypes.LONG, wintypes.DWORD, wintypes.DWORD)


# mss objects are thread-affine, so a single shared instance is guarded by a
# lock (captures can come from the main GUI thread and the autoplay worker).
_sct: mss.MSS | None = None
_sct_lock = threading.Lock()


def _grab_screenshot(region: tuple[int, int, int, int] | dict[str, int]) -> mss.ScreenShot:
    global _sct
    with _sct_lock:
        if _sct is None:
            _sct = mss.MSS()
        return _sct.grab(region)


# TODO yeah a proper class and objects for it is way better

# Encapsulate hook state
class WindowEventHook:
    """Owns the SetWinEventHook lifecycle so the callback stays referenced
    (ctypes will crash if the WinEventProcess object is GC'd while hooked)."""

    def __init__(self) -> None:
        # Only foreground changes (window switches). The previous range ran up to
        # EVENT_OBJECT_FOCUS, which fired on every control focus in every app and
        # flooded on_focus_change (process path lookups + OCR) constantly.
        self._callback: WinEventProcess | None = WinEventProcess(Window.on_focus_change)
        self._handle: int = user32.SetWinEventHook(
            EVENT_SYSTEM_FOREGROUND, EVENT_SYSTEM_FOREGROUND, 0,
            self._callback, 0, 0,
            win32con.WINEVENT_OUTOFCONTEXT
        )

    @property
    def handle(self) -> int:
        return self._handle

    def close(self) -> None:
        if self._handle:
            user32.UnhookWinEvent(self._handle)
            self._handle = None
        self._callback = None


# TODO seperate class for addition to window, with its snipping selections? better class, object stuff for name and text selector instead of current messy setup. per window title, process, exe or whatever, needs to be very modular, granular, with many possible selections, temp ones, customizable, saving presets and whatever

class Window:
    def __init__(self, hwnd: int) -> None:
        self.hwnd: int = hwnd
        self.title: str = win32gui.GetWindowText(hwnd)
        self.pid: int | None = None
        self.path: str | None = self.get_process_path()
        self._is_target: bool = False
        self.blacklisted: bool = False
        self.is_blacklisted()
        # print(f'Initialized {self}')

    def __repr__(self) -> str:
        return (f"[Window] {self.title}\nPID: {self.pid} Blacklisted: {self.blacklisted}\n"
                f"Path: {self.path}")

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Window) and self.hwnd == other.hwnd

    def __hash__(self) -> int:
        return hash(self.hwnd)

    # live window title as a safe filename part, no Windows illegal chars, no runs of spaces
    def filename_title(self, max_len: int = 60) -> str:
        cleaned = "".join(" " if c in '<>:"/\\|?*' else c for c in self.title)
        cleaned = "_".join(cleaned.split())[:max_len].strip("_")
        return cleaned or "unknown"


# TODO typehints
# TODO getattr vs normal direct calling afwegingen  "Het grote verschil zit in veiligheid en foutafhandeling (fail-fast vs. silent fallback)." "getattr gebruik je eigenlijk alleen bij plugins, externe API's of dynamische objecten waarvan je vooraf niet zeker weet welke velden ze gaan bevatten."

    def send_background_click(self, window: Window | None = None) -> None:
        """Post a left click at the window's center. None = config.target_window."""
        window = window or config.target_window

        if window is None or not window.hwnd:
            pprint("[Window] failed to calculate window center or click: UNDEFINED WINDOW", color=Color.RED)
            return

        try:
            # get relative window size and calc coords
            width, height = window.get_dimensions()
            center_x = int(width / 2)
            center_y = int(height / 2)
            print(f"[Window] calculated center click at: ({center_x}, {center_y})")
            click_coords = win32api.MAKELONG(center_x, center_y)

            # mouse click down and up
            win32gui.PostMessage(window.hwnd, win32con.WM_LBUTTONDOWN, win32con.MK_LBUTTON, click_coords)
            print(f"[Window] automated background clickie on: {window.title}")
            time.sleep(0.05)
            win32gui.PostMessage(window.hwnd, win32con.WM_LBUTTONUP, 0, click_coords)
        except Exception as e:
            pprint(f"[Window] failed to calculate window center or click: {e}", Color.RED)

    # Posts a keypress to this window. Caller owns pacing.
    def send_background_key(self, virtual_key: int) -> None:
        """Post a key-down/key-up pair to self.hwnd."""
        if not self.hwnd:
            return

        # get correct keycode belonging to key
        key_code = win32api.MapVirtualKey(virtual_key, 0)

        # some game engines expect lparams
        # bit 24 must be set to 1 for keys like arrow keys and the ones above it
        lparam_down = 1 | (key_code << 16) | (1 << 24)
        lparam_up = 1 | (key_code << 16) | (1 << 24) | (1 << 30) | (1 << 31)

        try:
            # press key down and up
            win32gui.PostMessage(self.hwnd, win32con.WM_KEYDOWN, virtual_key, lparam_down)
            time.sleep(0.03)
            win32gui.PostMessage(self.hwnd, win32con.WM_KEYUP, virtual_key, lparam_up)

            print(f"[Window] Sent keypress to {self.title}.")

        except KeyboardInterrupt:
            print("\n[Window] Keypress interrupted.")

    def is_blacklisted(self) -> bool:
        if self.blacklisted: # prevent redundant blacklist checks
            return True

        # never target own windows (popup, snipping overlay), they share this python.exe process
        if self.pid is not None and self.pid == os.getpid():
            self.blacklisted = True
            return True

        if self.path:
            exe_name = os.path.basename(self.path).lower() # only compare with exe name to prevent false positives from path comparisons
            if any(word.lower() in exe_name for word in config.blacklist):
                print(f"[Window] {exe_name} is blacklisted, skipping")
                self.blacklisted = True

        return self.blacklisted

    def is_target(self, target: Window | None = None) -> bool:
        target = target if target is not None else config.target_window

        # if target is None: # TODO irrelevant?
        #     return False

        # TODO if browser or other program with many tabs or windows then force stricter clearance, window/tab title need to match too then

        if self.is_blacklisted():
            return False

        # TODO fix the, no click or program switch after program boot so on_focus_change didnt proc yet and thinks its on python or something else when the real focused window is another program

        normalized_path = os.path.normpath(self.path) if self.path else None
        if not normalized_path:
            print("[Window] IS NOT a target (no valid path)")
            self._is_target = False
            return self._is_target

        # TODO move this to setters/getters and or just store paths at pathlib.Path?
        # Normalize paths to handle slash mismatches (e.g., / vs \), filter empty path strings too
        normalized_target = os.path.normpath(config.target_window_path) if config.target_window_path else None
        normalized_targets = [os.path.normpath(configured) for configured in config.target_list if configured]

        print(f"normalized path: {normalized_path}")
        print(f"normalized targets: {normalized_target}")
        print(f"normalized targets: {normalized_targets}")

        # TODO test programs with multiple windows, instances, popups whatever
        # TODO especially if they're on different monitors, then the window capture can/will be wrong and u'll get a empty text for OCR
        # path alone is not enough: programs like browsers have many windows on the
        # same process (tabs, popups, possibly on different monitors). The active target
        # window, or a window matching both path and title, is the target - not every
        # window whose path matches.
        # the hwnd check only holds while that window still exists, otherwise a dead
        # target hwnd would keep matching stale Window instances forever
        if config.target_window and self.hwnd == config.target_window.hwnd and win32gui.IsWindow(self.hwnd):
            print("[Window] IS target (matches active target window)")
            self._is_target = True
        elif normalized_target and normalized_path == normalized_target and self.title == config.target_window_title:
            print("[Window] IS target (path + title match)")
            self._is_target = True
        elif normalized_path in normalized_targets:
            # same multi-window rule as above: a configured path only counts as a
            # match for the single window that owns it - every window of a browser
            # sharing the process path would otherwise all match. If a live target
            # is already designated in the same process (a sibling window, e.g. a
            # second browser window on another monitor), keep that designation and
            # don't steal the target to this sibling.
            designated = config.target_window
            if designated and win32gui.IsWindow(designated.hwnd) and designated.path == self.path:
                print(f"[Window] sibling of designated target {designated.title}, keeping target")
                self._is_target = False
                return self._is_target
            print("[Window] on target list, continuing")
            self._is_target = True
        else:
            print("[Window] IS NOT a target")
            self._is_target = False

        # if config.target_window_title == self.title and config.target_window_path == self.path:
        return self._is_target

    def get_bounds(self) -> tuple[int, int, int, int]:
        return win32gui.GetWindowRect(self.hwnd)

    def get_dimensions(self) -> tuple[int, int]:
        rect = self.get_bounds()
        # calculate width and height using relative screen coords
        width = rect[2] - rect[0]
        height = rect[3] - rect[1]
        print(f'[Window] dimensions: width={width}, height={height}')
        return width, height

    def get_capture_region(self) -> dict[str, int]:
        rect = self.get_bounds()
        width, height = self.get_dimensions()

        # convert rect to appropriate dictionary for mss
        region = {
            "top": rect[1],
            "left": rect[0],
            "width": width,
            "height": height
        }
        print(f'[Window] region: {region}')
        return region

    def _grab(self, region: tuple[int, int, int, int] | dict[str, int]) -> np.ndarray | None:
        try:
            image = _grab_screenshot(region)
            print(f"[Window] capture: {image}")

            image = np.array(image)

            # save images for debugging
            if config.debug and not config.duplicate:
                timestamp = time.strftime("%Y%m%d-%H%M%S")
                cv2.imwrite(f"{config.window_captures_folder}/window_{self.title}_{timestamp}.png", image)

            return image
        except Exception as e:
            print(f"[Window] ERROR: Failed to grab window boundaries: {e}.")

    def capture_area(self, x: int, y: int, width: int, height: int) -> np.ndarray | None:
        return self._grab((x, y, width, height))

    @staticmethod
    def get_foreground_window() -> int:
        return ctypes.windll.user32.GetForegroundWindow()

    @profiler.time_profile
    def capture(self) -> np.ndarray | None:
        return self._grab(self.get_capture_region())

    # use process path instead of window name for more reliability
    @profiler.time_profile
    def get_process_path(self) -> str | None:
        handle = None
        try:
            # use PID and handle to get process path
            _, pid = win32process.GetWindowThreadProcessId(self.hwnd)
            handle = win32api.OpenProcess(0x0400 | 0x0010, False, pid)
            self.pid = pid
            path = win32process.GetModuleFileNameEx(handle, 0)
            # print(f'[Window] PID: {pid}, path: {path}')
            return path
        except pywintypes.error as e:
            if e.winerror == 87:
                print(f"[Window] Failed to get process path but most likely the window just got minimized: {e}")
            elif e.winerror == 5:
                print(f"[Window] ERROR Access denied: {e}")
            else:
                print(f"[Window] ERROR: Failed to get process path: {e}")
        finally:
            if handle: # cleanup opened handle of process to prevent handle leak
                win32api.CloseHandle(handle)

# TODO fix empty target window bug
    # Gets called when focused window changes
    @staticmethod
    @profiler.time_profile
    def on_focus_change(
        win_event_hook: int | None,
        event: int,
        hwnd: int,
        id_object: int,
        id_child: int,
        event_thread: int,
        event_time: int,
    ) -> None:
        # set active window so its globally available
        config.active_window = Window(hwnd)
        pprint(f"[Window] FOCUS CHANGED\n{config.active_window}")

        # TODO if autoplay on stop checking as intensely

        if config.active_window.is_target():
            config.target_window = config.active_window
            
            # multi-window programs (browsers) those differ, so per-window selections stay per-window
            name_key, text_key = config.get_window_selection_keys(config.active_window.title)

            # TODO fix make more reliable
            config.name_selector = config.get(name_key)
            config.text_selector = config.get(text_key)

            if config.ocr:
                ocr.start_processing(config.target_window)