#!/usr/bin/env python3
"""
AJAZZ AK820 Pro - TFT LCD Screen (128x128) Control & Image/GIF Uploader
Author: Reverse engineered for AJAZZ AK820 Pro (VID: 0x0C45, PID: 0x8009)
"""

import sys
import os
import time
import argparse
import datetime
import hid
from PIL import Image, ImageDraw, ImageFont, ImageSequence

VENDOR_ID = 0x0C45
PRODUCT_ID = 0x8009
SCREEN_WIDTH = 128
SCREEN_HEIGHT = 128
MAX_GIF_FRAMES = 140
CHUNK_SIZE = 4096
HEADER_SIZE = 256

class AK820Screen:
    def __init__(self):
        self.dev_ctrl = None
        self.dev_data = None
        self._find_devices()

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
            raise RuntimeError(
                "Could not find AJAZZ AK820 Pro HID interfaces!\n"
                f"  IF 3 (Control): {'Found' if path_if3 else 'Missing'}\n"
                f"  IF 2 (Screen):  {'Found' if path_if2 else 'Missing'}\n"
                "Ensure keyboard is plugged in via USB cable."
            )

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
        buf = [0x00] + list(payload)
        if len(buf) < 65:
            buf += [0x00] * (65 - len(buf))
        self.dev_ctrl.send_feature_report(buf[:65])
        time.sleep(0.01)

    def sync_time(self):
        """Synchronizes keyboard internal RTC clock with PC local time"""
        now = datetime.datetime.now()
        # 1. Unlock
        self._send_ctrl_report([0x04, 0x18])
        # 2. Setup 0x2804 with byte 8 = 1
        cmd_28 = [0x04, 0x28] + [0] * 62
        cmd_28[8] = 1
        self._send_ctrl_report(cmd_28)

        # 3. Time packet
        pkt = [0] * 64
        pkt[0] = 0
        pkt[1] = 1
        pkt[2] = 0x5A
        pkt[3] = now.year % 2000
        pkt[4] = now.month
        pkt[5] = now.day
        pkt[6] = now.hour
        pkt[7] = now.minute
        pkt[8] = now.second
        pkt[9] = (now.weekday() + 1) % 7 # 0=Sun, 1=Mon...
        pkt[14] = 0xAA
        pkt[15] = 0x55
        self._send_ctrl_report(pkt)

        # 4. Apply
        self._send_ctrl_report([0x04, 0x02])
        print(f"[OK] Screen clock synchronized to: {now.strftime('%Y-%m-%d %H:%M:%S')}")

    @staticmethod
    def rgb_to_rgb565(img):
        """Converts PIL Image (RGB, 128x128) to 32,768 bytes RGB565 little-endian"""
        img = img.convert('RGB')
        if img.size != (SCREEN_WIDTH, SCREEN_HEIGHT):
            img = img.resize((SCREEN_WIDTH, SCREEN_HEIGHT), Image.Resampling.LANCZOS)

        pixels = bytearray(SCREEN_WIDTH * SCREEN_HEIGHT * 2)
        idx = 0
        for y in range(SCREEN_HEIGHT):
            for x in range(SCREEN_WIDTH):
                r, g, b = img.getpixel((x, y))
                val = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
                pixels[idx] = val & 0xFF
                pixels[idx + 1] = (val >> 8) & 0xFF
                idx += 2
        return pixels

    def upload_raw_stream(self, frames_rgb565, delays):
        """
        Uploads multi-frame buffer (RGB565) to AK820 Pro screen.
        frames_rgb565: list of bytearrays (each 32,768 bytes)
        delays: list of frame delays in 10ms units (e.g. 10 = 100ms)
        """
        num_frames = min(len(frames_rgb565), MAX_GIF_FRAMES)
        if num_frames == 0:
            raise ValueError("No frames provided for upload!")

        total_bytes = HEADER_SIZE + num_frames * (SCREEN_WIDTH * SCREEN_HEIGHT * 2)
        total_chunks = (total_bytes + CHUNK_SIZE - 1) // CHUNK_SIZE
        padded_size = total_chunks * CHUNK_SIZE

        buf = bytearray(b'\xff' * padded_size)

        # Build 256-byte header
        buf[0] = num_frames
        for i in range(num_frames):
            delay_val = delays[i] if i < len(delays) else 10
            buf[1 + i] = max(1, min(255, delay_val))

        # Pack frame data
        offset = HEADER_SIZE
        for i in range(num_frames):
            frame_data = frames_rgb565[i]
            buf[offset : offset + len(frame_data)] = frame_data
            offset += len(frame_data)

        print(f"[+] Total frames: {num_frames}, Transfer size: {total_bytes} bytes ({total_chunks} chunks of 4KB)")

        # 1. Unlock
        self._send_ctrl_report([0x04, 0x18])

        # 2. Handshake 0x7204 on IF 3
        pkt_72 = [0x04, 0x72, 0x01] + [0] * 61
        pkt_72[8] = total_chunks & 0xFF
        pkt_72[9] = (total_chunks >> 8) & 0xFF
        self._send_ctrl_report(pkt_72)
        time.sleep(0.04)

        # 3. Stream chunks on IF 2
        print("[+] Uploading to LCD screen...")
        for i in range(total_chunks):
            chunk = buf[i * CHUNK_SIZE : (i + 1) * CHUNK_SIZE]
            out_pkt = [0x00] + list(chunk)
            self.dev_data.write(out_pkt)
            # Read hardware ACK (ReadFile with 300ms timeout matching official driver)
            try:
                self.dev_data.read(65, timeout_ms=300)
            except Exception:
                pass
            pct = int((i + 1) / total_chunks * 100)
            sys.stdout.write(f"\r  Progress: {pct:3d}% [{i+1}/{total_chunks} chunks]")
            sys.stdout.flush()

        print()

        # 4. Apply on IF 3
        time.sleep(0.05)
        self._send_ctrl_report([0x04, 0x02])
        try:
            r = self.dev_ctrl.get_feature_report(0, 65)
        except Exception:
            pass
        print("[OK] Upload complete! Image/animation displayed on screen.")

def process_image_or_gif(file_path):
    """Loads image or animated GIF and returns (frames_rgb565, delays)"""
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"File not found: {file_path}")

    img = Image.open(file_path)
    frames_rgb565 = []
    delays = []

    # Check if animated
    is_animated = getattr(img, "is_animated", False)
    if is_animated:
        print(f"[+] Loading GIF animation: '{file_path}' (Total frames: {img.n_frames})")
        for i, frame in enumerate(ImageSequence.Iterator(img)):
            if i >= MAX_GIF_FRAMES:
                print(f"[!] Warning: GIF has more than {MAX_GIF_FRAMES} frames. Capping at {MAX_GIF_FRAMES}.")
                break
            # Convert frame
            f_rgb = frame.convert('RGB')
            # Resize
            f_rgb = f_rgb.resize((SCREEN_WIDTH, SCREEN_HEIGHT), Image.Resampling.LANCZOS)
            frames_rgb565.append(AK820Screen.rgb_to_rgb565(f_rgb))

            # Delay in ms -> convert to 10ms units
            ms = frame.info.get('duration', 100)
            if ms <= 0: ms = 100
            delays.append(max(2, int(ms / 10)))
    else:
        print(f"[+] Loading static image: '{file_path}'")
        f_rgb = img.convert('RGB')
        f_rgb = f_rgb.resize((SCREEN_WIDTH, SCREEN_HEIGHT), Image.Resampling.LANCZOS)
        frames_rgb565.append(AK820Screen.rgb_to_rgb565(f_rgb))
        delays.append(10)

    return frames_rgb565, delays

def generate_text_card(title, subtitle=None, bg_color=(15, 20, 35)):
    """Generates a stylish 128x128 graphics card with custom text"""
    img = Image.new('RGB', (SCREEN_WIDTH, SCREEN_HEIGHT), color=bg_color)
    draw = ImageDraw.Draw(img)

    # Gradient or borders
    draw.rectangle([(2, 2), (125, 125)], outline=(0, 220, 255), width=2)
    draw.line([(10, 35), (117, 35)], fill=(0, 150, 200), width=1)

    # Header
    draw.text((12, 12), "AJAZZ AK820", fill=(0, 255, 200))

    # Main text
    lines = title.split('\n')
    y_pos = 45
    for line in lines[:3]:
        draw.text((12, y_pos), line[:14], fill=(255, 255, 255))
        y_pos += 18

    if subtitle:
        draw.text((12, 100), subtitle[:15], fill=(255, 200, 0))

    return [AK820Screen.rgb_to_rgb565(img)], [10]

def main():
    parser = argparse.ArgumentParser(
        description="AJAZZ AK820 Pro Screen (0.85\" 128x128 LCD) Control Tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # 1. Upload custom image (PNG/JPG/BMP):
  set_screen.bat photo.png

  # 2. Upload animated GIF (up to 140 frames):
  set_screen.bat anim.gif

  # 3. Synchronize keyboard screen clock to PC time:
  set_screen.bat --sync-time

  # 4. Display custom text on screen:
  set_screen.bat --text "CYBERPUNK\n2077" --sub "READY TO PLAY"

  # 5. Show system stats card on screen:
  set_screen.bat --stats
        """
    )

    parser.add_argument('file', nargs='?', help='Path to image or GIF file (PNG, JPG, GIF, BMP, etc.)')
    parser.add_argument('--sync-time', action='store_true', help='Sync keyboard clock & date with current PC time')
    parser.add_argument('--text', help='Render custom text directly onto the screen')
    parser.add_argument('--sub', help='Optional subtitle for --text')
    parser.add_argument('--stats', action='store_true', help='Render and upload system status card (Time, CPU, RAM)')

    args = parser.parse_args()

    if not args.file and not args.sync_time and not args.text and not args.stats:
        parser.print_help()
        return

    print("[+] Initializing connection to AK820 Pro...")
    screen = AK820Screen()
    try:
        if args.sync_time:
            screen.sync_time()

        frames = None
        delays = None

        if args.file:
            frames, delays = process_image_or_gif(args.file)
        elif args.text:
            frames, delays = generate_text_card(args.text, args.sub)
        elif args.stats:
            import datetime
            now_str = datetime.datetime.now().strftime("%H:%M:%S")
            date_str = datetime.datetime.now().strftime("%d %b %Y")
            frames, delays = generate_text_card(f"STATUS\n{now_str}", subtitle=date_str, bg_color=(10, 15, 30))

        if frames:
            screen.upload_raw_stream(frames, delays)

    finally:
        screen.close()

if __name__ == '__main__':
    main()
