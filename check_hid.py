import hid

for d in hid.enumerate():
    if d['vendor_id'] == 0x0c45:
        print(f"PID: 0x{d['product_id']:04x} | IF: {d.get('interface_number')} | UP: 0x{d.get('usage_page',0):04x} | U: 0x{d.get('usage',0):04x} | Path: {d['path']}")
