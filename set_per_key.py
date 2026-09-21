#!/usr/bin/env python3
"""
AJAZZ AK820 Pro - Per-Key RGB Lighting Control & Real-Time Engine
Author: Reverse engineered for AJAZZ AK820 Pro (VID: 0x0C45, PID: 0x8009)
"""

import sys
import time
import argparse
import colorsys
import math
import hid

# VID/PID for AK820 Pro
VENDOR_ID = 0x0C45
PRODUCT_ID = 0x8009

# Complete mapping from key names/aliases to physical light_index (1..121)
# Derived from extracted layouts/rgb-keyboard.xml
KEY_LIGHT_MAP = {
    # Top row
    'esc': 1, 'escape': 1,
    'f1': 2, 'f2': 3, 'f3': 4, 'f4': 5,
    'f5': 6, 'f6': 7, 'f7': 8, 'f8': 9,
    'f9': 10, 'f10': 11, 'f11': 12, 'f12': 13,
    'delete': 119, 'del': 119,

    # Number row
    '`': 19, '~': 19, 'tilde': 19,
    '1': 20, '2': 21, '3': 22, '4': 23, '5': 24,
    '6': 25, '7': 26, '8': 27, '9': 28, '0': 29,
    '-': 30, '_': 30, 'minus': 30,
    '=': 31, '+': 31, 'equal': 31,
    'backspace': 103, 'bksp': 103,
    'home': 117,

    # Row 1 (QWERTY)
    'tab': 37,
    'q': 38, 'w': 39, 'e': 40, 'r': 41, 't': 42,
    'y': 43, 'u': 44, 'i': 45, 'o': 46, 'p': 47,
    '[': 48, '{': 48,
    ']': 49, '}': 49,
    '\\': 67, '|': 67, 'backslash': 67,
    'pageup': 118, 'pgup': 118,

    # Row 2 (Home row)
    'caps': 55, 'capslock': 55,
    'a': 56, 's': 57, 'd': 58, 'f': 59, 'g': 60,
    'h': 61, 'j': 62, 'k': 63, 'l': 64,
    ';': 65, ':': 65, 'semicolon': 65,
    "'": 66, '"': 66, 'quote': 66,
    'enter': 85, 'return': 85,
    'pagedown': 121, 'pgdn': 121,

    # Row 3 (ZXCV)
    'lshift': 73, 'shift_l': 73, 'shift': 73,
    'z': 74, 'x': 75, 'c': 76, 'v': 77, 'b': 78,
    'n': 79, 'm': 80,
    ',': 81, '<': 81, 'comma': 81,
    '.': 82, '>': 82, 'dot': 82,
    '/': 83, '?': 83, 'slash': 83,
    'rshift': 84, 'shift_r': 84,
    'up': 101, 'arrow_up': 101,

    # Bottom row
    'lctrl': 91, 'ctrl_l': 91, 'ctrl': 91,
    'lwin': 92, 'win_l': 92, 'win': 92, 'super': 92,
    'lalt': 93, 'alt_l': 93, 'alt': 93,
    'space': 94, 'spacebar': 94,
    'ralt': 95, 'alt_r': 95,
    'fn': 96,
    'rctrl': 98, 'ctrl_r': 98,
    'left': 99, 'arrow_left': 99,
    'down': 100, 'arrow_down': 100,
    'right': 102, 'arrow_right': 102,
}

# Group aliases for convenience
KEY_GROUPS = {
    'wasd': ['w', 'a', 's', 'd'],
    'arrows': ['up', 'down', 'left', 'right'],
    'f_keys': [f'f{i}' for i in range(1, 13)],
    'numbers': ['`'] + [str(i) for i in range(1, 10)] + ['0', '-', '='],
    'nav': ['delete', 'home', 'pageup', 'pagedown'],
    'mods': ['lctrl', 'rctrl', 'lshift', 'rshift', 'lalt', 'ralt', 'lwin', 'fn'],
    'all': list(set(KEY_LIGHT_MAP.keys())),
}

# Pre-defined color names
NAMED_COLORS = {
    'off': (0, 0, 0),
    'black': (0, 0, 0),
    'red': (255, 0, 0),
    'green': (0, 255, 0),
    'blue': (0, 0, 255),
    'yellow': (255, 220, 0),
    'cyan': (0, 255, 255),
    'magenta': (255, 0, 255),
    'purple': (140, 0, 255),
    'orange': (255, 100, 0),
    'pink': (255, 50, 150),
    'white': (255, 255, 255),
    'ice': (100, 200, 255),
    'lime': (120, 255, 0),
    'gold': (255, 180, 0),
}

def parse_color(c_str):
    c_str = c_str.strip().lower()
    if c_str in NAMED_COLORS:
        return NAMED_COLORS[c_str]
    c_str = c_str.lstrip('#')
    if len(c_str) == 6:
        try:
            return (int(c_str[0:2], 16), int(c_str[2:4], 16), int(c_str[4:6], 16))
        except ValueError:
            pass
    elif len(c_str) == 3:
        try:
            return (int(c_str[0]*2, 16), int(c_str[1]*2, 16), int(c_str[2]*2, 16))
        except ValueError:
            pass
    raise ValueError(f"Unknown color: {c_str}")

class AK820PerKey:
    def __init__(self):
        self.dev = None
        self._find_device()

    def _find_device(self):
        target_path = None
        for d in hid.enumerate():
            if d['vendor_id'] == VENDOR_ID and d['product_id'] == PRODUCT_ID:
                if d.get('interface_number') == 3 or d.get('usage_page') == 0xff13:
                    target_path = d['path']
                    break
        if not target_path:
            raise RuntimeError(
                "AJAZZ AK820 Pro keyboard not found! Make sure USB cable is connected (Interface 3 required)."
            )
        self.dev = hid.device()
        self.dev.open_path(target_path)

    def close(self):
        if self.dev:
            self.dev.close()
            self.dev = None

    def _send_report(self, payload):
        buf = [0x00] + list(payload)
        if len(buf) < 65:
            buf += [0x00] * (65 - len(buf))
        self.dev.send_feature_report(buf[:65])
        time.sleep(0.002)

    def set_custom_mode(self, brightness=5):
        """Put keyboard into User Custom Light mode (0x80)"""
        brightness = max(1, min(5, brightness))
        # 1. Unlock
        self._send_report([0x04, 0x18])
        # 2. Preamble
        p = [0x04, 0x13] + [0] * 62
        p[8] = 1
        self._send_report(p)
        # 3. Custom light mode configuration packet
        m = [0] * 64
        m[0] = 0x80         # Mode 0x80 = Custom User RGB
        m[9] = brightness   # 1..5 (5 = 100%)
        m[14] = 0xAA        # Trailer 0x55AA
        m[15] = 0x55
        self._send_report(m)
        # 4. Apply
        self._send_report([0x04, 0x02])

    def send_buffer(self, key_rgb_map, save_flash=False):
        """
        Sends 576 bytes per-key RGB matrix to keyboard using verified opcode 0x1104.
        key_rgb_map: dict of light_index (1..121) -> (R, G, B)
        """
        # 1. Unlock
        self._send_report([0x04, 0x18])
        
        # 2. Setup 0x1104 with byte 8 = 9 chunks (9 * 64 = 576 bytes)
        setup_pkt = [0x04, 0x11] + [0] * 62
        setup_pkt[8] = 9
        self._send_report(setup_pkt)

        # 3. Build 576 bytes payload
        buf = bytearray(576)
        # Trailer at end
        buf[574] = 0xAA
        buf[575] = 0x55

        # Populate all keys
        for idx in range(1, 122):
            r, g, b = key_rgb_map.get(idx, (0, 0, 0))
            offset = idx * 4
            buf[offset + 0] = idx
            buf[offset + 1] = r
            buf[offset + 2] = g
            buf[offset + 3] = b

        # Stream 9 feature reports of 64 bytes
        for i in range(9):
            chunk = buf[i * 64 : (i + 1) * 64]
            self._send_report(chunk)

        # 4. Apply to hardware in RAM
        self._send_report([0x04, 0x02])

        # Optional: Save to flash
        if save_flash:
            self._send_report([0x04, 0xF0])

def run_animation(effect, speed=1.0, brightness=5):
    print(f"\n[!] Starting real-time animation: '{effect}' (Speed: {speed}x, Brightness: {brightness}/5)")
    print("[i] Running in RAM-only mode (zero flash wear, perfectly safe). Press Ctrl+C to stop.\n")

    ctl = AK820PerKey()
    frame = 0
    t_start = time.time()
    # Initialize first frame and activate custom mode
    initial_map = {idx: (0, 0, 0) for idx in range(1, 122)}
    ctl.send_buffer(initial_map)
    ctl.set_custom_mode(brightness=brightness)
    try:
        while True:
            t = (time.time() - t_start) * speed
            key_map = {}

            if effect == 'rainbow':
                # Sweeping smooth rainbow wave across keyboard
                for name, idx in KEY_LIGHT_MAP.items():
                    hue = (t * 0.5 + idx * 0.02) % 1.0
                    r, g, b = [int(c * 255) for c in colorsys.hsv_to_rgb(hue, 1.0, 1.0)]
                    key_map[idx] = (r, g, b)

            elif effect == 'matrix':
                # Digital matrix rain effect
                for name, idx in KEY_LIGHT_MAP.items():
                    val = (math.sin(t * 3.0 + idx * 0.7) + 1.0) / 2.0
                    val = pow(val, 4) # Sharp drops
                    r = int(20 * val)
                    g = int(255 * val)
                    b = int(40 * val)
                    key_map[idx] = (r, g, b)

            elif effect == 'fire':
                # Warm flickering campfire effect
                for name, idx in KEY_LIGHT_MAP.items():
                    flicker = (math.sin(t * 5.0 + idx * 1.3) + math.cos(t * 3.7 + idx * 0.9) + 2.0) / 4.0
                    r = int(255 * flicker)
                    g = int((60 + 60 * math.sin(t * 2.0 + idx)) * flicker)
                    b = 0
                    key_map[idx] = (r, max(0, min(255, g)), b)

            elif effect == 'pulse':
                # Center pulse breathing (Space is center)
                pulse = (math.sin(t * 3.0) + 1.0) / 2.0
                for name, idx in KEY_LIGHT_MAP.items():
                    dist = abs(idx - 60) / 60.0
                    intensity = max(0.0, min(1.0, math.sin(t * 3.0 - dist * 2.5)))
                    r, g, b = [int(c * 255 * intensity) for c in (0.0, 0.8, 1.0)]
                    key_map[idx] = (r, g, b)

            elif effect == 'police':
                # Flashing emergency beacon (Left red, Right blue)
                phase = int(t * 6) % 2
                for name, idx in KEY_LIGHT_MAP.items():
                    # Esc/F-keys row 1..13, left side vs right side
                    if (idx % 20) < 10:
                        key_map[idx] = (255, 0, 0) if phase == 0 else (0, 0, 0)
                    else:
                        key_map[idx] = (0, 50, 255) if phase == 1 else (0, 0, 0)

            ctl.send_buffer(key_map, save_flash=False)
            frame += 1
            time.sleep(0.033) # Target ~30 FPS

    except KeyboardInterrupt:
        print(f"\n[+] Stopped after {frame} frames. Keyboard state retained in RAM.")
    finally:
        ctl.close()

def main():
    parser = argparse.ArgumentParser(
        description="AJAZZ AK820 Pro Per-Key RGB Lighting Tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # 1. Light up WASD Red, Arrows Blue, Space Green:
  set_per_key.bat wasd=red arrows=blue space=green

  # 2. Custom Hex colors on specific keys:
  set_per_key.bat esc=#FF0055 1=cyan 2=cyan 3=cyan enter=#00FF88

  # 3. Gamer preset with dark background for unassigned keys:
  set_per_key.bat wasd=red arrows=cyan 1=yellow 2=yellow 3=yellow 4=yellow --bg off

  # 4. Save custom per-key profile permanently into Flash:
  set_per_key.bat wasd=red arrows=blue --save

  # 5. Run real-time 30 FPS animations (Safe in RAM, zero flash wear):
  set_per_key.bat --animate rainbow
  set_per_key.bat --animate matrix --speed 1.5
  set_per_key.bat --animate fire
  set_per_key.bat --animate pulse
  set_per_key.bat --animate police
        """
    )

    parser.add_argument('assignments', nargs='*', help='Key assignments in format KEY=COLOR (e.g. wasd=red space=green)')
    parser.add_argument('--bg', '--background', default='off', help='Default background color for unassigned keys (default: off)')
    parser.add_argument('--brightness', type=int, default=5, choices=[1, 2, 3, 4, 5], help='Brightness level 1..5 (5 = 100%%)')
    parser.add_argument('--save', action='store_true', help='Persist profile to Flash memory (EEPROM)')
    parser.add_argument('--animate', choices=['rainbow', 'matrix', 'fire', 'pulse', 'police'], help='Run continuous real-time animation')
    parser.add_argument('--speed', type=float, default=1.0, help='Animation speed multiplier (default: 1.0)')
    parser.add_argument('--list-keys', action='store_true', help='List all supported key names and groups')

    args = parser.parse_args()

    if args.list_keys:
        print("\n=== AJAZZ AK820 Pro Supported Keys & Groups ===")
        print("\nPre-defined Groups:")
        for grp, keys in KEY_GROUPS.items():
            if grp != 'all':
                print(f"  {grp:10s} : {', '.join(keys)}")
        print("\nNamed Individual Keys:")
        sorted_keys = sorted(KEY_LIGHT_MAP.items(), key=lambda x: x[1])
        # group by light index
        unique = {}
        for k, idx in sorted_keys:
            unique.setdefault(idx, []).append(k)
        for idx in sorted(unique.keys()):
            print(f"  Index {idx:3d}: {' / '.join(unique[idx])}")
        return

    if args.animate:
        run_animation(args.animate, speed=args.speed, brightness=args.brightness)
        return

    if not args.assignments:
        parser.print_help()
        return

    # Build key assignments
    bg_rgb = parse_color(args.bg)
    key_rgb_map = {idx: bg_rgb for idx in range(1, 122)}

    for assign in args.assignments:
        if '=' not in assign:
            print(f"[!] Error: Invalid assignment '{assign}'. Format must be key=color (e.g. wasd=red)")
            sys.exit(1)
        k_spec, c_spec = assign.split('=', 1)
        k_spec = k_spec.strip().lower()
        color = parse_color(c_spec)

        # Check if group
        if k_spec in KEY_GROUPS:
            for k in KEY_GROUPS[k_spec]:
                idx = KEY_LIGHT_MAP.get(k)
                if idx:
                    key_rgb_map[idx] = color
        elif k_spec in KEY_LIGHT_MAP:
            key_rgb_map[KEY_LIGHT_MAP[k_spec]] = color
        else:
            print(f"[!] Warning: Unknown key '{k_spec}'. Run --list-keys to see valid names.")

    print(f"[+] Connecting to AJAZZ AK820 Pro...")
    ctl = AK820PerKey()
    try:
        print(f"[+] Applying per-key lighting (Brightness: {args.brightness}/5)...")
        ctl.send_buffer(key_rgb_map, save_flash=args.save)
        ctl.set_custom_mode(brightness=args.brightness)
        if args.save:
            ctl._send_report([0x04, 0xF0])
        status = "and permanently SAVED to Flash" if args.save else "in RAM (real-time mode, zero flash wear)"
        print(f"[OK] Per-key RGB colors applied successfully {status}!")
    finally:
        ctl.close()

if __name__ == '__main__':
    main()
