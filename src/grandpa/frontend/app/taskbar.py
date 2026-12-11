"""The taskbar button shows a moving progress bar while Grandpa thinks.

Windows does not animate taskbar icons, but its taskbar API
(``ITaskbarList3.SetProgressState``) can draw an indeterminate progress bar
on the app's button. Raw COM through ctypes: no extra package. Best effort
and Windows only; any failure just leaves the button as it is.
"""

from __future__ import annotations

import ctypes
import logging
import sys
import threading
import uuid
from typing import Any

logger = logging.getLogger(__name__)

TBPF_NOPROGRESS = 0x0
TBPF_INDETERMINATE = 0x1

_CLSID_TASKBARLIST = "{56FDF344-FD6D-11d0-958A-006097C9A090}"
_IID_ITASKBARLIST3 = "{EA1AFB91-9E28-4B86-90E9-9E9F8A5EEFAF}"
# vtable: IUnknown 0-2, ITaskbarList 3-7 (HrInit = 3), ITaskbarList2 8,
# ITaskbarList3 9 = SetProgressValue, 10 = SetProgressState.
_HRINIT, _SET_PROGRESS_STATE = 3, 10
_CLSCTX_INPROC_SERVER = 0x1

_local = threading.local()


class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_uint32),
        ("Data2", ctypes.c_uint16),
        ("Data3", ctypes.c_uint16),
        ("Data4", ctypes.c_ubyte * 8),
    ]

    @classmethod
    def parse(cls, text: str) -> _GUID:
        raw = uuid.UUID(text).bytes_le
        guid = cls()
        ctypes.memmove(ctypes.byref(guid), raw, 16)
        return guid


def _method(obj: ctypes.c_void_p, index: int, *argtypes: Any) -> Any:
    vtable = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    prototype = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *argtypes)
    return prototype(vtable[index])


def _taskbar() -> ctypes.c_void_p | None:
    """One ITaskbarList3 per thread (COM objects belong to their apartment)."""
    cached = getattr(_local, "taskbar", None)
    if cached is not None:
        return cached
    ole32 = ctypes.windll.ole32
    ole32.CoInitializeEx(None, 0x2)  # apartment threaded; S_FALSE if already done
    obj = ctypes.c_void_p()
    clsid, iid = _GUID.parse(_CLSID_TASKBARLIST), _GUID.parse(_IID_ITASKBARLIST3)
    hr = ole32.CoCreateInstance(
        ctypes.byref(clsid),
        None,
        _CLSCTX_INPROC_SERVER,
        ctypes.byref(iid),
        ctypes.byref(obj),
    )
    if hr != 0 or not obj.value:
        return None
    if _method(obj, _HRINIT)(obj) != 0:
        return None
    _local.taskbar = obj
    return obj


def set_busy(hwnd: int | None, busy: bool) -> bool:
    """Show (or clear) the moving progress bar on this window's taskbar button."""
    if sys.platform != "win32" or not hwnd:
        return False
    try:
        taskbar = _taskbar()
        if taskbar is None:
            return False
        state = TBPF_INDETERMINATE if busy else TBPF_NOPROGRESS
        hr = _method(taskbar, _SET_PROGRESS_STATE, ctypes.c_void_p, ctypes.c_int)(
            taskbar, ctypes.c_void_p(hwnd), state
        )
        return hr == 0
    except Exception:  # noqa: BLE001 - a cosmetic signal must never break the app
        logger.debug("taskbar progress failed", exc_info=True)
        return False


__all__ = ["set_busy"]
