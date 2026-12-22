"""
macOS platform katmanı — CoreGraphics (ctypes) ile fare/dokunmatik olayları,
ekran listesi, ana ekran değiştirme, Erişilebilirlik izni ve uyku engelleme.
"""

import ctypes
import subprocess
import time
from typing import Optional


class _CGPoint(ctypes.Structure):
    _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double)]


class _CGSize(ctypes.Structure):
    _fields_ = [("w", ctypes.c_double), ("h", ctypes.c_double)]


class _CGRect(ctypes.Structure):
    _fields_ = [("origin", _CGPoint), ("size", _CGSize)]


class MacController:
    """Saf macOS CoreGraphics (CGEvent) fare, ekran listesi/ana ekran ve uyku engelleme denetleyicisi."""

    kCGHIDEventTap = 0
    kCGEventLeftMouseDown = 1
    kCGEventLeftMouseUp = 2
    kCGEventRightMouseDown = 3
    kCGEventRightMouseUp = 4
    kCGEventMouseMoved = 5
    kCGEventLeftMouseDragged = 6
    kCGEventRightMouseDragged = 7
    kCGMouseButtonLeft = 0
    kCGMouseButtonRight = 1
    kCGMouseEventNumber = 0
    kCGMouseEventClickState = 1
    kCGMouseEventDeltaX = 4
    kCGMouseEventDeltaY = 5
    kCGScrollEventUnitLine = 1

    def __init__(self):
        self.cg = ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
        self.cg.CGMainDisplayID.restype = ctypes.c_uint32
        self.cg.CGDisplayIsBuiltin.argtypes = [ctypes.c_uint32]
        self.cg.CGDisplayIsBuiltin.restype = ctypes.c_uint32
        self.cg.CGGetOnlineDisplayList.argtypes = [
            ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32), ctypes.POINTER(ctypes.c_uint32)
        ]
        self.cg.CGDisplayBounds.argtypes = [ctypes.c_uint32]
        self.cg.CGDisplayBounds.restype = _CGRect
        self.cg.CGEventCreate.argtypes = [ctypes.c_void_p]
        self.cg.CGEventCreate.restype = ctypes.c_void_p
        self.cg.CGEventGetLocation.argtypes = [ctypes.c_void_p]
        self.cg.CGEventGetLocation.restype = _CGPoint
        self.cg.CGEventCreateMouseEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint32, _CGPoint, ctypes.c_uint32]
        self.cg.CGEventCreateMouseEvent.restype = ctypes.c_void_p
        self.cg.CGEventSetIntegerValueField.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int64]
        self.cg.CGEventCreateScrollWheelEvent.argtypes = [
            ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_int32, ctypes.c_int32
        ]
        self.cg.CGEventCreateScrollWheelEvent.restype = ctypes.c_void_p
        self.cg.CGEventPost.argtypes = [ctypes.c_uint32, ctypes.c_void_p]
        self.cg.CFRelease.argtypes = [ctypes.c_void_p]
        self.cg.CGBeginDisplayConfiguration.argtypes = [ctypes.POINTER(ctypes.c_void_p)]
        self.cg.CGBeginDisplayConfiguration.restype = ctypes.c_int32
        self.cg.CGConfigureDisplayOrigin.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int32, ctypes.c_int32]
        self.cg.CGConfigureDisplayOrigin.restype = ctypes.c_int32
        self.cg.CGConfigureDisplayMirrorOfDisplay.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32]
        self.cg.CGConfigureDisplayMirrorOfDisplay.restype = ctypes.c_int32
        self.cg.CGDisplayMirrorsDisplay.argtypes = [ctypes.c_uint32]
        self.cg.CGDisplayMirrorsDisplay.restype = ctypes.c_uint32
        self.cg.CGCompleteDisplayConfiguration.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        self.cg.CGCompleteDisplayConfiguration.restype = ctypes.c_int32
        self.cg.CGCancelDisplayConfiguration.argtypes = [ctypes.c_void_p]
        self.cg.CGCancelDisplayConfiguration.restype = ctypes.c_int32
        self.cg.CGEventSetType.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        self.cg.CGEventSetLocation.argtypes = [ctypes.c_void_p, _CGPoint]
        self.cg.CGEventSetDoubleValueField.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_double]

        self._left_down = False
        self._right_down = False
        self._event_num = 1
        self._last_x = 0.0
        self._last_y = 0.0
        self._caffeinate_proc: Optional[subprocess.Popen] = None
        self._pen_in_proximity = False
        self._vdisplay = None  # CGVirtualDisplay nesnesi; referans bırakılınca ekran kaybolur
        self._vdisplay_id: Optional[int] = None

    def get_all_displays(self) -> list[dict]:
        """macOS çevrimiçi ekranlarını listeler (Yerleşik Mac ekranı her zaman 1. sıradadır)."""
        ids = (ctypes.c_uint32 * 8)()
        cnt = ctypes.c_uint32(0)
        self.cg.CGGetOnlineDisplayList(8, ids, ctypes.byref(cnt))
        main_id = self.cg.CGMainDisplayID()
        items = []
        for i in range(cnt.value):
            did = int(ids[i])
            b = self.cg.CGDisplayBounds(did)
            items.append({
                "id": did,
                "builtin": bool(self.cg.CGDisplayIsBuiltin(did)),
                "virtual": did == self._vdisplay_id,
                "is_main": did == main_id,
                "mirrors": int(self.cg.CGDisplayMirrorsDisplay(did)),
                "left": int(b.origin.x),
                "top": int(b.origin.y),
                "width": int(b.size.w),
                "height": int(b.size.h),
            })
        items.sort(key=lambda d: (0 if d["builtin"] else 1, 0 if d["is_main"] else 1, d["id"]))
        return items

    def _ensure_sane_display_mode(self, display_id: int):
        """macOS nadiren bir harici monitörü 1x1 moduna düşürürse geçerli bir çözünürlüğe kurtarır."""
        b = self.cg.CGDisplayBounds(display_id)
        if b.size.w > 16 and b.size.h > 16:
            return
        try:
            import Quartz
            modes = Quartz.CGDisplayCopyAllDisplayModes(display_id, None) or []
            usable = [
                m for m in modes
                if Quartz.CGDisplayModeGetWidth(m) >= 800 and Quartz.CGDisplayModeGetHeight(m) >= 600
            ]
            if not usable:
                return
            preferred = next(
                (m for m in usable if Quartz.CGDisplayModeGetWidth(m) == 1920
                 and Quartz.CGDisplayModeGetHeight(m) == 1080
                 and round(Quartz.CGDisplayModeGetRefreshRate(m) or 60) >= 59),
                None,
            )
            if preferred is None:
                preferred = max(
                    usable,
                    key=lambda m: (
                        Quartz.CGDisplayModeGetWidth(m) * Quartz.CGDisplayModeGetHeight(m),
                        Quartz.CGDisplayModeGetRefreshRate(m) or 0.0,
                    ),
                )
            Quartz.CGDisplaySetDisplayMode(display_id, preferred, None)
        except Exception:
            pass

    def mirror_display(self, slave_id: int, master_id: int) -> bool:
        """slave_id (kırık yerleşik ekran) ekranını master_id (harici monitör) üzerine yansıtır.

        Böylece macOS yalnızca harici monitörü tek ana ekran olarak görür; imleç ve pencereler
        görünmeyen kırık ekrana kaçmaz. Oturum bazlı (kCGConfigureForSession) uygulanır.
        """
        displays = self.get_all_displays()
        slave = next((d for d in displays if d["id"] == slave_id), None)
        master = next((d for d in displays if d["id"] == master_id), None)
        if slave is None or master is None:
            return False
        if slave.get("mirrors", 0) == master_id and master["is_main"]:
            return False

        if master.get("mirrors", 0) != 0:
            self.unmirror_display(master_id)
            displays = self.get_all_displays()
            master = next((d for d in displays if d["id"] == master_id), None)
            if master is None:
                return False

        config = ctypes.c_void_p()
        if self.cg.CGBeginDisplayConfiguration(ctypes.byref(config)) != 0:
            return False
        dx, dy = master["left"], master["top"]
        for d in displays:
            if d["id"] == slave_id:
                continue
            if self.cg.CGConfigureDisplayOrigin(config, d["id"], d["left"] - dx, d["top"] - dy) != 0:
                self.cg.CGCancelDisplayConfiguration(config)
                return False
        if self.cg.CGConfigureDisplayMirrorOfDisplay(config, slave_id, master_id) != 0:
            self.cg.CGCancelDisplayConfiguration(config)
            return False
        kCGConfigureForSession = 1
        ok = self.cg.CGCompleteDisplayConfiguration(config, kCGConfigureForSession) == 0
        if ok:
            self._ensure_sane_display_mode(master_id)
        return ok

    def unmirror_display(self, display_id: int) -> bool:
        """Verilen ekranın yansıtmasını çözer (bağımsız ekran yapar)."""
        if self.cg.CGDisplayMirrorsDisplay(display_id) == 0:
            return False
        config = ctypes.c_void_p()
        if self.cg.CGBeginDisplayConfiguration(ctypes.byref(config)) != 0:
            return False
        if self.cg.CGConfigureDisplayMirrorOfDisplay(config, display_id, 0) != 0:
            self.cg.CGCancelDisplayConfiguration(config)
            return False
        kCGConfigureForSession = 1
        return self.cg.CGCompleteDisplayConfiguration(config, kCGConfigureForSession) == 0

    @staticmethod
    def _compute_secondary_origin(main_d: dict, sec_d: dict, saved_layout: Optional[dict]) -> tuple[int, int]:
        """İkinci ekranın ana ekrana göre (x, y) konumunu hesaplar.

        Kayıtlı kullanıcı yerleşimi yoksa varsayılan olarak ana ekranın TAM ÜSTÜNE ortalar.
        Kullanıcı Sistem Ayarları → Ekranlar'dan yerleşimi değiştirdiyse kayıtlı konumu korur.
        """
        bw, bh = main_d["width"], main_d["height"]
        ew, eh = sec_d["width"], sec_d["height"]
        default_x = (bw - ew) // 2
        default_y = -eh
        if not isinstance(saved_layout, dict) or "x" not in saved_layout or "y" not in saved_layout:
            return default_x, default_y
        try:
            sx = int(saved_layout["x"])
            sy = int(saved_layout["y"])
            old_ew = int(saved_layout.get("ext_w", ew))
            old_eh = int(saved_layout.get("ext_h", eh))
            old_bw = int(saved_layout.get("builtin_w", bw))
            old_bh = int(saved_layout.get("builtin_h", bh))
        except Exception:
            return default_x, default_y
        if (old_ew, old_eh, old_bw, old_bh) == (ew, eh, bw, bh):
            return sx, sy
        # Farklı çözünürlüklü bir monitör takıldıysa kullanıcının seçtiği kenarı koru
        if sy <= -old_eh + 20:
            return default_x, -eh
        if sy >= old_bh - 20:
            return (bw - ew) // 2, bh
        if sx >= old_bw - 20:
            return bw, 0
        if sx <= -old_ew + 20:
            return -ew, 0
        return default_x, default_y

    def unmirror_and_arrange(
        self,
        main_id: int,
        secondary_id: int,
        saved_layout: Optional[dict] = None,
    ) -> Optional[dict]:
        """Yansıtmayı çözer, main_id'yi ana ekran (0,0) yapar ve secondary_id'yi konumlandırır.

        Varsayılan konum: secondary_id, main_id'nin tam üstünde ortalanır.
        Başarılı olursa uygulanan yerleşim sözlüğünü döndürür; başarısızsa None.
        """
        kCGConfigureForSession = 1
        displays = self.get_all_displays()
        m_cur = next((d for d in displays if d["id"] == main_id), None)
        s_cur = next((d for d in displays if d["id"] == secondary_id), None)
        if m_cur is None or s_cur is None:
            return None

        # 1) Herhangi bir yansıtma açıksa önce çöz (gerçek çözünürlükleri okuyabilmek için)
        if m_cur.get("mirrors", 0) != 0 or s_cur.get("mirrors", 0) != 0:
            config = ctypes.c_void_p()
            if self.cg.CGBeginDisplayConfiguration(ctypes.byref(config)) != 0:
                return None
            if m_cur.get("mirrors", 0) != 0:
                self.cg.CGConfigureDisplayMirrorOfDisplay(config, main_id, 0)
            if s_cur.get("mirrors", 0) != 0:
                self.cg.CGConfigureDisplayMirrorOfDisplay(config, secondary_id, 0)
            if self.cg.CGCompleteDisplayConfiguration(config, kCGConfigureForSession) != 0:
                return None
            # Yansıtma çözülüp ekran boyutları oturana kadar kısaca bekle
            for _ in range(12):
                if (self.cg.CGDisplayMirrorsDisplay(main_id) == 0
                        and self.cg.CGDisplayMirrorsDisplay(secondary_id) == 0):
                    mb = self.cg.CGDisplayBounds(main_id)
                    sb = self.cg.CGDisplayBounds(secondary_id)
                    if mb.size.w > 16 and sb.size.w > 16:
                        break
                time.sleep(0.05)

        self._ensure_sane_display_mode(main_id)
        self._ensure_sane_display_mode(secondary_id)

        displays = self.get_all_displays()
        main_d = next((d for d in displays if d["id"] == main_id), None)
        sec_d = next((d for d in displays if d["id"] == secondary_id), None)
        if main_d is None or sec_d is None:
            return None

        tx, ty = self._compute_secondary_origin(main_d, sec_d, saved_layout)

        # 2) Zaten tam hedef konumdaysa gereksiz ekran yenilemesi yapma
        need_move = not (main_d["is_main"] and sec_d["left"] == tx and sec_d["top"] == ty)
        if need_move:
            config = ctypes.c_void_p()
            if self.cg.CGBeginDisplayConfiguration(ctypes.byref(config)) != 0:
                return None
            dx, dy = main_d["left"], main_d["top"]
            ok = True
            for d in displays:
                if d["id"] == main_id:
                    nx, ny = 0, 0
                elif d["id"] == secondary_id:
                    nx, ny = tx, ty
                else:
                    nx, ny = d["left"] - dx, d["top"] - dy
                if self.cg.CGConfigureDisplayOrigin(config, d["id"], nx, ny) != 0:
                    ok = False
                    break
            if not ok:
                self.cg.CGCancelDisplayConfiguration(config)
                return None
            if self.cg.CGCompleteDisplayConfiguration(config, kCGConfigureForSession) != 0:
                return None

        # Güncel gerçek konumları oku ve döndür
        displays = self.get_all_displays()
        main_d = next((d for d in displays if d["id"] == main_id), main_d)
        sec_d = next((d for d in displays if d["id"] == secondary_id), sec_d)
        return {
            "x": sec_d["left"] - main_d["left"],
            "y": sec_d["top"] - main_d["top"],
            "ext_w": sec_d["width"],
            "ext_h": sec_d["height"],
            "builtin_w": main_d["width"],
            "builtin_h": main_d["height"],
        }

    def set_main_display(self, target_id: int) -> bool:
        """Verilen ekranı macOS ana ekranı yapar (menü çubuğu + Dock oraya taşınır).

        macOS'ta ana ekran (0,0) orijinindeki ekrandır; tüm ekranlar göreli
        yerleşimleri korunarak hedef ekran orijine gelecek şekilde kaydırılır.
        """
        displays = self.get_all_displays()
        target = next((d for d in displays if d["id"] == target_id), None)
        if target is None or (target["left"] == 0 and target["top"] == 0):
            return False
        dx, dy = target["left"], target["top"]
        config = ctypes.c_void_p()
        if self.cg.CGBeginDisplayConfiguration(ctypes.byref(config)) != 0:
            return False
        for d in displays:
            if self.cg.CGConfigureDisplayOrigin(config, d["id"], d["left"] - dx, d["top"] - dy) != 0:
                self.cg.CGCancelDisplayConfiguration(config)
                return False
        kCGConfigurePermanently = 2
        return self.cg.CGCompleteDisplayConfiguration(config, kCGConfigurePermanently) == 0

    # ------------------------------------------------------ Sanal ekran (genişletme)
    def create_virtual_display(self, width: int, height: int, hidpi: bool = False,
                               place_right: bool = False) -> Optional[int]:
        """Tablet için gerçek bir ek ekran (sanal monitör) oluşturur ve ekran kimliğini döndürür.

        macOS'un özel CGVirtualDisplay sınıfını kullanır (macOS 11+). Ekran, bu nesne
        yaşadığı sürece vardır; destroy_virtual_display() veya süreç kapanınca kaybolur.
        Sabit üretici/seri numarası sayesinde macOS ekranın yerleşimini ve çözünürlüğünü hatırlar.
        place_right: ekranı ana ekranın sağına yerleştirir (yalnızca ilk kurulumda istenir).
        Başarısızsa None döner.
        """
        self.destroy_virtual_display()
        try:
            import objc
            import Quartz
            Descriptor = objc.lookUpClass("CGVirtualDisplayDescriptor")
            VirtualDisplay = objc.lookUpClass("CGVirtualDisplay")
            Settings = objc.lookUpClass("CGVirtualDisplaySettings")
            Mode = objc.lookUpClass("CGVirtualDisplayMode")
        except Exception as e:
            print(f"⚠️  Sanal ekran desteği yok (macOS 11+ ve pyobjc gerekir): {e}")
            return None

        scale = 2 if hidpi else 1
        # Fiziksel boyut ~10,1" tablete göre: macOS bunu yalnızca DPI tahmini için kullanır
        diag_mm = 10.1 * 25.4
        hyp = (width ** 2 + height ** 2) ** 0.5
        desc = Descriptor.alloc().init()
        desc.setName_("Ekran Yansıtıcı Tablet")
        desc.setMaxPixelsWide_(width * scale)
        desc.setMaxPixelsHigh_(height * scale)
        desc.setSizeInMillimeters_((diag_mm * width / hyp, diag_mm * height / hyp))
        desc.setVendorID_(0x4559)
        desc.setProductID_(0x0001)
        desc.setSerialNum_(0x0001)
        display = VirtualDisplay.alloc().initWithDescriptor_(desc)
        if display is None or not display.displayID():
            print("⚠️  Sanal ekran oluşturulamadı")
            return None

        settings = Settings.alloc().init()
        settings.setHiDPI_(1 if hidpi else 0)
        sizes = [(width * 2, height * 2), (width, height)] if hidpi else [(width, height)]
        settings.setModes_([Mode.alloc().initWithWidth_height_refreshRate_(w, h, 60.0) for w, h in sizes])
        if not display.applySettings_(settings):
            print("⚠️  Sanal ekran ayarları uygulanamadı")
            return None

        did = int(display.displayID())
        self._vdisplay = display
        self._vdisplay_id = did

        # Ekran modları birkaç yüz ms içinde hazır olur; istenen modu açıkça seç
        target = None
        for _ in range(20):
            modes = Quartz.CGDisplayCopyAllDisplayModes(did, None) or []
            target = next((m for m in modes if Quartz.CGDisplayModeGetWidth(m) == width
                           and Quartz.CGDisplayModeGetPixelWidth(m) == width * scale), None)
            if target is not None:
                break
            time.sleep(0.1)
        err, config = Quartz.CGBeginDisplayConfiguration(None)
        if err == 0:
            if target is not None:
                Quartz.CGConfigureDisplayWithDisplayMode(config, did, target, None)
            if place_right:
                main = Quartz.CGDisplayBounds(Quartz.CGMainDisplayID())
                Quartz.CGConfigureDisplayOrigin(config, did, int(main.size.width), 0)
            Quartz.CGCompleteDisplayConfiguration(config, Quartz.kCGConfigurePermanently)
        return did

    def destroy_virtual_display(self):
        """Sanal ekranı kaldırır (pencereler macOS tarafından diğer ekranlara taşınır)."""
        self._vdisplay = None
        self._vdisplay_id = None

    def get_display_bounds_by_index(self, index: int = 1) -> tuple[int, int, int, int, int]:
        displays = self.get_all_displays()
        if displays:
            d = displays[max(0, min(len(displays) - 1, index - 1))]
            return (d["id"], d["left"], d["top"], d["width"], d["height"])
        did = self.cg.CGMainDisplayID()
        b = self.cg.CGDisplayBounds(did)
        return (int(did), int(b.origin.x), int(b.origin.y), int(b.size.w), int(b.size.h))

    def get_position(self) -> tuple[float, float]:
        ev = self.cg.CGEventCreate(None)
        if not ev:
            return (0.0, 0.0)
        pt = self.cg.CGEventGetLocation(ev)
        self.cg.CFRelease(ev)
        return (float(pt.x), float(pt.y))

    def _post_mouse(
        self,
        ev_type: int,
        x: float,
        y: float,
        button: int = 0,
        click_state: int = 0,
        event_num: int = 0,
        dx: int = 0,
        dy: int = 0,
    ):
        ev = self.cg.CGEventCreateMouseEvent(None, ev_type, _CGPoint(x, y), button)
        if not ev:
            return
        if event_num > 0:
            self.cg.CGEventSetIntegerValueField(ev, self.kCGMouseEventNumber, event_num)
        if click_state > 0:
            self.cg.CGEventSetIntegerValueField(ev, self.kCGMouseEventClickState, click_state)
        if dx != 0:
            self.cg.CGEventSetIntegerValueField(ev, self.kCGMouseEventDeltaX, dx)
        if dy != 0:
            self.cg.CGEventSetIntegerValueField(ev, self.kCGMouseEventDeltaY, dy)
        self.cg.CGEventPost(self.kCGHIDEventTap, ev)
        self.cg.CFRelease(ev)
        self._last_x = x
        self._last_y = y

    def move(self, x: float, y: float):
        dx = int(round(x - self._last_x))
        dy = int(round(y - self._last_y))
        if self._left_down:
            self._post_mouse(
                self.kCGEventLeftMouseDragged, x, y, self.kCGMouseButtonLeft,
                event_num=self._event_num, dx=dx, dy=dy
            )
        elif self._right_down:
            self._post_mouse(
                self.kCGEventRightMouseDragged, x, y, self.kCGMouseButtonRight,
                event_num=self._event_num, dx=dx, dy=dy
            )
        else:
            self._post_mouse(self.kCGEventMouseMoved, x, y, self.kCGMouseButtonLeft, dx=dx, dy=dy)

    def move_rel(self, dx: float, dy: float):
        cx, cy = self.get_position()
        self.move(cx + dx, cy + dy)

    def down(self, x: Optional[float], y: Optional[float], right: bool = False):
        if x is None or y is None:
            x, y = self.get_position()
        else:
            self._post_mouse(self.kCGEventMouseMoved, x, y, self.kCGMouseButtonLeft)
            time.sleep(0.012)
        self._event_num += 1
        if right:
            self._right_down = True
            self._post_mouse(self.kCGEventRightMouseDown, x, y, self.kCGMouseButtonRight, 1, self._event_num)
        else:
            self._left_down = True
            self._post_mouse(self.kCGEventLeftMouseDown, x, y, self.kCGMouseButtonLeft, 1, self._event_num)
        time.sleep(0.012)

    def up(self, x: Optional[float], y: Optional[float], right: bool = False):
        if x is None or y is None:
            x, y = self.get_position()
        if right:
            self._right_down = False
            self._post_mouse(self.kCGEventRightMouseUp, x, y, self.kCGMouseButtonRight, 1, self._event_num)
        else:
            self._left_down = False
            self._post_mouse(self.kCGEventLeftMouseUp, x, y, self.kCGMouseButtonLeft, 1, self._event_num)

    def click(self, x: Optional[float], y: Optional[float], right: bool = False, count: int = 1):
        if x is None or y is None:
            x, y = self.get_position()
        self._post_mouse(self.kCGEventMouseMoved, x, y, self.kCGMouseButtonLeft)
        time.sleep(0.010)
        btn = self.kCGMouseButtonRight if right else self.kCGMouseButtonLeft
        down_ev = self.kCGEventRightMouseDown if right else self.kCGEventLeftMouseDown
        up_ev = self.kCGEventRightMouseUp if right else self.kCGEventLeftMouseUp
        self._event_num += 1
        for i in range(1, max(1, min(3, count)) + 1):
            self._post_mouse(down_ev, x, y, btn, i, self._event_num)
            time.sleep(0.010)
            self._post_mouse(up_ev, x, y, btn, i, self._event_num)

    def scroll(self, dx: int, dy: int):
        ev = self.cg.CGEventCreateScrollWheelEvent(None, self.kCGScrollEventUnitLine, 2, int(dy), int(dx))
        if ev:
            self.cg.CGEventPost(self.kCGHIDEventTap, ev)

    # ----------------------------------------------------------- Kalem (tablet)
    kCGEventTabletProximity = 24
    kCGMouseEventPressure = 2
    kCGMouseEventSubtype = 7
    kCGEventMouseSubtypeTabletPoint = 1
    kCGTabletEventPointX = 15
    kCGTabletEventPointY = 16
    kCGTabletEventPointPressure = 19
    kCGTabletEventTiltX = 20
    kCGTabletEventTiltY = 21
    kCGTabletEventDeviceID = 24
    kCGTabletProximityEventVendorID = 28
    kCGTabletProximityEventTabletID = 29
    kCGTabletProximityEventPointerID = 30
    kCGTabletProximityEventDeviceID = 31
    kCGTabletProximityEventSystemTabletID = 32
    kCGTabletProximityEventCapabilityMask = 36
    kCGTabletProximityEventPointerType = 37
    kCGTabletProximityEventEnterProximity = 38
    _PEN_DEVICE_ID = 0x45
    # Cihaz kimliği, X/Y, düğmeler, X/Y eğim, basınç
    _PEN_CAPABILITIES = 0x0001 | 0x0002 | 0x0004 | 0x0040 | 0x0080 | 0x0100 | 0x0400

    def _pen_proximity(self, enter: bool, x: float, y: float, eraser: bool = False):
        """Çizim programlarının (Krita, Photoshop vb.) kalemi tanıması için yakınlık olayı gönderir."""
        ev = self.cg.CGEventCreate(None)
        if not ev:
            return
        self.cg.CGEventSetType(ev, self.kCGEventTabletProximity)
        self.cg.CGEventSetLocation(ev, _CGPoint(x, y))
        for field, value in (
            (self.kCGTabletProximityEventVendorID, 0x4559),
            (self.kCGTabletProximityEventTabletID, 1),
            (self.kCGTabletProximityEventPointerID, 1),
            (self.kCGTabletProximityEventDeviceID, self._PEN_DEVICE_ID),
            (self.kCGTabletProximityEventSystemTabletID, 1),
            (self.kCGTabletProximityEventCapabilityMask, self._PEN_CAPABILITIES),
            (self.kCGTabletProximityEventPointerType, 3 if eraser else 1),  # 1=kalem, 3=silgi
            (self.kCGTabletProximityEventEnterProximity, 1 if enter else 0),
        ):
            self.cg.CGEventSetIntegerValueField(ev, field, value)
        self.cg.CGEventPost(self.kCGHIDEventTap, ev)
        self.cg.CFRelease(ev)
        self._pen_in_proximity = enter

    def _post_pen(self, ev_type: int, x: float, y: float, pressure: float, tilt_x: float, tilt_y: float,
                  click_state: int = 0):
        ev = self.cg.CGEventCreateMouseEvent(None, ev_type, _CGPoint(x, y), self.kCGMouseButtonLeft)
        if not ev:
            return
        if click_state:
            self.cg.CGEventSetIntegerValueField(ev, self.kCGMouseEventNumber, self._event_num)
            self.cg.CGEventSetIntegerValueField(ev, self.kCGMouseEventClickState, click_state)
        self.cg.CGEventSetIntegerValueField(ev, self.kCGMouseEventSubtype, self.kCGEventMouseSubtypeTabletPoint)
        self.cg.CGEventSetIntegerValueField(ev, self.kCGTabletEventDeviceID, self._PEN_DEVICE_ID)
        self.cg.CGEventSetIntegerValueField(ev, self.kCGTabletEventPointX, int(x))
        self.cg.CGEventSetIntegerValueField(ev, self.kCGTabletEventPointY, int(y))
        self.cg.CGEventSetDoubleValueField(ev, self.kCGMouseEventPressure, pressure)
        self.cg.CGEventSetDoubleValueField(ev, self.kCGTabletEventPointPressure, pressure)
        self.cg.CGEventSetDoubleValueField(ev, self.kCGTabletEventTiltX, tilt_x)
        self.cg.CGEventSetDoubleValueField(ev, self.kCGTabletEventTiltY, tilt_y)
        self.cg.CGEventPost(self.kCGHIDEventTap, ev)
        self.cg.CFRelease(ev)
        self._last_x = x
        self._last_y = y

    def pen(self, phase: str, x: Optional[float], y: Optional[float], pressure: float = 0.5,
            tilt_x: float = 0.0, tilt_y: float = 0.0, eraser: bool = False):
        """Basınç duyarlı kalem girdisi gönderir.

        phase: "hover" (kalem havada), "down", "move", "up", "leave" (kalem uzaklaştı).
        pressure 0..1; tilt_x / tilt_y -1..1 (sağa / aşağı eğim).
        """
        if x is None or y is None:
            x, y = self._last_x, self._last_y
        pressure = max(0.0, min(1.0, pressure))
        if phase == "leave":
            if self._left_down:
                self._left_down = False
                self._post_pen(self.kCGEventLeftMouseUp, x, y, 0.0, tilt_x, tilt_y, click_state=1)
            if self._pen_in_proximity:
                self._pen_proximity(False, x, y, eraser)
            return
        if not self._pen_in_proximity:
            self._pen_proximity(True, x, y, eraser)
        if phase == "down":
            self._event_num += 1
            self._left_down = True
            self._post_pen(self.kCGEventLeftMouseDown, x, y, pressure, tilt_x, tilt_y, click_state=1)
        elif phase == "up":
            self._left_down = False
            self._post_pen(self.kCGEventLeftMouseUp, x, y, 0.0, tilt_x, tilt_y, click_state=1)
        elif phase == "move" and self._left_down:
            self._post_pen(self.kCGEventLeftMouseDragged, x, y, pressure, tilt_x, tilt_y)
        else:
            self._post_pen(self.kCGEventMouseMoved, x, y, 0.0, tilt_x, tilt_y)

    # ----------------------------------------------------------------- Pano
    def copy_image_to_clipboard(self, png_bytes: bytes) -> bool:
        """PNG resmi panoya koyar (PNG + TIFF; Cmd+V ile her uygulamaya yapıştırılabilir)."""
        try:
            from AppKit import NSBitmapImageRep, NSPasteboard, NSPasteboardTypePNG, NSPasteboardTypeTIFF
            from Foundation import NSData
            data = NSData.dataWithBytes_length_(png_bytes, len(png_bytes))
            rep = NSBitmapImageRep.imageRepWithData_(data)
            pb = NSPasteboard.generalPasteboard()
            pb.clearContents()
            pb.setData_forType_(data, NSPasteboardTypePNG)
            if rep is not None:
                pb.setData_forType_(rep.TIFFRepresentation(), NSPasteboardTypeTIFF)
            return True
        except Exception as e:
            print(f"⚠️  Çizim panoya kopyalanamadı: {e}")
            return False

    def is_accessibility_trusted(self, prompt: bool = False) -> bool:
        try:
            asvc = ctypes.CDLL("/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices")
            if not prompt:
                asvc.AXIsProcessTrusted.restype = ctypes.c_bool
                return bool(asvc.AXIsProcessTrusted())

            cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
            cf.CFDictionaryCreate.argtypes = [
                ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_void_p),
                ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p
            ]
            cf.CFDictionaryCreate.restype = ctypes.c_void_p
            cf.CFRelease.argtypes = [ctypes.c_void_p]
            k_prompt = ctypes.c_void_p.in_dll(asvc, "kAXTrustedCheckOptionPrompt")
            k_true = ctypes.c_void_p.in_dll(cf, "kCFBooleanTrue")
            opts = cf.CFDictionaryCreate(None, (ctypes.c_void_p * 1)(k_prompt), (ctypes.c_void_p * 1)(k_true), 1, None, None)
            asvc.AXIsProcessTrustedWithOptions.argtypes = [ctypes.c_void_p]
            asvc.AXIsProcessTrustedWithOptions.restype = ctypes.c_bool
            trusted = bool(asvc.AXIsProcessTrustedWithOptions(opts))
            if opts:
                cf.CFRelease(opts)
            return trusted
        except Exception:
            return True

    def start_keep_awake(self):
        """Yayın sürerken ekranın/sistemin uyumasını engeller."""
        try:
            self._caffeinate_proc = subprocess.Popen(
                ["caffeinate", "-d", "-i"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
        except Exception:
            self._caffeinate_proc = None

    def stop_keep_awake(self):
        if self._caffeinate_proc:
            try:
                self._caffeinate_proc.terminate()
            except Exception:
                pass
            self._caffeinate_proc = None
