from __future__ import annotations

import tkinter as tk

from config_handler import config
from profiler import profiler


# TODO fix snipping being buggy for fullscreen programs? or other issues
# Root cause: overrideredirect + topmost still loses to fullscreen exclusive
# apps (games, some browsers) — the overlay simply never renders on top of them.

# Creates a translucent overlay that fits exactly over the target window and
# lets the user drag out an area to scan. Selection is returned relative to
# the window's top-left, matching Window.get_capture_region().
class SnippingSelector:
    MIN_SELECTION = 8  # drags smaller than this are treated as accidental clicks

    def __init__(self, left: int, top: int, width: int, height: int) -> None:
        self.root = tk.Tk()
        self.root.withdraw()  # stay hidden until geometry is final, avoids a flash in the screen corner

        # force tkinter to fit exactly over the target window
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes('-alpha', 0.3)  # opacity
        self.root.geometry(f"{width}x{height}+{left}+{top}")
        self.requested = (left, top, width, height)

        self.canvas = tk.Canvas(self.root, cursor="cross", bg="grey")
        self.canvas.pack(fill="both", expand=True)

        self.start_x = self.start_y = 0
        self.rect: int | None = None
        self.coords: dict[str, int] | None = None

        self.canvas.bind("<ButtonPress-1>", self.on_start)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_end)
        self.root.bind("<Escape>", self.on_cancel)

    # set starting point of area and draw box
    def on_start(self, event: tk.Event[tk.Misc]) -> None:
        self.start_x, self.start_y = event.x, event.y
        self.rect = self.canvas.create_rectangle(self.start_x, self.start_y, 1, 1, outline='red', width=2)

    # drag box/area
    def on_drag(self, event: tk.Event[tk.Misc]) -> None:
        if self.rect is None:
            return
        self.canvas.coords(self.rect, self.start_x, self.start_y, event.x, event.y)

    def on_end(self, event: tk.Event[tk.Misc]) -> None:
        # calculate relative top-left and bottom-right
        x1, y1 = min(self.start_x, event.x), min(self.start_y, event.y)
        x2, y2 = max(self.start_x, event.x), max(self.start_y, event.y)
        # DEBUG: compare Tk's real placement with the requested window rect (multi-monitor / DPI check)
        print(f"[Snip] requested geometry: {self.requested}, actual root=({self.root.winfo_rootx()},{self.root.winfo_rooty()}) "
              f"size={self.root.winfo_width()}x{self.root.winfo_height()} scaling={self.root.tk.call('tk', 'scaling')}")

        # a click without drag is an accidental cancel, not a 1x1 selection
        if x2 - x1 < self.MIN_SELECTION or y2 - y1 < self.MIN_SELECTION:
            self.coords = None
        else:
            # coords local/relative to the window
            self.coords = {
                'left': x1,
                'top': y1,
                'width': x2 - x1,
                'height': y2 - y1
            }
        self.root.destroy()

    # escape without a valid selection
    def on_cancel(self, event: tk.Event[tk.Misc] | None = None) -> None:
        self.coords = None
        self.root.destroy()

    @profiler.time_profile
    def get_selection(self) -> dict[str, int] | None:
        config.snipping = True
        try:
            self.root.deiconify()  # show the hidden window at its final geometry
            self.root.update_idletasks()
            self.root.mainloop()
        finally:
            config.snipping = False
        return self.coords
