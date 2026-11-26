from __future__ import annotations

import threading
import tkinter as tk
from tkinter import ttk

import keyboard

from config_handler import config


class LiveControlPanel:
    def __init__(self) -> None:
        self.root: tk.Tk | None = None
        self.is_open = False
        self.drag_start_x = 0
        self.drag_start_y = 0
        self.style = None
        self.name = "AI-TTS Control Panel"
        self.toggle = False
        self.keybind = "shift+home" # TODO set from config and even change/update from within this thing

    def build_ui(self) -> None:
        self.root = tk.Tk()
        self.root.title(self.name)

        # borderless window layout configuration
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.configure(bg="#1e1e24")

        # set size and position; height comes from the built layout so no row is clipped
        screen_width = self.root.winfo_screenwidth()
        window_width = 420
        x_coord = int((screen_width / 2) - (window_width / 2))
        y_coord = 150

        # let the body grow with the window; column 1 takes the extra width
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(1, weight=1)

        # UI config
        self.style = ttk.Style()
        self.style.theme_use("clam")
        self.style.configure("TLabel", background="#1e1e24", foreground="#ffffff", font=("Segoe UI", 9))

        # setup toggle buttons with style settings
        self.style.configure("Running.TButton", font=("Segoe UI", 9, "bold"), borderwidth=0, focuscolor="none")
        self.style.configure("Autoplay.TButton", font=("Segoe UI", 9, "bold"), borderwidth=0, focuscolor="none")
        self.style.configure("Testing.TButton", font=("Segoe UI", 9, "bold"), borderwidth=0, focuscolor="none")
        self.style.configure("TestReset.TButton", font=("Segoe UI", 8, "bold"), borderwidth=0, focuscolor="none")
        self.style.configure("PlayPause.TButton", font=("Segoe UI", 9, "bold"), borderwidth=0, focuscolor="none")
        self.style.configure("NameReq.TButton", font=("Segoe UI", 9, "bold"), borderwidth=0, focuscolor="none")
        self.style.configure("Downscale.TButton", font=("Segoe UI", 9, "bold"), borderwidth=0, focuscolor="none")
        self.style.configure("Rescan.TButton", font=("Segoe UI", 9, "bold"), borderwidth=0, focuscolor="none",
                             background="#3a5a8c", foreground="#ffffff")

        # map the active states so hover doesn't break them
        self.style.map("Running.TButton", background=[("active", "#4a4a5a")], foreground=[("active", "#ffffff")])
        self.style.map("Autoplay.TButton", background=[("active", "#4a4a5a")], foreground=[("active", "#ffffff")])
        self.style.map("Testing.TButton", background=[("active", "#4a4a5a")], foreground=[("active", "#ffffff")])
        self.style.map("TestReset.TButton", background=[("active", "#4a4a5a")], foreground=[("active", "#ffffff")])
        self.style.map("PlayPause.TButton", background=[("active", "#4a4a5a")], foreground=[("active", "#ffffff")])
        self.style.map("NameReq.TButton", background=[("active", "#4a4a5a")], foreground=[("active", "#ffffff")])
        self.style.map("Downscale.TButton", background=[("active", "#4a4a5a")], foreground=[("active", "#ffffff")])
        self.style.map("Rescan.TButton", background=[("active", "#4a6fa8")], foreground=[("active", "#ffffff")])

        # container frame for header elements to allow side by side packing
        self.header_frame = tk.Frame(self.root, bg="#2d2d3a")
        self.header_frame.pack(fill="x", side="top")

        # set header title and drag events
        self.header = tk.Label(self.header_frame, text=f"⚡ {self.name.upper()}", bg="#2d2d3a", fg="#a0a0c0",
                               font=("Segoe UI", 8, "bold"), anchor="w", padx=10, cursor="fleur")
        self.header.pack(fill="x", side="left", expand=True)
        self.header.bind("<Button-1>", self.start_window_drag)
        self.header.bind("<B1-Motion>", self.execute_window_drag)

        # set themed close button
        self.close_button = tk.Button(
            self.header_frame,
            text="✕",
            bg="#2d2d3a",
            fg="#a0a0c0",
            activebackground="#c62828", # turn red when clicked
            activeforeground="#ffffff",
            bd=0,  # set borderless
            font=("Segoe UI", 9),
            padx=12,
            pady=2,
            cursor="hand2",
            command=self.close
        )
        self.close_button.pack(side="right", fill="y")

        # change color on hover
        self.close_button.bind("<Enter>", lambda e: self.close_button.config(bg="#c62828", fg="#ffffff"))
        self.close_button.bind("<Leave>", lambda e: self.close_button.config(bg="#2d2d3a", fg="#a0a0c0"))

        # container for the rest, all its contents
        container = tk.Frame(self.root, bg="#1e1e24")
        container.pack(padx=15, pady=15, fill="both", expand=True)

        # set UI variables
        init_interval = float(config.interval) if config.interval is not None else 1.0
        init_autoplay = float(config.autoplay_interval) if config.autoplay_interval is not None else 2.0
        self.str_interval = tk.StringVar(value=f"{init_interval:.2f}")
        self.str_autoplay = tk.StringVar(value=f"{init_autoplay:.2f}")

        # CONTROLLER 1: Interval Slider Row ---
        ttk.Label(container, text="Interval (s):").grid(row=0, column=0, sticky="w", pady=6)

        self.slider_int = tk.Scale(
            container, from_=0.05, to=5.00, resolution=0.05, orient="horizontal",
            bg="#1e1e24", fg="#ffffff", highlightbackground="#1e1e24", troughcolor="#2d2d3a",
            activebackground="#5a5a6e", showvalue=False,
            command=lambda val: self.on_slider_ui_update("interval", val, self.str_interval, self.entry_int)
        )
        self.slider_int.set(init_interval)
        self.slider_int.grid(row=0, column=1, padx=(10, 5), sticky="ew")

        # number entry box
        self.entry_int = tk.Entry(container, textvariable=self.str_interval, width=6, bg="#2d2d3a", fg="#ffffff",
                                  insertbackground="white", bd=0, font=("Consolas", 10, "bold"), justify="center")
        self.entry_int.grid(row=0, column=2, padx=5, sticky="e")
        self.entry_int.bind("<Return>",
                            lambda e: self.on_text_entry_commit("interval", self.str_interval, self.slider_int,
                                                                (0.05, 5.0)))
        self.entry_int.bind("<FocusOut>",
                            lambda e: self.on_text_entry_commit("interval", self.str_interval, self.slider_int,
                                                                (0.05, 5.0)))

        # --- CONTROLLER 2: Autoplay Slider Row ---
        ttk.Label(container, text="Autoplay (s):").grid(row=1, column=0, sticky="w", pady=6)

        self.slider_auto = tk.Scale(
            container, from_=0.1, to=10.0, resolution=0.1, orient="horizontal",
            bg="#1e1e24", fg="#ffffff", highlightbackground="#1e1e24", troughcolor="#2d2d3a",
            activebackground="#5a5a6e", showvalue=False,
            command=lambda val: self.on_slider_ui_update("autoplay_interval", val, self.str_autoplay, self.entry_auto)
        )
        self.slider_auto.set(init_autoplay)
        self.slider_auto.grid(row=1, column=1, padx=(10, 5), sticky="ew")

        self.entry_auto = tk.Entry(container, textvariable=self.str_autoplay, width=6, bg="#2d2d3a", fg="#ffffff",
                                   insertbackground="white", bd=0, font=("Consolas", 10, "bold"), justify="center")
        self.entry_auto.grid(row=1, column=2, padx=5, sticky="e")
        self.entry_auto.bind("<Return>", lambda e: self.on_text_entry_commit("autoplay_interval", self.str_autoplay,
                                                                             self.slider_auto, (0.1, 10.0)))
        self.entry_auto.bind("<FocusOut>", lambda e: self.on_text_entry_commit("autoplay_interval", self.str_autoplay,
                                                                               self.slider_auto, (0.1, 10.0)))

        # --- CONTROLLER 3: Running Toggle Button Row ---
        ttk.Label(container, text="System Loop:").grid(row=2, column=0, sticky="w", pady=12)

        self.btn_running_toggle = ttk.Button(container, style="Running.TButton", command=lambda: self.on_ui_toggle_press("running"))
        self.btn_running_toggle.grid(row=2, column=1, columnspan=2, sticky="ew", padx=10, pady=6)
        self.refresh_running_button_view()

        container.columnconfigure(1, weight=1)

        # --- CONTROLLER 4: Autoplay Toggle Button Row ---
        ttk.Label(container, text="Autoplay:").grid(row=3, column=0, sticky="w", pady=12)

        self.btn_autoplay_toggle = ttk.Button(container, style="Autoplay.TButton", command=lambda: self.on_ui_toggle_press("autoplay"))
        self.btn_autoplay_toggle.grid(row=3, column=1, columnspan=2, sticky="ew", padx=10, pady=6)
        self.refresh_autoplay_button_view()

        container.columnconfigure(1, weight=1)

        # --- CONTROLLER 5: Testing Mode Toggle + Reset Row ---
        ttk.Label(container, text="Testing Mode:").grid(row=4, column=0, sticky="w", pady=12)

        self.btn_testing_toggle = ttk.Button(container, style="Testing.TButton", command=self.on_testing_toggle)
        self.btn_testing_toggle.grid(row=4, column=1, sticky="ew", padx=(10, 5), pady=6)

        self.btn_testing_reset = ttk.Button(container, text="RESET", width=7, style="TestReset.TButton",
                                            command=self.on_testing_reset)
        self.btn_testing_reset.grid(row=4, column=2, padx=5, pady=6, sticky="e")
        self.refresh_testing_button_view()

        # --- CONTROLLER 6: TTS Engine Selector Row ---
        ttk.Label(container, text="Voice Engine:").grid(row=5, column=0, sticky="w", pady=6)

        from voice_engine import VoiceAPI
        self.str_tts_api = tk.StringVar(value=VoiceAPI(config.active_tts_api).value)
        self.combo_tts = ttk.Combobox(container, textvariable=self.str_tts_api, state="readonly",
                                      values=[api.value for api in VoiceAPI])
        self.combo_tts.bind("<<ComboboxSelected>>", lambda e: self.on_tts_api_change(self.str_tts_api.get()))
        self.combo_tts.grid(row=5, column=1, columnspan=2, sticky="ew", padx=10, pady=6)

        # --- CONTROLLER 7: Name Required Toggle Row ---
        ttk.Label(container, text="Name Region:").grid(row=6, column=0, sticky="w", pady=6)

        self.btn_name_required = ttk.Button(container, style="NameReq.TButton", command=self.on_name_required_toggle)
        self.btn_name_required.grid(row=6, column=1, columnspan=2, sticky="ew", padx=10, pady=6)
        self.refresh_name_required_button_view()

        # --- CONTROLLER 8: Downscaling Toggle Row ---
        ttk.Label(container, text="Image Downscaling:").grid(row=7, column=0, sticky="w", pady=6)

        self.btn_downscaling = ttk.Button(container, style="Downscale.TButton", command=self.on_downscaling_toggle)
        self.btn_downscaling.grid(row=7, column=1, columnspan=2, sticky="ew", padx=10, pady=6)
        self.refresh_downscaling_button_view()

        # --- CONTROLLER 9: Queue Row (live sizes + controls) ---
        ttk.Label(container, text="Queue:").grid(row=8, column=0, sticky="w", pady=6)

        self.lbl_queue = ttk.Label(container, text="DL 0 | OCR 0 | AUD 0 | played 0")
        self.lbl_queue.grid(row=8, column=1, columnspan=2, sticky="w", padx=10)

        self.btn_play_pause = ttk.Button(container, style="PlayPause.TButton", command=self.on_play_pause_toggle)
        self.btn_play_pause.grid(row=9, column=0, sticky="ew", padx=(10, 5), pady=6)
        self.btn_skip = ttk.Button(container, text="SKIP", style="TestReset.TButton", command=self.on_skip)
        self.btn_skip.grid(row=9, column=1, sticky="ew", padx=5, pady=6)
        self.btn_clear = ttk.Button(container, text="CLEAR", style="TestReset.TButton", command=self.on_clear)
        self.btn_clear.grid(row=9, column=2, sticky="ew", padx=10, pady=6)
        self.refresh_play_pause_button_view()

        # --- CONTROLLER 10: Rescan Row ---
        self.btn_rescan = ttk.Button(container, text="RESCAN", style="Rescan.TButton", command=self.on_rescan)
        self.btn_rescan.grid(row=10, column=0, columnspan=3, sticky="ew", pady=(12, 6))

        # --- Window resize from corner ---
        # pack the grip before the body so it keeps its corner space when resized
        self.grip = tk.Label(self.root, text="◢", bg="#1e1e24", fg="#3e3e4a", font=("Segoe UI", 8), cursor="size_nw_se")
        self.grip.pack(side="bottom", anchor="se")
        self.grip.bind("<Button-1>", self.start_resize_drag)
        self.grip.bind("<B1-Motion>", self.execute_resize_drag)

        self.root.bind("<Escape>", lambda e: self.close())

        # start the live queue counter refresh (self-rescheduling)
        self.root.after(500, self.refresh_queue_view)

        # fit the window to the finished layout so every row (incl. RESCAN) is visible
        self.root.update_idletasks()
        window_height = max(self.root.winfo_reqheight(), 300)
        self.root.geometry(f"{window_width}x{window_height}+{x_coord}+{y_coord}")
        self.root.minsize(380, window_height)

        # hide popup window until popup hotkey pressed
        self.root.withdraw()

    def show(self) -> None:
        root = self.root
        if root is None:
            return
        if not self.is_open:
            self.is_open = True
            root.after(0, self._safe_show)
        else:
            root.after(0, lambda: (root.lift(), root.focus_force()))

            # toggle close
            if self.is_open:
                self.close()

    def _safe_show(self) -> None:
        if self.root is None:
            return
        self.refresh_testing_button_view()
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def on_slider_ui_update(self, key: str, val: str, target_str_var: tk.StringVar, tracking_entry: tk.Entry) -> None:
        if self.root is None:
            return

        # TODO only update on slider finish drag? instead of every frame

        if self.root.focus_get() != tracking_entry:
            float_val = float(val)
            target_str_var.set(f"{float_val:.2f}")

            print(f"SLIDER UPDATE: key: {key}, val: {val}")
            # TODO make live updating saved settings/config optional or ask to confirm or revert it to original at close?, easy back to default or original settings button
            config.update(key.upper(), float_val)

    def on_text_entry_commit(self, key: str, tracking_str_var: tk.StringVar, slider_widget: tk.Scale, bounds: tuple[float, float]) -> None:
        if self.root is None:
            return
        try:
            raw_val = float(tracking_str_var.get())
            clamped_val = max(bounds[0], min(raw_val, bounds[1]))

            tracking_str_var.set(f"{clamped_val:.2f}")
            slider_widget.set(clamped_val)
            config.update(key.upper(), clamped_val)
        except ValueError:
            current_stable_value = float(getattr(config, key))
            tracking_str_var.set(f"{current_stable_value:.2f}")
        self.root.focus_set()

    def on_ui_toggle_press(self, key: str) -> None:
        # no need to store such values in json
        # current_state = bool(config.get("running"))
        # new_state = not current_state
        # config.update("running", new_state)

        val = config.__getattribute__(key)
        config.__setattr__(key, not val)
        # config.running = not config.running

        if key == "running":
            self.refresh_running_button_view()
        elif key == "autoplay":
            self.refresh_autoplay_button_view()

    def refresh_running_button_view(self) -> None:
        if self.style is None:
            return

        if config.running:
            self.btn_running_toggle.config(text="RUNNING / ACTIVE")
            self.style.configure("Running.TButton", background="#2e7d32", foreground="#ffffff")
        else:
            print("CHANGE BUTTON COLOR")
            self.btn_running_toggle.config(text="STOPPED / INACTIVE")
            self.style.configure("Running.TButton", background="#c62828", foreground="#ffffff")

        # keep the PLAY/PAUSE button in sync with config.running
        self.refresh_play_pause_button_view()

    def refresh_autoplay_button_view(self) -> None:
        if self.style is None:
            return

        if config.autoplay:
            self.btn_autoplay_toggle.config(text="AUTOPLAY ON")
            self.style.configure("Autoplay.TButton", background="#2e7d32", foreground="#ffffff")
        else:
            self.btn_autoplay_toggle.config(text="AUTOPLAY OFF")
            self.style.configure("Autoplay.TButton", background="#c62828", foreground="#ffffff")

    def on_testing_toggle(self):
        with config.testing_lock:
            config.testing = not config.testing
            config.tested = False
        self.refresh_testing_button_view()

    def on_testing_reset(self):
        # allow the next OCR scan to send again without leaving testing mode
        with config.testing_lock:
            config.tested = False
        print("Testing limit reset")

    def on_tts_api_change(self, api: str) -> None:
        from voice_engine import VoiceAPI, set_tts_api
        try:
            set_tts_api(VoiceAPI(api))
        except Exception as e:
            print(f"[Popup] TTS switch failed: {e}")
            self.str_tts_api.set(VoiceAPI(config.active_tts_api).value)

    def on_name_required_toggle(self) -> None:
        # button means "name required"; config stores the inverse (name_optional)
        config.name_optional = not config.name_optional
        config.update("NAME_OPTIONAL", config.name_optional)
        self.refresh_name_required_button_view()

    def refresh_name_required_button_view(self) -> None:
        if self.style is None:
            return

        if config.name_optional:
            self.btn_name_required.config(text="NAME OPTIONAL")
            self.style.configure("NameReq.TButton", background="#4a4a5a", foreground="#ffffff")
        else:
            self.btn_name_required.config(text="NAME REQUIRED")
            self.style.configure("NameReq.TButton", background="#b26a00", foreground="#ffffff")

    def on_skip(self) -> None:
        from queue_handler import q
        q.skip()

    def on_play_pause_toggle(self) -> None:
        from queue_handler import q
        # pause/resume only the audio playback; System Loop keeps the pipeline running
        if q.audio_player.paused:
            q.resume()
        else:
            q.pause()
        self.refresh_play_pause_button_view()

    def refresh_play_pause_button_view(self) -> None:
        if self.style is None or not hasattr(self, "btn_play_pause"):
            return
        from queue_handler import q

        if q.audio_player.paused:
            self.btn_play_pause.config(text="PLAY")
            self.style.configure("PlayPause.TButton", background="#2e7d32", foreground="#ffffff")
        else:
            self.btn_play_pause.config(text="PAUSE")
            self.style.configure("PlayPause.TButton", background="#c62828", foreground="#ffffff")

    def on_clear(self) -> None:
        from queue_handler import q
        q.clear()
        self.refresh_queue_view()

    def refresh_queue_view(self) -> None:
        if self.root is None:
            return
        # only tick while the popup is visible: a mid-drag label repaint causes the stutter
        if not self.is_open:
            self.root.after(500, self.refresh_queue_view)
            return
        from queue_handler import q
        text = (f"DL {q.download_queue.qsize()} | OCR {q.ocr_queue.qsize()} | "
                f"AUD {q.audio_player.qsize} | played {q.audio_played_counter}")
        # skip the config call when nothing changed so no repaint is triggered
        if self.lbl_queue.cget("text") != text:
            self.lbl_queue.config(text=text)
        # keep the counters live while the window is open
        self.root.after(500, self.refresh_queue_view)

    def on_downscaling_toggle(self) -> None:
        config.downscaling = not config.downscaling
        config.update("DOWNSCALING", config.downscaling)
        self.refresh_downscaling_button_view()

    def refresh_downscaling_button_view(self) -> None:
        if self.style is None:
            return

        if config.downscaling:
            self.btn_downscaling.config(text="ON")
            self.style.configure("Downscale.TButton", background="#2e7d32", foreground="#ffffff")
        else:
            self.btn_downscaling.config(text="OFF")
            self.style.configure("Downscale.TButton", background="#4a4a5a", foreground="#ffffff")

    def on_rescan(self) -> None:
        # manual rescan of the current target window; runs the same path as a left click
        import ocr
        print("[Popup] RESCAN pressed")
        if config.target_window is None:
            print("[Popup] RESCAN: no target window set")
            return
        # a manual rescan forces a scan even when the testing budget is spent
        with config.testing_lock:
            config.tested = False
        ocr.start_processing(config.target_window)

    def refresh_testing_button_view(self):
        if self.style is None:
            return

        with config.testing_lock:
            testing = config.testing

        if testing:
            self.btn_testing_toggle.config(text="TESTING ON (1 SEND)")
            self.style.configure("Testing.TButton", background="#b26a00", foreground="#ffffff")
        else:
            self.btn_testing_toggle.config(text="TESTING OFF")
            self.style.configure("Testing.TButton", background="#4a4a5a", foreground="#ffffff")

    # --- Frame Windows Mechanics ---
    def start_window_drag(self, event: tk.Event[tk.Misc]) -> None:
        # capture pointer and window positions once; re-reading winfo_x() per event lags
        # behind queued geometry() moves and makes the window accelerate and fly away
        self.drag_start_x = event.x_root
        self.drag_start_y = event.y_root
        self.drag_start_wx = self.root.winfo_x()
        self.drag_start_wy = self.root.winfo_y()

    def execute_window_drag(self, event: tk.Event[tk.Misc]) -> None:
        if self.root is None:
            return
        x = self.drag_start_wx + (event.x_root - self.drag_start_x)
        y = self.drag_start_wy + (event.y_root - self.drag_start_y)
        self.root.geometry(f"+{x}+{y}")

    def start_resize_drag(self, event: tk.Event[tk.Misc]) -> None:
        if self.root is None:
            return
        self.resize_start_width = self.root.winfo_width()
        self.resize_start_height = self.root.winfo_height()
        self.resize_mouse_x = event.x_root
        self.resize_mouse_y = event.y_root

    def execute_resize_drag(self, event: tk.Event[tk.Misc]) -> None:
        if self.root is None:
            return
        delta_w = event.x_root - self.resize_mouse_x
        delta_h = event.y_root - self.resize_mouse_y
        new_w = max(self.root.minsize()[0], self.resize_start_width + delta_w)
        new_h = max(self.root.minsize()[1], self.resize_start_height + delta_h)
        self.root.geometry(f"{new_w}x{new_h}+{self.root.winfo_x()}+{self.root.winfo_y()}")

    def close(self) -> None:
        if self.root:
            # hide instead of closing/killing it
            self.root.withdraw()
        self.is_open = False

    def bind_hotkey(self) -> None:
        # call only once the Tk mainloop is running, otherwise show() hits root.after too early
        keyboard.add_hotkey(self.keybind, self.show)

def set_popup() -> LiveControlPanel:
    # build panel and return it to main thread so it owns the TK mainloop
    panel_manager = LiveControlPanel()
    panel_manager.build_ui()

    config.popup = panel_manager  # pass popup to config for easy global access

    return panel_manager
