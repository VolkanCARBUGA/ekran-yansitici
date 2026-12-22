"""
Ekrana çizim katmanı — sunucu tarafı yönetici.

Çizimler, yansıtılan ekranın üstünde duran saydam ve tıklamaları geçiren bir pencereye
çizilir; böylece hem bilgisayar ekranında hem de (ekran yakalandığı için) tablette görünür.
Pencere ayrı bir alt süreçte çalışır (macOS: ink_overlay_mac.py / AppKit,
Windows: ink_overlay_win.py / tkinter), çünkü pencere sistemi ana iş parçacığında kendi
olay döngüsünü ister; sunucunun asyncio döngüsüyle aynı süreçte çalışamaz.

Alt sürece stdin üzerinden satır başına bir JSON komut gönderilir:
  {"op": "bounds", "left", "top", "width", "height"}   — global ekran koordinatları
  {"op": "start", "id", "x", "y", "color", "width"}    — x/y 0..1 arası (ekrana göre)
  {"op": "point", "id", "pts": [[x, y], ...]}
  {"op": "end", "id"} · {"op": "undo"} · {"op": "clear"}
"""

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Optional

BASE_DIR = Path(__file__).resolve().parent
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0


class InkOverlay:
    def __init__(self):
        self.proc: Optional[subprocess.Popen] = None
        self._bounds: Optional[tuple] = None
        if sys.platform == "darwin":
            self._script = BASE_DIR / "ink_overlay_mac.py"
        elif sys.platform == "win32":
            self._script = BASE_DIR / "ink_overlay_win.py"
        else:
            self._script = None

    @property
    def available(self) -> bool:
        return self._script is not None and self._script.exists()

    def _ensure_process(self) -> bool:
        if self.proc and self.proc.poll() is None:
            return True
        if not self.available:
            return False
        # Sunucu venv paketlerini sys.path'e elle ekliyor; alt süreç de aynı yolları görsün
        env = dict(os.environ)
        env["PYTHONPATH"] = os.pathsep.join(p for p in sys.path if p)
        try:
            self.proc = subprocess.Popen(
                [sys.executable, str(self._script)],
                stdin=subprocess.PIPE,
                env=env,
                cwd=str(BASE_DIR),
                creationflags=_NO_WINDOW,
            )
        except Exception as e:
            print(f"⚠️  Çizim katmanı başlatılamadı: {e}")
            self.proc = None
            return False
        self._bounds = None
        print("✏️  Ekrana çizim katmanı açıldı")
        return True

    def send(self, msg: dict):
        if not self._ensure_process():
            return
        try:
            self.proc.stdin.write((json.dumps(msg) + "\n").encode("utf-8"))
            self.proc.stdin.flush()
        except Exception:
            self.proc = None

    def set_bounds(self, left: int, top: int, width: int, height: int):
        """Katman penceresini çizilen ekranın üstüne yerleştirir (yalnızca değiştiyse)."""
        b = (left, top, width, height)
        if self.proc and self.proc.poll() is None and b == self._bounds:
            return
        self.send({"op": "bounds", "left": left, "top": top, "width": width, "height": height})
        self._bounds = b

    def close(self):
        """Katmanı kapatır (tüm çizimler silinir)."""
        if not self.proc:
            return
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=2)
        except Exception:
            try:
                self.proc.kill()
            except Exception:
                pass
        self.proc = None
        self._bounds = None
        print("✏️  Ekrana çizim katmanı kapatıldı")
