"""
Ekrana çizim katmanı — Windows penceresi (ink_overlay.py tarafından alt süreç olarak başlatılır).

tkinter ile kenarlıksız, her şeyin üstünde duran bir pencere açar. Tek bir renk saydam
yapılır (-transparentcolor) ve pencereye WS_EX_TRANSPARENT verilerek tıklamaların alttaki
pencerelere geçmesi sağlanır. stdin kapanınca kendini sonlandırır.
"""

import ctypes
import json
import queue
import sys
import threading
import tkinter as tk

KEY_COLOR = "#010203"  # saydam yapılan arka plan rengi
GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000


def enable_dpi_awareness():
    # Sunucuyla aynı fiziksel piksel koordinatlarını kullanmak için
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        return
    except Exception:
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass


class Overlay:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.canvas = tk.Canvas(root, bg=KEY_COLOR, highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        self.size = (1, 1)
        # id -> {"color", "width", "last": (x, y), "items": [...]}
        self.strokes: dict = {}
        self.order: list = []

    def make_click_through(self):
        self.root.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id())
        style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        ctypes.windll.user32.SetWindowLongW(
            hwnd, GWL_EXSTYLE, style | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
        )

    def _px(self, x: float, y: float) -> tuple:
        return (float(x) * self.size[0], float(y) * self.size[1])

    def handle(self, msg: dict):
        op = msg.get("op")
        if op == "bounds":
            w, h = int(msg["width"]), int(msg["height"])
            self.size = (w, h)
            self.root.geometry(f"{w}x{h}+{int(msg['left'])}+{int(msg['top'])}")
            self.root.deiconify()
            self.root.attributes("-topmost", True)
        elif op == "start":
            sid = msg.get("id")
            x, y = self._px(msg["x"], msg["y"])
            width = float(msg.get("width", 4))
            color = msg.get("color", "#ff3b30")
            r = width / 2
            dot = self.canvas.create_oval(x - r, y - r, x + r, y + r, fill=color, outline="")
            self.strokes[sid] = {"color": color, "width": width, "last": (x, y), "items": [dot]}
            self.order.append(sid)
        elif op == "point":
            s = self.strokes.get(msg.get("id"))
            if s:
                for px, py in msg.get("pts", []):
                    x, y = self._px(px, py)
                    s["items"].append(self.canvas.create_line(
                        *s["last"], x, y, fill=s["color"], width=s["width"],
                        capstyle=tk.ROUND, joinstyle=tk.ROUND,
                    ))
                    s["last"] = (x, y)
        elif op == "undo":
            if self.order:
                s = self.strokes.pop(self.order.pop(), None)
                for item in (s or {}).get("items", []):
                    self.canvas.delete(item)
        elif op == "clear":
            self.canvas.delete("all")
            self.strokes.clear()
            self.order.clear()


def main():
    enable_dpi_awareness()
    root = tk.Tk()
    root.withdraw()
    root.overrideredirect(True)
    root.configure(bg=KEY_COLOR)
    root.attributes("-transparentcolor", KEY_COLOR)
    root.attributes("-topmost", True)
    overlay = Overlay(root)
    overlay.make_click_through()

    commands: queue.Queue = queue.Queue()  # None = stdin kapandı, çık

    def read_stdin():
        for line in sys.stdin:
            try:
                commands.put(json.loads(line))
            except Exception:
                continue
        commands.put(None)

    def poll():
        try:
            while True:
                msg = commands.get_nowait()
                if msg is None:
                    root.destroy()
                    return
                overlay.handle(msg)
        except queue.Empty:
            pass
        root.after(12, poll)

    threading.Thread(target=read_stdin, daemon=True).start()
    root.after(12, poll)
    root.mainloop()


if __name__ == "__main__":
    main()
