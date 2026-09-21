import pefile
from capstone import *

pe = pefile.PE('C:/Users/Avelc/Desktop/kajazz/extracted/app/DeviceDriver.exe')
image_base = pe.OPTIONAL_HEADER.ImageBase
sec = pe.sections[0]
data = sec.get_data()
va = image_base + sec.VirtualAddress

target = 0x44eed0
callers = []
for i in range(len(data) - 5):
    if data[i] == 0xe8:
        rel = int.from_bytes(data[i+1:i+5], 'little', signed=True)
        if va + i + 5 + rel == target:
            callers.append(va + i)

md = Cs(CS_ARCH_X86, CS_MODE_32)
print(f'Found {len(callers)} calls to 0x44eed0:')

for c in callers:
    # disassemble 40 bytes before the call
    rva = c - 0x30 - image_base
    chunk = pe.get_data(rva, 0x35)
    instructions = list(md.disasm(chunk, c - 0x30))
    print(f"\n--- Caller at 0x{c:08x} ---")
    for inst in instructions[-6:]:
        print(f"  0x{inst.address:08x}: {inst.mnemonic:8s} {inst.op_str}")
