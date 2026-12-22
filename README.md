# Ekran Yansıtıcı

**English** · [Türkçe](README.tr.md)

[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/downloads/)
[![Platform](https://img.shields.io/badge/platform-macOS%20%7C%20Windows-lightgrey)](#installation)

Turns an Android tablet into a touch-enabled extra display for a Mac or Windows laptop. On a laptop with a broken display, it mirrors the built-in screen to the tablet instead. The tablet connects over a USB cable or Wi-Fi, and nothing has to be installed on it: the screen opens in the browser.

It was written to keep a MacBook with a cracked screen in use. Windows support came later.

<p align="center">
  <img src="docs/assets/hero.jpg" alt="A laptop with a shattered screen on a desk; a tablet connected by USB shows the computer's desktop while a finger touches it" width="880">
  <br>
  <sub>Illustrative image, generated with AI in Figma.</sub>
</p>

The name is Turkish for "screen mirror". The interface and logs are in Turkish for now; the commands and options below are the same in any language.

## What it does

- When the tablet connects, it adds an extra display sized for the tablet. You can drag windows onto it as you would onto an external monitor. Details below.
- When the tablet is plugged in over USB, it sets up an `adb reverse` tunnel and opens the page on the tablet by itself.
- On the same network you can also connect over Wi-Fi. A 6-digit PIN is required in that case.
- Touches become mouse input:
  - Tap → click
  - Double tap → double click
  - Long press → right click
  - Drag → drag and drop
  - Two fingers → zoom
- Drawing tools: a pressure-sensitive pen for drawing apps, drawing on top of the computer screen, and a sketch pad on the tablet.
- It installs as a background service that starts at login and restarts if it stops.

## Display modes

Switch the mode from the **Araçlar** (tools) menu on the tablet or with `--mode`. The choice is saved.

### Extra display (default)

When the tablet connects, a virtual monitor at the tablet's resolution is added to the computer, and that display is sent to the tablet. The laptop's own screen stays the main display. With an external monitor attached you get three displays: laptop, monitor and tablet.

- The first time, the extra display is placed to the right of the main display. Move it in System Settings → Displays (Display settings on Windows); the system remembers its new position.
- If the tablet page stays disconnected for 15 seconds, the extra display is removed and its windows move to the other displays.
- Nothing extra to install on macOS (macOS 11+). This uses an undocumented macOS interface, so a future macOS update may break it; the app then falls back to mirroring.
- Windows needs a virtual display driver. See the Windows installation below.

### Mirror (for a laptop with a broken display)

The built-in screen is mirrored to the tablet. So that the menu bar and new windows never end up on the broken screen, the main display follows the tablet:

<table>
  <tr>
    <td width="33%"><img src="docs/assets/scenario-tablet.jpg" alt="Broken laptop with a USB-connected tablet showing the desktop, menu bar and dock"></td>
    <td width="33%"><img src="docs/assets/scenario-tablet-monitor.jpg" alt="Broken laptop, tablet showing the desktop with the dock, and a monitor showing only wallpaper and a window"></td>
    <td width="33%"><img src="docs/assets/scenario-monitor.jpg" alt="Broken laptop and a monitor showing the desktop with menu bar and dock; empty tablet stand and unplugged cable"></td>
  </tr>
  <tr>
    <td><b>Tablet only</b><br>Main display: tablet</td>
    <td><b>Tablet and monitor</b><br>Main: tablet · 2nd: monitor</td>
    <td><b>Monitor only</b><br>Single screen: monitor</td>
  </tr>
</table>

<sub>Illustrative images, generated with AI in Figma.</sub>

When no tablet or Android device is connected, macOS mirrors the broken built-in screen onto the external monitor so the system sees a single display and neither windows nor the cursor can drift onto the broken screen. As soon as a tablet connects, mirroring turns off automatically: the tablet becomes the main display and the external monitor becomes the second display (placed above the tablet by default). You can freely rearrange the displays in **System Settings → Displays**; your layout is saved automatically and restored on future connections. If the tablet stays disconnected for more than 4 seconds, it switches back to single-monitor mode. Turn this off with `--no-auto-main`.

## Drawing tools

Pick them from the **Araçlar** (tools) menu on the tablet:

- **Pen (Kalem):** touches go to drawing apps (Krita, Photoshop, Affinity and so on) as pen input, like a Wacom tablet. With an active stylus, pressure and tilt are sent too; with a finger the pressure is fixed. Once a stylus has been used, fingers no longer draw (palm rejection), but two-finger zoom keeps working. In mouse mode, touching with a stylus also sends pen input.
- **Draw on screen (Ekrana çiz):** you draw on a transparent layer on top of the computer screen. The drawing shows on both the computer and the tablet, for marking things up while presenting. The bar at the top has colors, thickness, undo and clear. Leaving with ✕ removes the drawings.
- **Sketch pad (Çizim defteri):** opens a blank page on the tablet. **Bilgisayara gönder** (send to computer) copies the picture to the clipboard (paste with Cmd+V / Ctrl+V) and saves it as a PNG in `Pictures/Ekran Yansıtıcı`.

## Requirements

- **Computer:** macOS 12+ or Windows 10/11
- **Python 3.10+:** on Windows, tick "Add python.exe to PATH" during installation.
- **ADB (USB only):**
  - macOS: `brew install android-platform-tools`
  - Windows: download [Platform Tools](https://developer.android.com/tools/releases/platform-tools) and add it to PATH.
- **Tablet:** Android, Chrome recommended.

To use the tablet over USB, turn on USB debugging once:

1. In **Settings → About tablet**, tap **Build number** seven times.
2. In **Developer options**, turn on **USB debugging**.
3. The first time you plug the tablet in, answer the prompt with **Always allow from this computer**.

## Installation

```bash
git clone https://github.com/VolkanCARBUGA/ekran-yansitici.git
cd ekran-yansitici
```

If you cannot see the screen at all, do these steps with an external monitor, through screen sharing (VNC / Remote Desktop) or over SSH. Once installed, the service starts on its own.

### macOS

```bash
./OTOMATIK_BASLATMA_KUR.command   # install as a service
./BASLAT.command                  # or just run it for now
```

The installer:

- copies the files to `~/Library/Application Support/EkranYansitici`,
- creates a virtual environment (venv),
- adds a LaunchAgent.

On first run, grant two permissions in **System Settings → Privacy & Security**:

- **Screen Recording:** without it the image is black.
- **Accessibility:** without it touch input does nothing.

The app to grant them to is the `Python.app` printed as "Çalıştırıcı" (runner) at the end of the installer. Run the installer once more after granting them.

To uninstall: `./OTOMATIK_BASLATMA_KUR.command --kaldir`

### Windows

Run `OTOMATIK_BASLATMA_KUR.bat`. For the current session only, `BASLAT.bat` is enough.

The installer:

- copies the files to `%LOCALAPPDATA%\EkranYansitici`,
- creates a virtual environment,
- puts a hidden launcher in the Startup folder.

Logs are in `%LOCALAPPDATA%\EkranYansitici\logs\server.log`.

Using the tablet as an extra display needs Amyuni's free `usbmmidd_v2` virtual display driver. It is third-party software, so it is not included in the repository:

1. Download and unzip `usbmmidd_v2.zip`.
2. Put its contents in `app\usbmmidd\` (so that `app\usbmmidd\deviceinstaller64.exe` exists).
3. Run `OTOMATIK_BASLATMA_KUR.bat`. Installing the driver asks for administrator permission.

Without the driver, the app uses mirror mode.

Two things to know:

- **Firewall:** Windows may ask for permission on first start. Allow **Private networks** for Wi-Fi; USB works without it.
- **Elevated windows:** Windows does not let a normal app send clicks to windows running as administrator. If you need to use those by touch, start the server as administrator.

To uninstall: `OTOMATIK_BASLATMA_KUR.bat --kaldir`

## Usage

**USB:** with the service installed, plug in the tablet. The page opens on it within a few seconds.

**Wi-Fi:** on the tablet, open the `http://<ip>:8080` address the server prints at startup and enter the PIN. The tablet remembers it and will not ask again.

The bar in the bottom-right corner (drag it anywhere by the grip on its left; the menus and drawing bars can be dragged too, and their positions are remembered):

- **Connection dot:** shows whether the tablet is on USB or Wi-Fi. Green means connected, red means disconnected.
- **Lock (USB only):** shows the Wi-Fi PIN for ten seconds.
- **Araçlar (tools):** touch mode (mouse, pen, draw on screen), display mode, sketch pad and wireless connection.
- **Full screen:** enters or leaves full screen.
- **Zoom percentage:** resets the zoom.

**Switching from USB to wireless:** with the tablet and the computer on the same Wi-Fi network, tap Araçlar → Kablosuz bağlantı → **Kablosuza geç** (switch to wireless). The page reopens from the Wi-Fi address, the PIN is filled in for you and you can unplug the cable.

## PIN and security

The server listens on every network interface, so a Wi-Fi connection gets no image and cannot send input until the PIN is entered. USB connections come in through `127.0.0.1` and are not asked for a PIN: the tablet has to be plugged in and authorized for USB debugging.

- **How the PIN is created:** it is generated at random on first run and saved to a settings file. Reinstalling the service does not change it.
  - macOS: `~/.config/ekran-yansitici/ayarlar.json`
  - Windows: `%APPDATA%\EkranYansitici\ayarlar.json`
- **Seeing the PIN:** with a broken screen, tap the lock button on the USB-connected tablet, or check the log file.
- **Remembering it:** after a correct PIN the tablet stores a token. Changing the PIN with `--reset-pin` invalidates old tokens.
- **Lockout:** five wrong attempts from the same IP lock it out for 30 seconds. Further wrong attempts double the lock each time, up to 15 minutes.

The PIN keeps strangers out, but the connection is not encrypted (plain HTTP). On public networks, use USB.

If you find a security issue, please [report it privately](https://github.com/VolkanCARBUGA/ekran-yansitici/security/advisories/new) instead of opening a public issue.

## Options

```
python app/server.py [--port 8080] [--monitor 1] [--fps 60] [--quality 78]
                     [--mode extend|mirror] [--no-auto-main]
                     [--pin PIN] [--reset-pin] [--no-pin]
```

| Option | Description |
|---|---|
| `--port` | Port (default 8080) |
| `--mode` | `extend`: the tablet becomes an extra display (default). `mirror`: mirror the built-in screen. Saved. |
| `--monitor` | In mirror mode, which display to mirror. The built-in screen is always 1. |
| `--fps` | Target frame rate (default 60) |
| `--quality` | JPEG quality, 1–95 (default 78) |
| `--no-auto-main` | In mirror mode, do not change the main display automatically |
| `--pin` | Set the PIN for this run (not saved). The `EKRAN_PIN` environment variable works too. |
| `--reset-pin` | Generate and save a new PIN |
| `--no-pin` | Turn PIN protection off. Anyone on the same network can then connect. |

To use a specific Python on macOS, run the installer as `EKRAN_PYTHON=/path/to/python3 ./OTOMATIK_BASLATMA_KUR.command`.

## Troubleshooting

| Problem | Fix |
|---|---|
| Black image (macOS) | Grant Screen Recording to `Python.app` and run the installer again. |
| Image works, touch does not (macOS) | Grant Accessibility to `Python.app`. |
| Page does not open when the tablet is plugged in | `adb devices` should list the tablet as `device`. Confirm the USB debugging prompt on the tablet. |
| Log says `ADB: Yok` (ADB: none) | ADB is not installed or not on PATH. |
| I don't know the PIN | Connect the tablet over USB and tap the lock button, or check the log. For a new PIN, run once with `--reset-pin`. |
| Clicks land in the wrong place on Windows | Most likely display scaling (125%/150%). Open an issue with your scaling setting. |
| Main display does not change | With the lid closed the built-in screen is not listed. Look for `Ana ekran →` (main display →) lines in the log. |
| Extra display does not appear | Look for `Tablet ek ekranı açıldı` (tablet extra display opened) or a warning in the log. On Windows the usbmmidd driver must be installed. |
| Extra display is in the wrong place | Drag it in System Settings → Displays (Display settings on Windows); the position is remembered. |

**Log files:**

- macOS: `~/Library/Logs/EkranYansitici/server.log`
- Windows: `%LOCALAPPDATA%\EkranYansitici\logs\server.log`

## How it works

The server (`app/server.py`) captures the display sent to the tablet (the virtual display in extra display mode, the built-in screen in mirror mode) with [mss](https://github.com/BoboTiG/python-mss), encodes it as JPEG with the cursor drawn on top, and sends it to the tablet over a WebSocket. The tablet draws it on a canvas and sends touches back, which the server turns into the operating system's mouse events.

The OS-specific parts live in two files. Both are written with `ctypes`, so nothing needs compiling:

- `app/platform_mac.py`: mouse and pen events, display list and main display switching with CoreGraphics; the virtual extra display with `CGVirtualDisplay`
- `app/platform_win.py`: the same with Win32: `SendInput`, `InjectSyntheticPointerInput` (pen), `QueryDisplayConfig`, `ChangeDisplaySettingsEx`; the virtual extra display with usbmmidd

Other files:

- `app/usb_bridge.py`: watches ADB, sets up the tunnel and opens the browser when the tablet is plugged in.
- `app/pin_auth.py`: PIN, token, lockout and the settings file.
- `app/ink_overlay.py`: the draw-on-screen layer. Its window runs in a separate process: `ink_overlay_mac.py` (AppKit) and `ink_overlay_win.py` (tkinter).
- `app/web/`: the page that opens on the tablet.

## Status

Tested in daily use on macOS. Windows support is new and has seen little testing on real hardware; the extra display, pen and draw-on-screen features have not been tried on Windows at all. If something goes wrong, [open an issue](https://github.com/VolkanCARBUGA/ekran-yansitici/issues/new) with your Windows version, display scaling and the contents of `server.log`.

Planned:

- Encrypting the Wi-Fi connection with HTTPS
- An on-screen keyboard on the tablet
- Linux support

## Contributing

Issues and pull requests are welcome. If you change something platform-specific, both platform files have to keep providing the same functions; the list is at the top of `app/platform_layer.py`.

While developing, running the server in a terminal with `./BASLAT.command` (or `BASLAT.bat`) instead of as a service makes errors easier to see.

## License

[MIT](LICENSE)
