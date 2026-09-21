import pefile
import re

pe = pefile.PE("extracted/app/DeviceDriver.exe")
data = pe.get_memory_mapped_image()
image_base = pe.OPTIONAL_HEADER.ImageBase

for m in re.finditer(rb'SELECT[^\x00]+t_(?:userlight|custom)rgb_data[^\x00]*', data, re.IGNORECASE):
    va = image_base + m.start()
    sql = m.group(0).decode(errors="ignore")
    print(f"SQL at {hex(va)}: {sql}")
    va_b = va.to_bytes(4, "little")
    pos = 0
    while True:
        pos = data.find(va_b, pos)
        if pos == -1: break
        print(f"   Ref at {hex(image_base + pos)}")
        pos += 4
