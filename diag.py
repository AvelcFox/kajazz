import hid
import time
import datetime

print('=== AK820 PRO HARDWARE DIAGNOSTICS ===')

devs = hid.enumerate(0x0C45, 0x8009)
print(f'Detected {len(devs)} HID endpoints for VID 0x0C45 / PID 0x8009:')
for d in devs:
    p = d['path'].decode(errors='ignore') if isinstance(d['path'], bytes) else str(d['path'])
    print(f"  IF {d.get('interface_number')}: UP=0x{d.get('usage_page',0):04x} Usage=0x{d.get('usage',0):04x}")

ctrl_dev = None
data_dev = None
for d in devs:
    if d.get('interface_number') == 3:
        ctrl_dev = hid.device()
        ctrl_dev.open_path(d['path'])
    elif d.get('interface_number') == 2:
        data_dev = hid.device()
        data_dev.open_path(d['path'])

if not ctrl_dev:
    print('[FAIL] Interface 3 (Control) could not be opened!')
else:
    print('[OK] Interface 3 (Control) opened successfully.')

if not data_dev:
    print('[FAIL] Interface 2 (Screen Bulk) could not be opened!')
else:
    print('[OK] Interface 2 (Screen Bulk) opened successfully.')

if ctrl_dev:
    # 1. Unlock
    ctrl_dev.send_feature_report(b'\x00\x04\x18' + b'\x00'*62)
    time.sleep(0.02)
    r18 = ctrl_dev.get_feature_report(0, 65)
    print(f'1. Unlock (0x1804) -> ACK: {bytes(r18[:10]).hex()}')

    # 2. Query firmware / state
    ctrl_dev.send_feature_report(b'\x00\x04\x13\x00\x00\x00\x00\x00\x01' + b'\x00'*55)
    time.sleep(0.02)
    r13 = ctrl_dev.get_feature_report(0, 65)
    print(f'2. Light Query (0x1304) -> ACK: {bytes(r13[:10]).hex()}')

    # 3. RTC Sync (0x2804)
    ctrl_dev.send_feature_report(b'\x00\x04\x18' + b'\x00'*62)
    time.sleep(0.01)
    ctrl_dev.send_feature_report(b'\x00\x04\x28\x00\x00\x00\x00\x00\x01' + b'\x00'*55)
    time.sleep(0.01)
    now = datetime.datetime.now()
    pkt = bytearray(64)
    pkt[0] = 0
    pkt[1] = 1
    pkt[2] = 0x5A
    pkt[3] = now.year % 2000
    pkt[4] = now.month
    pkt[5] = now.day
    pkt[6] = now.hour
    pkt[7] = now.minute
    pkt[8] = now.second
    pkt[9] = (now.weekday() + 1) % 7
    pkt[14] = 0xAA
    pkt[15] = 0x55
    ctrl_dev.send_feature_report(b'\x00' + pkt)
    time.sleep(0.01)
    ctrl_dev.send_feature_report(b'\x00\x04\x02' + b'\x00'*62)
    time.sleep(0.02)
    r28 = ctrl_dev.get_feature_report(0, 65)
    print(f'3. Time Sync (0x2804) -> ACK: {bytes(r28[:10]).hex()}')

    ctrl_dev.close()

if data_dev:
    data_dev.close()

print('=== DIAGNOSTICS COMPLETE ===')
