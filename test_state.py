import hid

dev = None
for d in hid.enumerate(0x0C45, 0x8009):
    if d.get('interface_number') == 3:
        dev = hid.device()
        dev.open_path(d['path'])
        break

if not dev:
    print('Device not found!')
    exit(1)

# Query status
r = dev.get_feature_report(0, 65)
print('Current report:', bytes(r).hex())

dev.close()
