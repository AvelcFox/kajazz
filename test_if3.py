import hid
import time

# Find IF: 3 or UsagePage 0xff13
target_path = None
for d in hid.enumerate():
    if d['vendor_id'] == 0x0c45 and d['product_id'] == 0x8009:
        if d.get('interface_number') == 3 or d.get('usage_page') == 0xff13:
            target_path = d['path']
            break

print(f"Target path: {target_path}")
if not target_path:
    print("Could not find interface 3 / usage_page 0xff13!")
    exit(1)

dev = hid.device()
dev.open_path(target_path)

def send_packet(payload, read_resp=True):
    # payload is 64 bytes
    # Report ID 0x00 + 64 bytes payload = 65 bytes
    buf = [0x00] + list(payload)
    if len(buf) < 65:
        buf += [0x00] * (65 - len(buf))
    buf = buf[:65]
    
    print(f"Sending ({len(buf)} bytes): {bytes(buf[:16]).hex()}...")
    res = dev.send_feature_report(buf)
    print(f"  send result: {res}")
    time.sleep(0.01)
    if read_resp:
        try:
            resp = dev.get_feature_report(0, 65)
            print(f"  response: {bytes(resp[:16]).hex()}...")
        except Exception as e:
            print(f"  response error: {e}")

# Let's test Unlock (0x1804): [0x04, 0x18]
print("\n--- 1. Unlock (0x1804) ---")
pkt = [0x04, 0x18] + [0] * 62
send_packet(pkt, read_resp=True)

# 2. Light Preamble (0x1304): [0x04, 0x13, ... offset 8 = 0x01]
print("\n--- 2. Light Preamble (0x1304) ---")
pkt = [0x04, 0x13] + [0] * 62
pkt[8] = 0x01
send_packet(pkt, read_resp=True)

# 3. Static Red (Mode 1, R=255, G=0, B=0, Brightness=4, Speed=3, trailer=0x55aa)
print("\n--- 3. Set Color (Mode 1, Red) ---")
pkt = [0] * 64
pkt[0] = 1       # Mode 1 (Static / Constant)
pkt[1] = 255     # R
pkt[2] = 0       # G
pkt[3] = 0       # B
pkt[8] = 4       # Brightness
pkt[9] = 3       # Speed
pkt[10] = 0      # Direction
pkt[14] = 0xaa   # Trailer 0x55aa
pkt[15] = 0x55
send_packet(pkt, read_resp=False)

# 4. Apply (0x0204)
print("\n--- 4. Apply (0x0204) ---")
pkt = [0x04, 0x02] + [0] * 62
send_packet(pkt, read_resp=True)

# 5. Save (0xf004)
print("\n--- 5. Save (0xf004) ---")
pkt = [0x04, 0xf0] + [0] * 62
send_packet(pkt, read_resp=False)

dev.close()
print("\nDone!")
