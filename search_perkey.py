import pefile
import re

pe = pefile.PE('extracted/app/DeviceDriver.exe')
data = pe.get_memory_mapped_image()
image_base = pe.OPTIONAL_HEADER.ImageBase

queries = [
    rb'SELECT[^\x00]+FROM t_customrgb_data',
    rb'SELECT[^\x00]+FROM t_userlightrgb_data',
    rb'INSERT[^\x00]+INTO t_customrgb_data',
    rb'INSERT[^\x00]+INTO t_userlightrgb_data',
    rb'SELECT[^\x00]+FROM t_userlight_data',
    rb'SELECT[^\x00]+FROM t_customlight_data'
]

for q in queries:
    for m in re.finditer(q, data, re.IGNORECASE):
        va = image_base + m.start()
        sql = m.group(0).decode(errors='ignore')
        print(f"{hex(va)}: {sql}")
        b = va.to_bytes(4, 'little')
        p = 0
        while True:
            p = data.find(b, p)
            if p == -1: break
            print(f"   Ref at {hex(image_base + p)}")
            p += 4
