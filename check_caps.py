import hid
import ctypes
from ctypes import wintypes

class HIDP_CAPS(ctypes.Structure):
    _fields_ = [
        ("Usage", wintypes.USHORT),
        ("UsagePage", wintypes.USHORT),
        ("InputReportByteLength", wintypes.USHORT),
        ("OutputReportByteLength", wintypes.USHORT),
        ("FeatureReportByteLength", wintypes.USHORT),
        ("Reserved", wintypes.USHORT * 17),
        ("NumberLinkCollectionNodes", wintypes.USHORT),
        ("NumberInputButtonCaps", wintypes.USHORT),
        ("NumberInputValueCaps", wintypes.USHORT),
        ("NumberInputDataIndices", wintypes.USHORT),
        ("NumberOutputButtonCaps", wintypes.USHORT),
        ("NumberOutputValueCaps", wintypes.USHORT),
        ("NumberOutputDataIndices", wintypes.USHORT),
        ("NumberFeatureButtonCaps", wintypes.USHORT),
        ("NumberFeatureValueCaps", wintypes.USHORT),
        ("NumberFeatureDataIndices", wintypes.USHORT),
    ]

hid_dll = ctypes.windll.hid
kernel32 = ctypes.windll.kernel32

for d in hid.enumerate():
    if d['vendor_id'] == 0x0c45 and d['product_id'] == 0x8009:
        path = d['path'].decode('utf-8')
        handle = kernel32.CreateFileW(
            path,
            0, # query
            3, # FILE_SHARE_READ | FILE_SHARE_WRITE
            None,
            3, # OPEN_EXISTING
            0,
            None
        )
        if handle != -1:
            preparsed = ctypes.c_void_p()
            if hid_dll.HidD_GetPreparsedData(handle, ctypes.byref(preparsed)):
                caps = HIDP_CAPS()
                if hid_dll.HidP_GetCaps(preparsed, ctypes.byref(caps)) == 0x110000:
                    print(f"IF: {d.get('interface_number')}, UsagePage: {hex(caps.UsagePage)}, Usage: {hex(caps.Usage)}")
                    print(f"  InputLen: {caps.InputReportByteLength}, OutputLen: {caps.OutputReportByteLength}, FeatureLen: {caps.FeatureReportByteLength}")
                    print(f"  Path: {path}")
                hid_dll.HidD_FreePreparsedData(preparsed)
            kernel32.CloseHandle(handle)
