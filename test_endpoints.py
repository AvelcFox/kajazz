import hid

devices = hid.enumerate()
for d in devices:
    vid = d['vendor_id']
    pid = d['product_id']
    prod = str(d.get('product_string', ''))
    if vid == 0x0c45 and pid == 0x8009:
        path = d['path']
        print(f"Testing path: {path}")
        print(f"  IF: {d.get('interface_number')}, UsagePage: {hex(d.get('usage_page', 0))}, Usage: {hex(d.get('usage', 0))}")
        try:
            h = hid.device()
            h.open_path(path)
            print("  Successfully opened!")
            
            # Try to get feature report
            try:
                feat = h.get_feature_report(0, 65)
                print(f"  get_feature_report(0, 65) success! len={len(feat)}: {bytes(feat[:16]).hex()}")
            except Exception as e:
                print(f"  get_feature_report failed: {e}")
                
            h.close()
        except Exception as e:
            print(f"  Failed to open: {e}")
        print("-" * 50)
