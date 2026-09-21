#!/usr/bin/env python3
"""
AJAZZ AK820 Pro - Real-Time Screen Streamer (TFT LCD 128x128)
Live streaming: Desktop mirror (mouse magnifier), PC Hardware Monitor (CPU/RAM/Clock), and custom canvas.
"""

import sys
import time
import argparse
import datetime
import math
import ctypes
from ctypes import wintypes
import hid
from PIL import Image, ImageDraw

VENDOR_ID = 0x0C45
PRODUCT_ID = 0x8009
SCREEN_WIDTH = 128
SCREEN_HEIGHT = 128
CHUNK_SIZE = 4096
TOTAL_CHUNKS = 9
PADDED_SIZE = TOTAL_CHUNKS * CHUNK_SIZE

# --- Win32 Performance & Screen Capture Helpers ---
user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
kernel32 = ctypes.windll.kernel32

class POINT(ctypes.Structure):
    _fields_ = [('x', ctypes.c_long), ('y', ctypes.c_long)]

class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ('biSize', wintypes.DWORD),
        ('biWidth', wintypes.LONG),
        ('biHeight', wintypes.LONG),
        ('biPlanes', wintypes.WORD),
        ('biBitCount', wintypes.WORD),
        ('biCompression', wintypes.DWORD),
        ('biSizeImage', wintypes.DWORD),
        ('biXPelsPerMeter', wintypes.LONG),
        ('biYPelsPerMeter', wintypes.LONG),
        ('biClrUsed', wintypes.DWORD),
        ('biClrImportant', wintypes.DWORD)
    ]

class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ('dwLength', ctypes.c_ulong),
        ('dwMemoryLoad', ctypes.c_ulong),
        ('ullTotalPhys', ctypes.c_ulonglong),
        ('ullAvailPhys', ctypes.c_ulonglong),
        ('ullTotalPageFile', ctypes.c_ulonglong),
        ('ullAvailPageFile', ctypes.c_ulonglong),
        ('ullTotalVirtual', ctypes.c_ulonglong),
        ('ullAvailVirtual', ctypes.c_ulonglong),
        ('sullAvailExtendedVirtual', ctypes.c_ulonglong),
    ]

class FILETIME(ctypes.Structure):
    _fields_ = [('dwLowDateTime', wintypes.DWORD), ('dwHighDateTime', wintypes.DWORD)]

def get_cpu_times():
    idle, kernel, user = FILETIME(), FILETIME(), FILETIME()
    kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user))
    def to_int(ft): return (ft.dwHighDateTime << 32) | ft.dwLowDateTime
    return to_int(idle), to_int(kernel), to_int(user)

def get_ram_load():
    stat = MEMORYSTATUSEX()
    stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
    return int(stat.dwMemoryLoad), stat.ullTotalPhys / (1024**3), stat.ullAvailPhys / (1024**3)

class ScreenGrabber:
    def __init__(self):
        self.hdc_screen = user32.GetDC(0)
        self.hdc_mem = gdi32.CreateCompatibleDC(self.hdc_screen)
        self.hbm = gdi32.CreateCompatibleBitmap(self.hdc_screen, SCREEN_WIDTH, SCREEN_HEIGHT)
        gdi32.SelectObject(self.hdc_mem, self.hbm)

        self.bmi = BITMAPINFOHEADER()
        self.bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        self.bmi.biWidth = SCREEN_WIDTH
        self.bmi.biHeight = -SCREEN_HEIGHT # Top-down
        self.bmi.biPlanes = 1
        self.bmi.biBitCount = 24
        self.bmi.biCompression = 0
        self.buf = ctypes.create_string_buffer(SCREEN_WIDTH * SCREEN_HEIGHT * 3)

    def grab_cursor_area(self):
        pt = POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        x = pt.x - SCREEN_WIDTH // 2
        y = pt.y - SCREEN_HEIGHT // 2
        gdi32.BitBlt(self.hdc_mem, 0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, self.hdc_screen, x, y, 0x00CC0020)
        gdi32.GetDIBits(self.hdc_screen, self.hbm, 0, SCREEN_HEIGHT, self.buf, ctypes.byref(self.bmi), 0)
        return Image.frombytes('RGB', (SCREEN_WIDTH, SCREEN_HEIGHT), self.buf.raw, 'raw', 'BGR')

    def close(self):
        gdi32.DeleteObject(self.hbm)
        gdi32.DeleteDC(self.hdc_mem)
        user32.ReleaseDC(0, self.hdc_screen)


class AK820Streamer:
    def __init__(self):
        self.dev_ctrl = None
        self.dev_data = None
        self._find_devices()

        # Pre-allocated single frame template buffer
        self.buf = bytearray(b'\xff' * PADDED_SIZE)
        self.buf[0] = 1 # 1 frame
        self.buf[1] = 10 # 100ms delay

    def _find_devices(self):
        path_if3 = None
        path_if2 = None
        for d in hid.enumerate():
            if d['vendor_id'] == VENDOR_ID and d['product_id'] == PRODUCT_ID:
                if d.get('interface_number') == 3 or d.get('usage_page') == 0xff13:
                    path_if3 = d['path']
                elif d.get('interface_number') == 2 or d.get('usage_page') == 0xff68:
                    path_if2 = d['path']

        if not path_if3 or not path_if2:
            raise RuntimeError("AK820 Pro not found on USB!")

        self.dev_ctrl = hid.device()
        self.dev_ctrl.open_path(path_if3)
        self.dev_data = hid.device()
        self.dev_data.open_path(path_if2)

    def close(self):
        if self.dev_ctrl:
            self.dev_ctrl.close()
            self.dev_ctrl = None
        if self.dev_data:
            self.dev_data.close()
            self.dev_data = None

    def _send_ctrl_report(self, payload):
        b = [0x00] + list(payload)
        if len(b) < 65:
            b += [0x00] * (65 - len(b))
        self.dev_ctrl.send_feature_report(b[:65])

    def push_frame(self, img):
        """Pushes a PIL Image (128x128) directly to keyboard screen in ~0.6s"""
        if img.size != (SCREEN_WIDTH, SCREEN_HEIGHT):
            img = img.resize((SCREEN_WIDTH, SCREEN_HEIGHT), Image.Resampling.BILINEAR)

        # Fast RGB565 conversion
        raw_rgb = img.convert('RGB').tobytes()
        pixels = bytearray(SCREEN_WIDTH * SCREEN_HEIGHT * 2)
        idx_out = 0
        for idx_in in range(0, len(raw_rgb), 3):
            r = raw_rgb[idx_in]
            g = raw_rgb[idx_in + 1]
            b = raw_rgb[idx_in + 2]
            val = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
            pixels[idx_out] = val & 0xFF
            pixels[idx_out + 1] = (val >> 8) & 0xFF
            idx_out += 2

        self.buf[256 : 256 + 32768] = pixels

        # Handshake
        self._send_ctrl_report([0x04, 0x18]) # Unlock
        pkt_72 = [0x04, 0x72, 0x01] + [0] * 61
        pkt_72[8] = TOTAL_CHUNKS
        self._send_ctrl_report(pkt_72)
        time.sleep(0.005)

        # 9 chunks of 4KB
        for i in range(TOTAL_CHUNKS):
            chunk = self.buf[i * CHUNK_SIZE : (i + 1) * CHUNK_SIZE]
            self.dev_data.write(b'\x00' + chunk)
            try:
                self.dev_data.read(65, timeout_ms=300)
            except Exception:
                pass

        # Apply
        self._send_ctrl_report([0x04, 0x02])
        try:
            self.dev_ctrl.get_feature_report(0, 65)
        except Exception:
            pass


def stream_desktop(streamer):
    print("\n[+] Streaming Desktop under Cursor (128x128 Magnifier)...")
    print("[i] Press Ctrl+C to stop.\n")
    grabber = ScreenGrabber()
    f_count = 0
    t_start = time.time()
    try:
        while True:
            t0 = time.time()
            img = grabber.grab_cursor_area()
            # Draw a tiny crosshair in the center
            draw = ImageDraw.Draw(img)
            cx, cy = 64, 64
            draw.line([(cx - 6, cy), (cx + 6, cy)], fill=(255, 0, 0), width=1)
            draw.line([(cx, cy - 6), (cx, cy + 6)], fill=(255, 0, 0), width=1)

            streamer.push_frame(img)
            f_count += 1
            fps = f_count / (time.time() - t_start)
            sys.stdout.write(f"\r  Frames streamed: {f_count} | Average FPS: {fps:.1f}")
            sys.stdout.flush()
    except KeyboardInterrupt:
        print(f"\n[+] Stream stopped.")
    finally:
        grabber.close()


def stream_stats(streamer):
    print("\n[+] Streaming PC Hardware Monitor (CPU / RAM / Clock)...")
    print("[i] Press Ctrl+C to stop.\n")

    f_count = 0
    t_start = time.time()
    last_idle, last_kernel, last_user = get_cpu_times()
    cpu_history = [0] * 20

    try:
        while True:
            time.sleep(0.1)
            # Calculate CPU
            cur_idle, cur_kernel, cur_user = get_cpu_times()
            idle_diff = cur_idle - last_idle
            total_diff = (cur_kernel - last_kernel) + (cur_user - last_user)
            cpu_pct = int(100.0 * (1.0 - (idle_diff / total_diff))) if total_diff > 0 else 0
            cpu_pct = max(0, min(100, cpu_pct))
            last_idle, last_kernel, last_user = cur_idle, cur_kernel, cur_user

            # RAM
            ram_pct, ram_total, ram_avail = get_ram_load()

            cpu_history.pop(0)
            cpu_history.append(cpu_pct)

            now = datetime.datetime.now()
            time_str = now.strftime("%H:%M:%S")
            date_str = now.strftime("%d %b %Y")

            # Render 128x128 Dashboard
            img = Image.new('RGB', (128, 128), color=(10, 14, 26))
            draw = ImageDraw.Draw(img)

            # Frame Border
            draw.rectangle([(1, 1), (126, 126)], outline=(0, 180, 255), width=1)

            # Header Clock
            draw.text((8, 6), time_str, fill=(0, 255, 200))
            draw.text((70, 8), now.strftime("%a"), fill=(255, 200, 0))
            draw.line([(6, 22), (121, 22)], fill=(30, 60, 100), width=1)

            # CPU Bar
            draw.text((8, 27), "CPU", fill=(255, 255, 255))
            draw.text((88, 27), f"{cpu_pct:2d}%", fill=(0, 255, 120) if cpu_pct < 80 else (255, 60, 60))
            draw.rectangle([(8, 41), (119, 48)], outline=(50, 70, 100))
            w_cpu = int((119 - 8) * (cpu_pct / 100.0))
            if w_cpu > 0:
                draw.rectangle([(9, 42), (9 + w_cpu, 47)], fill=(0, 220, 100) if cpu_pct < 80 else (255, 50, 50))

            # RAM Bar
            draw.text((8, 55), "RAM", fill=(255, 255, 255))
            draw.text((88, 55), f"{ram_pct:2d}%", fill=(0, 200, 255) if ram_pct < 85 else (255, 80, 0))
            draw.rectangle([(8, 69), (119, 76)], outline=(50, 70, 100))
            w_ram = int((119 - 8) * (ram_pct / 100.0))
            if w_ram > 0:
                draw.rectangle([(9, 70), (9 + w_ram, 75)], fill=(0, 180, 255) if ram_pct < 85 else (255, 100, 0))

            # Mini sparkline graph of CPU
            draw.line([(6, 85), (121, 85)], fill=(30, 60, 100), width=1)
            for x_idx in range(len(cpu_history) - 1):
                x1 = 12 + x_idx * 5
                y1 = 120 - int(cpu_history[x_idx] * 0.3)
                x2 = 12 + (x_idx + 1) * 5
                y2 = 120 - int(cpu_history[x_idx + 1] * 0.3)
                draw.line([(x1, y1), (x2, y2)], fill=(0, 255, 255), width=1)

            streamer.push_frame(img)
            f_count += 1
            sys.stdout.write(f"\r  Streamed {f_count} updates | CPU: {cpu_pct}% | RAM: {ram_pct}% | {time_str}")
            sys.stdout.flush()

    except KeyboardInterrupt:
        print(f"\n[+] Monitor stopped.")


def main():
    parser = argparse.ArgumentParser(
        description="AJAZZ AK820 Pro Real-Time Screen Streamer",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # 1. Live PC Hardware Monitor (CPU, RAM, Clock with live graph):
  stream_screen.bat --stats

  # 2. Live Desktop Magnifier (mirrors area around mouse cursor in real-time):
  stream_screen.bat --desktop
        """
    )

    parser.add_argument('--stats', '--monitor', action='store_true', help='Stream real-time CPU/RAM/Clock dashboard')
    parser.add_argument('--desktop', '--mirror', action='store_true', help='Stream live desktop area under mouse cursor')

    args = parser.parse_args()

    if not args.stats and not args.desktop:
        # Default to stats
        args.stats = True

    print("[+] Connecting to AK820 Pro Screen...")
    streamer = AK820Streamer()
    try:
        if args.desktop:
            stream_desktop(streamer)
        elif args.stats:
            stream_stats(streamer)
    finally:
        streamer.close()

if __name__ == '__main__':
    main()
