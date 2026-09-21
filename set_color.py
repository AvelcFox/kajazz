import sys
import argparse
import time
import hid

# Mode mappings
MODES = {
    'off': 0,
    'static': 1,
    'breathe': 2,
    'breathing': 2,
    'wave': 3,
    'spectrum': 3,
    'stars': 4,
    'starlight': 4,
    'glitter': 4,
    'rain': 5,
    'falling': 5,
    'color': 6,
    'colourful': 6,
    'ripple': 7,
    'ripples': 7,
    'reactive': 8,
    'single': 8,
    'laser': 9,
    'explode': 9,
    'neon': 10,
    'flow': 10,
    'rainbow': 11,      # Default factory mode
    'rainbow_wave': 11,
    'rotate': 12,
    'pulse': 13,
    'shuttle': 14,
}

COLORS = {
    'red': (255, 0, 0),
    'green': (0, 255, 0),
    'blue': (0, 0, 255),
    'white': (255, 255, 255),
    'yellow': (255, 255, 0),
    'cyan': (0, 255, 255),
    'magenta': (255, 0, 255),
    'purple': (128, 0, 128),
    'orange': (255, 128, 0),
    'pink': (255, 105, 180),
    'iceblue': (0, 180, 255),
    'rainbow': (0, 0, 0), # flag colorful
    'off': (0, 0, 0)
}

def parse_color(val):
    if not val:
        return (255, 0, 0)
    val_lower = val.lower().strip()
    if val_lower in COLORS:
        return COLORS[val_lower]
    if val_lower.startswith('#'):
        val_lower = val_lower[1:]
    if len(val_lower) == 6:
        try:
            return (int(val_lower[0:2], 16), int(val_lower[2:4], 16), int(val_lower[4:6], 16))
        except ValueError:
            pass
    if ',' in val:
        parts = val.split(',')
        if len(parts) == 3:
            try:
                return (int(parts[0]), int(parts[1]), int(parts[2]))
            except ValueError:
                pass
    return None

def find_ak820_control_device():
    for d in hid.enumerate():
        if d['vendor_id'] == 0x0c45 and d['product_id'] == 0x8009:
            if d.get('interface_number') == 3 or d.get('usage_page') == 0xff13 or b'MI_03' in d.get('path', b''):
                return d['path']
    return None

def send_packet(dev, payload, read_resp=True):
    buf = [0x00] + list(payload)
    if len(buf) < 65:
        buf += [0x00] * (65 - len(buf))
    dev.send_feature_report(buf[:65])
    time.sleep(0.015)
    resp = None
    if read_resp:
        try:
            resp = dev.get_feature_report(0, 65)
        except Exception:
            pass
    return resp

def apply_lighting(mode=1, r=255, g=0, b=0, brightness=5, speed=3, direction=0, colorful=0):
    path = find_ak820_control_device()
    if not path:
        print("[-] AJAZZ AK820 Pro control interface (IF 3) not found!")
        return False
        
    dev = hid.device()
    dev.open_path(path)
    
    # 1. Unlock (0x1804)
    send_packet(dev, [0x04, 0x18], read_resp=True)
    
    # 2. Lighting Preamble (0x1304, byte 8 = 1)
    pre = [0x04, 0x13] + [0] * 62
    pre[8] = 0x01
    send_packet(dev, pre, read_resp=True)
    
    # 3. Main Lighting Configuration Packet
    pkt = [0] * 64
    pkt[0] = mode                     # Mode (0..19)
    pkt[1] = r                        # Red
    pkt[2] = g                        # Green
    pkt[3] = b                        # Blue
    pkt[8] = colorful                 # 0 = Single color, 1..7 = Colorful/Rainbow
    pkt[9] = max(1, min(5, brightness)) # Brightness: 1..5 (5 = 100%)
    pkt[10] = max(1, min(5, speed))   # Speed: 1..5 (default 3)
    pkt[11] = 1 if direction else 0   # Direction: 0 or 1
    pkt[14] = 0xaa                    # Trailer 0x55aa
    pkt[15] = 0x55
    send_packet(dev, pkt, read_resp=False)
    
    # 4. Apply (0x0204)
    send_packet(dev, [0x04, 0x02], read_resp=True)
    
    # 5. Flash Save (0xf004)
    send_packet(dev, [0x04, 0xf0], read_resp=False)
    
    dev.close()
    return True

def main():
    parser = argparse.ArgumentParser(description="AJAZZ AK820 Pro RGB Lighting Controller")
    parser.add_argument('color', nargs='?', default='red', help="Color (red, green, blue, rainbow, #HEX, R,G,B)")
    parser.add_argument('--mode', '-m', default='static', help="Mode name or number (0..19, static, breathe, wave, neon, etc.)")
    parser.add_argument('--brightness', '-b', type=int, default=5, choices=range(1, 6), help="Brightness level: 1 to 5 (5 is 100%%, default 5)")
    parser.add_argument('--speed', '-s', type=int, default=3, choices=range(1, 6), help="Animation speed: 1 to 5 (default 3)")
    parser.add_argument('--direction', '-d', type=int, default=0, choices=[0, 1], help="Effect direction (0 or 1)")
    parser.add_argument('--list-modes', action='store_true', help="List all available animation modes")
    
    args = parser.parse_args()
    
    if args.list_modes:
        print("\n=== AJAZZ AK820 Pro - Lighting Modes ===")
        for name, num in sorted(MODES.items(), key=lambda x: (x[1], x[0])):
            print(f"  Mode {num:2d}: {name}")
        print("\nYou can also pass any mode number directly: --mode 0 to 19\n")
        return

    # Parse mode
    mode_str = str(args.mode).lower().strip()
    if mode_str.isdigit():
        mode_val = int(mode_str)
    elif mode_str in MODES:
        mode_val = MODES[mode_str]
    else:
        print(f"[-] Unknown mode '{args.mode}'. Use --list-modes to see supported names.")
        sys.exit(1)
        
    # Parse color
    is_rainbow = (args.color.lower().strip() == 'rainbow')
    rgb = parse_color(args.color)
    if not rgb and not is_rainbow:
        print(f"[-] Unknown color: {args.color}")
        sys.exit(1)
    
    colorful_flag = 1 if is_rainbow else 0
    r, g, b = rgb if rgb else (0, 0, 0)
    
    pct = args.brightness * 20
    print(f"[+] AK820 Pro Control:")
    print(f"    Mode:       {mode_val} ({args.mode})")
    print(f"    Color:      RGB({r}, {g}, {b}) {'[RAINBOW]' if colorful_flag else ''}")
    print(f"    Brightness: {args.brightness}/5 ({pct}%)")
    print(f"    Speed:      {args.speed}/5")
    print(f"    Direction:  {args.direction}")
    
    success = apply_lighting(
        mode=mode_val,
        r=r, g=g, b=b,
        brightness=args.brightness,
        speed=args.speed,
        direction=args.direction,
        colorful=colorful_flag
    )
    
    if success:
        print("[+] Lighting updated successfully!")
    else:
        print("[-] Failed to update lighting.")

if __name__ == '__main__':
    main()
