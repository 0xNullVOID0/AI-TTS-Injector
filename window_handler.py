import ctypes
import os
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
from profiler import profiler



EVENT_WINDOW_FOCUS_CHANGED = win32con.EVENT_OBJECT_FOCUS     # The ID for "Window Focus Changed" in Windows API https://learn.microsoft.com/en-us/windows/win32/winauto/event-constants
EVENT_SYSTEM_FOREGROUND = win32con.EVENT_SYSTEM_FOREGROUND   # The Windows constant for focus change


# TODO move all to window_handler?
# Load the Windows DLL for SetWinEventHook
user32 = ctypes.windll.user32
hook = None

# Define the callback types for SetWinEventHook
WinEventProcess = ctypes.WINFUNCTYPE(
    None,
    wintypes.HANDLE,
    wintypes.DWORD,
    wintypes.HWND,
    wintypes.LONG,
    wintypes.LONG,
    wintypes.DWORD,
    wintypes.DWORD
)


# TODO seperate class for addition to window, with its snipping selections? better class, object stuff for name and text selector instead of current messy setup. per window title, process, exe or whatever, needs to be very modular, granular, with many possible selections, temp ones, customizable, saving presets and whatever

class Window:
    def __init__(self, hwnd):
        self.hwnd = hwnd
        self.title = win32gui.GetWindowText(hwnd)
        self.pid = None
        self.path = self.get_process_path()
        self._is_target = False
        self.blacklisted = False
        self.is_blacklisted()
        # print(f'Initialized {self}')


    def __repr__(self):
        return (f"[Window] {self.title}\nPID: {self.pid} Blacklisted: {self.blacklisted}\n"
                f"Path: {self.path}")


# TODO typehints
# TODO getattr vs normal direct calling afwegingen  "Het grote verschil zit in veiligheid en foutafhandeling (fail-fast vs. silent fallback)." "getattr gebruik je eigenlijk alleen bij plugins, externe API's of dynamische objecten waarvan je vooraf niet zeker weet welke velden ze gaan bevatten."

    def send_background_click(self, window=None, interval=None):
        window = window or config.target_window
        interval = interval if interval is not None else config.interval
        
        if window is None:
            pprint(f"[Window] failed to calculate window center or click: UNDEFINED WINDOW", color=Color.RED)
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

    # Triggers a keypress to the given window, optionally on the set interval.
    def send_background_key(self, virtual_key, window=config.target_window, interval=config.interval): # TODO remove param var setting
        if not self.hwnd:
            return
        hwnd = self.hwnd
        # if keyboard.is_pressed("home"):

        # get correct keycode belonging to key
        key_code = win32api.MapVirtualKey(virtual_key, 0)

        # if right arrow
        if key_code == win32con.VK_RIGHT and window == config.target_window:
            hwnd = config.target_window

        # some game engines expect lparams
        # bit 24 must be set to 1 for keys like arrow keys and the ones above it
        lparam_down = 1 | (key_code << 16) | (1 << 24)
        lparam_up = 1 | (key_code << 16) | (1 << 24) | (1 << 30) | (1 << 31)

        try:
            # press key up and down
            win32gui.PostMessage(hwnd, win32con.WM_KEYDOWN, virtual_key, lparam_down)
            time.sleep(0.03)
            win32gui.PostMessage(hwnd, win32con.WM_KEYUP, virtual_key, lparam_up)

            print(f"[Window] Sent keypress to target window.")
            time.sleep(interval)

        except KeyboardInterrupt:
            print("\n[Window] Interval loop stopped.")

    def is_blacklisted(self):
        if self.blacklisted: # prevent redundant blacklist checks
            return True

        if self.path:
            exe_name = os.path.basename(self.path).lower() # only compare with exe name to prevent false positives from path comparisons
            if any(word.lower() in exe_name for word in config.blacklist):
                print(f"[Window] {exe_name} is blacklisted, skipping")
                self.blacklisted = True

        return self.blacklisted

    def is_target(self, target: str | None=None) -> bool:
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
        normalized_targets = [os.path.normpath(target) for target in config.target_list if target]

        print(f"normalized path: {normalized_path}")
        print(f"normalized targets: {normalized_target}")
        print(f"normalized targets: {normalized_targets}")

        # TODO still do window title comparisons too?
        # TODO test programs with multiple windows, instances, popups whatever
        # TODO bug, goes wrong if program with 2 windows/tabs, same process id and path but different windows such as chrome, one window is target and other is not, then it will always return true for both windows since path matches, but only one window is actually the target window, so need to check title too or something
        # TODO especially if they're on different monitors, then the window capture can/will be wrong and u'll get a empty text for OCR
        # check both process path and title since title alone is too unreliable (and make sure they're not None/Null)
        if normalized_path == normalized_target:
            print("[Window] IS target")
            self._is_target = True
        elif normalized_path in normalized_targets:
            print("[Window] on target list, continuing")
            self._is_target = True
        else:
            print("[Window] IS NOT a target")
            self._is_target = False

        # if config.target_window_title == self.title and config.target_window_path == self.path:
        return self._is_target

    def get_bounds(self):
        return win32gui.GetWindowRect(self.hwnd)

    def get_dimensions(self):
        rect = self.get_bounds()
        # calculate width and height using relative screen coords
        width = rect[2] - rect[0]
        height = rect[3] - rect[1]
        print(f'[Window] dimensions: width={width}, height={height}')
        return width, height

    def get_capture_region(self):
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

    def capture_area(self, x, y, width, height):
        rect = self.get_bounds()

        with mss.MSS() as sct:
            try:
                image = sct.grab((x, y, width, height))

                
                print(f"[Window] capture: {image}")

                # image = OCRImage(image)
                image = np.array(image)

                # save images for debugging
                if config.debug and not config.duplicate:
                    timestamp = time.strftime("%Y%m%d-%H%M%S")
                    cv2.imwrite(f"{config.window_captures_folder}/window_{self.title}_{timestamp}.png", image)

                # img_array = process_image(img_array)
                return image
            except Exception as e:
                print(f"[Window] ERROR: Failed to grab window boundaries: {e}.")

    @staticmethod
    def get_foreground_window():
        return ctypes.windll.user32.GetForegroundWindow()

    @profiler.time_profile
    def capture(self):
        with mss.MSS() as sct:
            try:
                image = sct.grab(self.get_capture_region())
                print(f"[Window] capture: {image}")

                # image = OCRImage(image)
                image = np.array(image)

                # save images for debugging
                if config.debug and not config.duplicate:
                    timestamp = time.strftime("%Y%m%d-%H%M%S")
                    cv2.imwrite(f"{config.window_captures_folder}/window_{self.title}_{timestamp}.png", image)

                # img_array = process_image(img_array)
                return image
            except Exception as e:
                print(f"[Window] ERROR: Failed to grab window boundaries: {e}.")

    # use process path instead of window name for more reliability
    @profiler.time_profile
    def get_process_path(self):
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
    def on_focus_change(win_event_hook, event, hwnd, id_object, id_child, event_thread, event_time):
        # set active window so its globally available
        config.active_window = Window(hwnd)
        pprint(f"[Window] FOCUS CHANGED\n{config.active_window}")

        # TODO if autoplay on stop checking as intensely

        if config.active_window.is_target():
            config.target_window = config.active_window
            name_key, text_key = config.get_target_window_selection_keys()

            # TODO fix make more reliable
            config.name_selector = config.get(name_key)
            config.text_selector = config.get(text_key)

            if config.ocr:
                ocr.start_processing(config.target_window)