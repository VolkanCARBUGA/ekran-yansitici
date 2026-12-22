"""
Ekrana çizim katmanı — macOS penceresi (ink_overlay.py tarafından alt süreç olarak başlatılır).

Kenarlıksız, saydam, her şeyin üstünde duran ve fare tıklamalarını alttaki pencerelere
geçiren bir NSWindow açar; stdin'den gelen JSON komutlarına göre çizgileri çizer.
stdin kapanınca (sunucu katmanı kapattığında veya sunucu öldüğünde) kendini sonlandırır.
"""

import json
import sys
import threading

from AppKit import (
    NSApplication,
    NSApplicationActivationPolicyAccessory,
    NSBackingStoreBuffered,
    NSBezierPath,
    NSColor,
    NSRoundLineCapStyle,
    NSRoundLineJoinStyle,
    NSScreen,
    NSScreenSaverWindowLevel,
    NSView,
    NSWindow,
    NSWindowCollectionBehaviorCanJoinAllSpaces,
    NSWindowCollectionBehaviorFullScreenAuxiliary,
    NSWindowCollectionBehaviorStationary,
    NSWindowStyleMaskBorderless,
)
from PyObjCTools import AppHelper

# id -> {"color": (r, g, b), "width": float, "points": [(x, y), ...]} (x/y 0..1)
strokes: dict = {}
order: list = []  # geri alma sırası


def parse_color(value: str) -> tuple:
    try:
        v = value.lstrip("#")
        return tuple(int(v[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    except Exception:
        return (1.0, 0.23, 0.19)


class InkView(NSView):
    def isFlipped(self):
        # Üst-sol orijin: tabletten gelen 0..1 koordinatları doğrudan kullanılır
        return True

    def drawRect_(self, rect):
        size = self.bounds().size
        w, h = size.width, size.height
        for sid in order:
            s = strokes.get(sid)
            if not s or not s["points"]:
                continue
            r, g, b = s["color"]
            NSColor.colorWithSRGBRed_green_blue_alpha_(r, g, b, 1.0).set()
            path = NSBezierPath.bezierPath()
            path.setLineWidth_(s["width"])
            path.setLineCapStyle_(NSRoundLineCapStyle)
            path.setLineJoinStyle_(NSRoundLineJoinStyle)
            pts = s["points"]
            path.moveToPoint_((pts[0][0] * w, pts[0][1] * h))
            if len(pts) == 1:
                path.lineToPoint_((pts[0][0] * w + 0.01, pts[0][1] * h))
            for x, y in pts[1:]:
                path.lineToPoint_((x * w, y * h))
            path.stroke()


class Overlay:
    def __init__(self):
        self.window = None
        self.view = None

    def set_bounds(self, left, top, width, height):
        # CoreGraphics koordinatları üst-sol, Cocoa'nınkiler ana ekranın alt-solu orijinlidir
        main_h = NSScreen.screens()[0].frame().size.height
        frame = ((left, main_h - (top + height)), (width, height))
        if self.window is None:
            self.window = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
                frame, NSWindowStyleMaskBorderless, NSBackingStoreBuffered, False
            )
            self.window.setOpaque_(False)
            self.window.setBackgroundColor_(NSColor.clearColor())
            self.window.setHasShadow_(False)
            self.window.setIgnoresMouseEvents_(True)
            self.window.setLevel_(NSScreenSaverWindowLevel)
            self.window.setCollectionBehavior_(
                NSWindowCollectionBehaviorCanJoinAllSpaces
                | NSWindowCollectionBehaviorStationary
                | NSWindowCollectionBehaviorFullScreenAuxiliary
            )
            self.view = InkView.alloc().initWithFrame_(((0, 0), (width, height)))
            self.window.setContentView_(self.view)
            self.window.orderFrontRegardless()
        else:
            self.window.setFrame_display_(frame, True)
        self.redraw()

    def redraw(self):
        if self.view is not None:
            self.view.setNeedsDisplay_(True)

    def handle(self, msg: dict):
        op = msg.get("op")
        if op == "bounds":
            self.set_bounds(msg["left"], msg["top"], msg["width"], msg["height"])
            return
        if op == "start":
            sid = msg.get("id")
            strokes[sid] = {
                "color": parse_color(msg.get("color", "#ff3b30")),
                "width": float(msg.get("width", 4)),
                "points": [(float(msg["x"]), float(msg["y"]))],
            }
            order.append(sid)
        elif op == "point":
            s = strokes.get(msg.get("id"))
            if s:
                s["points"].extend((float(x), float(y)) for x, y in msg.get("pts", []))
        elif op == "undo":
            if order:
                strokes.pop(order.pop(), None)
        elif op == "clear":
            strokes.clear()
            order.clear()
        self.redraw()


def read_stdin(overlay: Overlay):
    for line in sys.stdin:
        try:
            msg = json.loads(line)
        except Exception:
            continue
        AppHelper.callAfter(overlay.handle, msg)
    AppHelper.callAfter(AppHelper.stopEventLoop)


def main():
    app = NSApplication.sharedApplication()
    # Dock simgesi ve menü çubuğu olmadan çalış, odağı çalma
    app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)
    overlay = Overlay()
    threading.Thread(target=read_stdin, args=(overlay,), daemon=True).start()
    AppHelper.runEventLoop(installInterrupt=False)


if __name__ == "__main__":
    main()
