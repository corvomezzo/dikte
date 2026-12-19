"""Windows varsayılan kayıt aygıtını oku / değiştir (ctypes ile COM; alt süreç yok, milisaniyeler sürer).

Canlı mikrofon açılınca varsayılan mikrofon "CABLE Output" olur: Claude Code /voice gibi aygıt seçtirmeyen
uygulamalar varsayılanı dinler.
Komut satırı (VB-CABLE kurulumu varsayılan hoparlörü bozmasın diye): `python -m server.winaudio render-get|render-set <id>` IPolicyConfig belgelenmemiş ama Windows 7'den beri aynı (ses ayarlarının kullandığı).
"""

from __future__ import annotations

import ctypes
import winreg
from ctypes import POINTER, byref, c_void_p, c_wchar_p, HRESULT
from uuid import UUID

E_RENDER, E_CAPTURE = 0, 1
_CAPTURE_KEY = r"SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio\Capture"
_DESC = "{a45c254e-df1c-4efd-8020-67d146a850e0},2"   # PKEY_Device_DeviceDesc: "CABLE Output", "Line 1/2"...
_ole = ctypes.OleDLL("ole32")


class _GUID(ctypes.Structure):
    _fields_ = [("b", ctypes.c_byte * 16)]

    def __init__(self, s: str):
        super().__init__()
        ctypes.memmove(self.b, UUID(s).bytes_le, 16)


def _create(clsid: str, iid: str) -> c_void_p:
    p = c_void_p()
    _ole.CoCreateInstance(byref(_GUID(clsid)), None, 0x17, byref(_GUID(iid)), byref(p))
    return p


def _call(obj: c_void_p, index: int, *args, argtypes=()):
    fn = ctypes.cast(obj, POINTER(POINTER(c_void_p))).contents[index]
    return ctypes.WINFUNCTYPE(HRESULT, c_void_p, *argtypes)(fn)(obj, *args)


def _release(obj: c_void_p) -> None:
    fn = ctypes.cast(obj, POINTER(POINTER(c_void_p))).contents[2]
    ctypes.WINFUNCTYPE(ctypes.c_ulong, c_void_p)(fn)(obj)


def _com():
    # to_thread iş parçacıklarında COM açık olmayabilir; zaten açıksa S_FALSE / RPC_E_CHANGED_MODE önemsiz
    try:
        _ole.CoInitializeEx(None, 0)
    except OSError:
        pass


def default_capture() -> str:
    return default_endpoint(E_CAPTURE)


def default_render() -> str:
    return default_endpoint(E_RENDER)


def default_endpoint(flow: int) -> str:
    _com()
    en = _create("BCDE0395-E52F-467C-8E3D-C4579291692E", "A95664D2-9614-4F35-A746-DE8DB63617E6")
    dev, sid = c_void_p(), c_wchar_p()
    try:
        _call(en, 4, flow, 0, byref(dev), argtypes=(ctypes.c_int, ctypes.c_int, POINTER(c_void_p)))
        _call(dev, 5, byref(sid), argtypes=(POINTER(c_wchar_p),))
        out = sid.value
        _ole.CoTaskMemFree(sid)
        _release(dev)
        return out
    finally:
        _release(en)


def set_default(device_id: str) -> None:
    """Üç rolün üçü de (konsol, çoklu ortam, iletişim): Windows ses ayarlarında "varsayılan" seçmekle aynı."""
    _com()
    pc = _create("870af99c-171d-4f9e-af0d-e63df40c2bc9", "f8679f50-850a-41cf-9c72-430f290290c8")
    try:
        for role in range(3):
            _call(pc, 13, device_id, role, argtypes=(c_wchar_p, ctypes.c_int))
    finally:
        _release(pc)


def find_capture(name: str) -> str | None:
    """Adı tutan etkin kayıt aygıtının kimliği ({0.0.1.00000000}.{guid})."""
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _CAPTURE_KEY) as root:
        for i in range(winreg.QueryInfoKey(root)[0]):
            guid = winreg.EnumKey(root, i)
            try:
                with winreg.OpenKey(root, guid) as k:
                    if winreg.QueryValueEx(k, "DeviceState")[0] != 1:
                        continue
                with winreg.OpenKey(root, guid + r"\Properties") as p:
                    if name.lower() in str(winreg.QueryValueEx(p, _DESC)[0]).lower():
                        return "{0.0.1.00000000}." + guid
            except OSError:
                continue
    return None


if __name__ == "__main__":
    import sys
    if len(sys.argv) >= 2 and sys.argv[1] == "render-get":
        print(default_render())
    elif len(sys.argv) >= 3 and sys.argv[1] == "render-set":
        set_default(sys.argv[2])
    else:
        sys.exit("kullanım: python -m server.winaudio render-get | render-set <aygıt-kimliği>")
