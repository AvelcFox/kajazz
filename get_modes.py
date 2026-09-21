import pefile
from capstone import *

pe = pefile.PE('extracted/app/DeviceDriver.exe')
cs = Cs(CS_ARCH_X86, CS_MODE_32)
data = pe.get_data(0x2b430, 0x2b7b0 - 0x2b430)

with open('extracted/app/language/1033.lan', 'r', encoding='utf-16le') as f:
    lan = dict(line.strip().split('=', 1) for line in f if '=' in line)

current_mode = 1
modes = {}
for ins in cs.disasm(data, 0x42b430):
    if 'mov dword ptr [ebp - 0x34]' in f'{ins.mnemonic} {ins.op_str}':
        try:
            current_mode = int(ins.op_str.split(',')[-1].strip(), 0)
        except: pass
    if 'push 0x56' in f'{ins.mnemonic} {ins.op_str}':
        try:
            va = int(ins.op_str.split(',')[-1].strip(), 0)
            rva = va - pe.OPTIONAL_HEADER.ImageBase
            s = pe.get_data(rva, 32).split(b'\0')[0].decode('gbk', errors='ignore')
            name = lan.get(s, s)
            modes[current_mode] = (s, name)
        except: pass

print("Found modes:")
for m in sorted(modes.keys()):
    sid, name = modes[m]
    print(f"Mode {m:2d}: [{sid}] {name}")
