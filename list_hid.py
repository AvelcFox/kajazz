import hid

print("Scanning HID devices...")
for d in hid.enumerate():
    vid = d['vendor_id']
    pid = d['product_id']
    prod = str(d.get('product_string', ''))
    mfg = str(d.get('manufacturer_string', ''))
    path = d.get('path', b'').decode('utf-8', errors='ignore')
    
    if vid == 0x0c45 or 'AK820' in prod or 'AJAZZ' in prod or 'AJAZZ' in mfg:
        print(f"VID: {hex(vid)}, PID: {hex(pid)}, IF: {d.get('interface_number')}, UsagePage: {hex(d.get('usage_page', 0))}, Usage: {hex(d.get('usage', 0))}")
        print(f"  Product: {prod}, Mfg: {mfg}")
        print(f"  Path: {path}")
        print("-" * 50)
