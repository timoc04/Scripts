r"""
sacoa_overlay_lock_v3.py

Benodigd op een nieuwe PC:
1) Open CMD en voer uit:
   winget install Python.Python.3.12
2) Open CMD en voer uit:
   pip install pillow pyserial

Starttips:
- Start met:  pythonw sacoa_overlay_lock_v3.py   (geen consolevenster)
- Taakplanner: Programma/script = <pad>\pythonw.exe, Argumenten = <pad>\sacoa_overlay_lock_v3.py, Beginnen in = C:\<pad>
"""

import tkinter as tk
from tkinter import messagebox
import ctypes, sys
from ctypes import wintypes
import threading, time
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import os
import queue

# ========= INSTELLINGEN =========
SCREEN_INDEX = 0                  # 0 = primair, 1 = tweede, etc.
START_LOCK_DELAY_SECONDS = 60     # overlay pas na X seconden tonen
AUTO_RELOCK_SECONDS = 240         # na ontgrendelen automatisch weer locken
COM_PORT = "COM10"                # seriële poort van ESP32/adapter (in device manager als vaste poort instellen)
BAUDRATE = 9600
TRIGGER_MIN_INTERVAL = 1.0        # extra PC-debounce; logt onderdrukte triggers
STATUS_TIMEOUT_SECONDS = 35       # waarschuwing als v3-status ontbreekt
SERVICE_PIN = "1423"              # code via Service-venster

# UI
BLUR_RADIUS = 12
DIM_ALPHA = 0.35
TITLE_FONT = ("Segoe UI", 40, "bold")
SUB_FONT   = ("Segoe UI", 30)
SERVICE_W, SERVICE_H = 150, 45
SERVICE_MARGIN = 40

# ========= DEPENDENCIES =========
try:
    from PIL import ImageGrab, ImageFilter, Image, ImageTk
    HAS_PIL = True
except Exception:
    HAS_PIL = False

try:
    import serial
    HAS_SERIAL = True
except Exception:
    HAS_SERIAL = False

# ========= LOGGING =========
LOG = logging.getLogger("sacoa_display_lock_v3")

def configure_logging():
    directory = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "SacoaDisplayLock"
    directory.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(directory / "display-lock-v3.log",
                                  maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    LOG.addHandler(handler)
    LOG.setLevel(logging.INFO)


class SerialLineParser:
    """Keep partial lines across reads; drop overlong lines until newline."""
    def __init__(self, max_line=256):
        self.buffer = bytearray()
        self.max_line = max_line
        self.discarding = False

    def feed(self, chunk):
        lines = []
        for byte in chunk:
            if byte == 10:
                if not self.discarding:
                    raw = bytes(self.buffer)
                    if raw.endswith(b"\r"):
                        raw = raw[:-1]
                    if raw:
                        lines.append(raw)
                self.buffer.clear()
                self.discarding = False
            elif not self.discarding:
                if len(self.buffer) >= self.max_line:
                    self.buffer.clear()
                    self.discarding = True
                else:
                    self.buffer.append(byte)
        return lines


# ========= MONITOR HELPERS =========
def get_monitors():
    user32 = ctypes.windll.user32
    user32.SetProcessDPIAware()
    callback_type = ctypes.WINFUNCTYPE(
        wintypes.BOOL, wintypes.HANDLE, wintypes.HDC,
        ctypes.POINTER(wintypes.RECT), wintypes.LPARAM
    )
    monitors = []
    def monitor_enum(hMonitor, hdcMonitor, rect, data):
        r = rect.contents
        monitors.append((r.left, r.top, r.right, r.bottom))
        return 1
    user32.EnumDisplayMonitors(0, 0, callback_type(monitor_enum), 0)
    return monitors


# ========= APP =========
class SacoaOverlayApp:
    def __init__(self, root):
        self.root = root
        self.root.withdraw()

        screens = get_monitors()
        if not screens:
            messagebox.showerror("Overlay", "Geen schermen gevonden.")
            raise SystemExit(1)
        idx = min(max(0, SCREEN_INDEX), len(screens)-1)
        self.sx, self.sy, self.sr, self.sb = screens[idx]
        self.swidth  = self.sr - self.sx
        self.sheight = self.sb - self.sy

        self.overlay = None
        self.canvas  = None
        self.img_ref = None
        self.last_trigger = None
        self.serial_events = queue.Queue()
        self.relock_timer = None

        self.keypad_win = None
        self.entered = ""
        self.mask_var = None

        self._build_overlay()

        # Tk calls and timers stay on the main thread.
        self.relock_timer = self.root.after(
            START_LOCK_DELAY_SECONDS * 1000, self._relock
        )
        self.root.after(25, self._process_serial_events)

        if HAS_SERIAL:
            threading.Thread(target=self._serial_loop, daemon=True).start()
        else:
            LOG.error("pyserial ontbreekt; kaartbetalingen kunnen niet ontgrendelen")

    # ----- Overlay -----
    def _build_overlay(self):
        self.overlay = tk.Toplevel(self.root)
        self.overlay.withdraw()
        self.overlay.overrideredirect(True)
        self.overlay.attributes("-topmost", True)
        self.overlay.geometry(f"{self.swidth}x{self.sheight}+{self.sx}+{self.sy}")

        self.canvas = tk.Canvas(self.overlay, highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)

        # Service-knop (rechts onder)
        self.service_btn = tk.Button(
            self.overlay, text="Service", font=("Segoe UI", 11, "bold"),
            bg="#F2F2F7", activebackground="#E6E6EC", relief="raised",
            command=self._on_service_pressed
        )
        self.service_btn.place(
            x=self.swidth - SERVICE_MARGIN, y=self.sheight - SERVICE_MARGIN,
            anchor="se", width=SERVICE_W, height=SERVICE_H
        )

    def _render_blur(self):
        """Maak screenshot van het scherm, blur en dim ‘m, en teken de teksten erop."""
        if not HAS_PIL:
            self.canvas.configure(bg="black"); self.canvas.delete("all")
            return
        try:
            img = ImageGrab.grab(bbox=(self.sx, self.sy, self.sr, self.sb))
            img = img.filter(ImageFilter.GaussianBlur(BLUR_RADIUS))
            if DIM_ALPHA > 0:
                black = Image.new("RGB", img.size, (0,0,0))
                img = Image.blend(img, black, DIM_ALPHA)
            self.img_ref = ImageTk.PhotoImage(img)
            self.canvas.delete("all")
            self.canvas.create_image(0, 0, anchor="nw", image=self.img_ref)
            cx, cy = self.swidth//2, self.sheight//2
            self.canvas.create_text(cx, cy-40,
                                    text="Scan uw pasje om te activeren",
                                    fill="white", font=TITLE_FONT, anchor="s")
            self.canvas.create_text(cx, cy-25,
                                    text="Scan your card to activate",
                                    fill="#DDDDFF", font=SUB_FONT, anchor="n")
            self.canvas.create_text(cx, cy+25,
                                    text="Bitte Karte scannen zum Aktivieren",
                                    fill="#DDDDFF", font=SUB_FONT, anchor="n")
        except Exception:
            self.canvas.configure(bg="black"); self.canvas.delete("all")

    def show_overlay(self):
        self._render_blur()
        self.overlay.deiconify()
        self.overlay.lift()
        self.overlay.attributes("-topmost", True)
        try: self.canvas.focus_set()
        except Exception: pass

    def hide_overlay(self):
        self.overlay.withdraw()

    # ----- Relock -----
    def _relock(self):
        self.relock_timer = None
        self.show_overlay()
        LOG.info("Scherm vergrendeld")

    def _start_relock_timer(self):
        if self.relock_timer is not None:
            self.root.after_cancel(self.relock_timer)
        self.relock_timer = self.root.after(AUTO_RELOCK_SECONDS * 1000, self._relock)

    # ----- Service / keypad -----
    def _on_service_pressed(self):
        self._show_keypad()

    def _show_keypad(self):
        if self.keypad_win and self.keypad_win.winfo_exists():
            self.keypad_win.deiconify(); self.keypad_win.lift(); self.keypad_win.focus_set()
            return

        self.keypad_win = tk.Toplevel(self.root)
        self.keypad_win.attributes("-topmost", True)
        self.keypad_win.title("Service")
        kw, kh = 420, 520
        kx = self.sx + (self.swidth - kw) // 2
        ky = self.sy + (self.sheight - kh) // 2
        self.keypad_win.geometry(f"{kw}x{kh}+{kx}+{ky}")
        self.keypad_win.configure(bg="#111122")
        self.keypad_win.resizable(False, False)
        self.keypad_win.protocol("WM_DELETE_WINDOW", self._on_keypad_close)

        self.mask_var = tk.StringVar(value="")
        tk.Label(self.keypad_win, textvariable=self.mask_var,
                 font=("Segoe UI", 22), bg="#22223A", fg="white",
                 width=22, height=1).pack(pady=(10, 6))

        grid = tk.Frame(self.keypad_win, bg="#111122"); grid.pack(pady=6)
        btn_font = ("Segoe UI", 18); btn_w, btn_h = 6, 1; pad = dict(padx=6, pady=6)
        labels = [["1","2","3"], ["4","5","6"], ["7","8","9"], ["Wissen","0","⌫"]]
        for r, row in enumerate(labels):
            for c, lab in enumerate(row):
                tk.Button(grid, text=lab, font=btn_font, width=btn_w, height=btn_h,
                          command=lambda x=lab: self._keypad_press(x))\
                    .grid(row=r, column=c, **pad)

        tk.Button(self.keypad_win, text="ONTGRENDEL",
                  font=("Segoe UI", 18, "bold"), bg="#3A6FF2", fg="white",
                  command=self._keypad_try_unlock)\
            .pack(fill="x", padx=16, pady=(8, 10))

        # toetsenbord
        self.keypad_win.bind("<Key>", self._kb_type)
        self.keypad_win.bind("<BackSpace>", self._kb_backspace)
        self.keypad_win.bind("<Escape>", self._kb_clear)
        self.keypad_win.bind("<Return>", lambda e: self._keypad_try_unlock())
        self.keypad_win.focus_set()

    def _on_keypad_close(self):
        self.entered = ""
        if self.mask_var is not None:
            self.mask_var.set("")
        if self.keypad_win and self.keypad_win.winfo_exists():
            self.keypad_win.withdraw()
        try: self.canvas.focus_set()
        except Exception: pass

    # keypad invoer
    def _kb_type(self, event):
        ch = event.char
        if ch and ch.isdigit():
            if len(self.entered) < 32:
                self.entered += ch
                self.mask_var.set("•"*len(self.entered))
    def _kb_backspace(self, event):
        if self.entered:
            self.entered = self.entered[:-1]
            self.mask_var.set("•"*len(self.entered) if self.entered else "")
    def _kb_clear(self, event):
        self.entered = ""
        self.mask_var.set("")
    def _keypad_press(self, lab):
        if lab == "Wissen":
            self.entered = ""
        elif lab == "⌫":
            self.entered = self.entered[:-1]
        else:
            if len(self.entered) < 32:
                self.entered += lab
        self.mask_var.set("•"*len(self.entered) if self.entered else "")

    def _keypad_try_unlock(self):
        if self.entered == SERVICE_PIN:
            self.entered = ""
            self.mask_var.set("")
            self.hide_overlay()
            self._on_keypad_close()
            self._start_relock_timer()   # altijd relock starten
            LOG.info("Scherm ontgrendeld via service")
        else:
            self.mask_var.set("Foutieve code")
            self.keypad_win.after(900, lambda: self.mask_var.set(""))
            self.entered = ""

    # ----- Serieel (ESP32 / adapter) -----
    def on_serial_trigger(self, received_at):
        if (self.last_trigger is not None and
                received_at - self.last_trigger < TRIGGER_MIN_INTERVAL):
            LOG.warning("TRIGGER onderdrukt door PC-debounce")
            return
        self.last_trigger = received_at
        self.hide_overlay()
        self._start_relock_timer()
        LOG.info("TRIGGER verwerkt: scherm ontgrendeld")

    def _process_serial_events(self):
        # Never touch Tk from the serial worker.
        for _ in range(100):
            try:
                received_at = self.serial_events.get_nowait()
            except queue.Empty:
                break
            self.on_serial_trigger(received_at)
        self.root.after(25, self._process_serial_events)

    def _serial_loop(self):
        # Reconnect on I/O failure; discard incomplete data from the old session.
        while True:
            try:
                with serial.Serial(COM_PORT, BAUDRATE, timeout=0.2) as ser:
                    LOG.info("Serieel verbonden: %s @ %s", COM_PORT, BAUDRATE)
                    parser = SerialLineParser()
                    last_status = time.monotonic()
                    warned = False
                    while True:
                        chunk = ser.read(max(1, min(256, ser.in_waiting)))
                        for line in parser.feed(chunk):
                            if line == b"TRIGGER":
                                LOG.info("TRIGGER ontvangen")
                                self.serial_events.put(time.monotonic())
                            elif line.startswith(b"STATUS v3 "):
                                LOG.info("ESP32 %s", line.decode("ascii", errors="backslashreplace"))
                                last_status = time.monotonic()
                                warned = False
                            else:
                                LOG.warning("Onbekend serieel bericht: %r", line)
                        if not warned and time.monotonic() - last_status > STATUS_TIMEOUT_SECONDS:
                            LOG.warning("Geen ESP32 v3-status ontvangen; controleer firmware/USB")
                            warned = True
            except (serial.SerialException, OSError) as exc:
                LOG.warning("Seriële verbinding onderbroken of niet beschikbaar: %s", exc)
                time.sleep(1.0)


def main():
    configure_logging()
    LOG.info("Display Lock v3 gestart")
    root = tk.Tk()
    SacoaOverlayApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
