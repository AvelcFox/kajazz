# kajazz

Reverse engineering tools, Python scripts, and protocol documentation for the **AJAZZ AK820 Pro** keyboard.

## Highlights
- `AJAZZ_AK820_PRO_PROTOCOL_SPEC.md` — documented USB HID protocol specification.
- `set_color.py`, `set_per_key.py`, `set_screen.py`, `stream_screen.py` — RGB and LCD screen utilities (with `.bat` launchers).
- `diag.py`, `list_hid.py`, `check_hid.py`, `get_modes.py`, `dump_all_cmds.py` — HID diagnostics and probing scripts.

## Usage
```bash
pip install -r requirements.txt
python list_hid.py
```
