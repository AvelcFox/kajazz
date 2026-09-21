import hid
import time

def find_ak820():
    for d in hid.enumerate():
        if d['vendor_id'] == 0x0c45 and d['product_id'] == 0x8009:
            if d.get('interface_number') == 3 or d.get('usage_page') == 0xff13 or b'MI_03' in d.get('path', b''):
                return d['path']
    return None

path = find_ak820()
print(f"Connecting to {path}...")
dev = hid.device()
dev.open_path(path)

def send_feature(payload):
    buf = [0x00] + list(payload)
    if len(buf) < 65:
        buf += [0] * (65 - len(buf))
    dev.send_feature_report(buf[:65])
    time.sleep(0.015)

# 1. Unlock
print("Sending Unlock (0x1804)...")
send_feature([0x04, 0x18])

# 2. Preamble
print("Sending Preamble (0x1304, byte 8 = 1)...")
pre = [0x04, 0x13] + [0] * 62
pre[8] = 0x01
send_feature(pre)

# 3. Static Red with 100% brightness (5/5)
print("Sending Static Red with Brightness=5 (100%), Speed=3...")
pkt = [0] * 64
pkt[0] = 1        # Mode 1: Static
pkt[1] = 255      # Red
pkt[2] = 0        # Green
pkt[3] = 0        # Blue
pkt[8] = 0        # colorful flag = 0 (single color)
pkt[9] = 5        # BRIGHTNESS = 5 (100%!)
pkt[10] = 3       # SPEED = 3
pkt[11] = 0       # DIRECTION = 0
pkt[14] = 0xaa    # Trailer 0x55aa
pkt[15] = 0x55
send_feature(pkt)

# 4. Apply
print("Sending Apply (0x0204)...")
send_feature([0x04, 0x02])

# 5. Save
print("Sending Save (0xf004)...")
send_feature([0x04, 0xf0])

dev.close()
print("Done! Brightness should now be 100% (5/5) without flicker.")
