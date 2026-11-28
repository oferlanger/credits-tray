"""API keys and tokens, kept in Windows Credential Manager (per Windows user, encrypted by Windows).

Nothing secret is ever written to the config folder, the log or the repository. Each value is stored as a
generic credential named "CreditsTray/<service id>/<field key>". An environment variable named in the spec
(e.g. ELEVENLABS_API_KEY) is used as a fallback, so a key the user already keeps there needs no copy.
"""
from __future__ import annotations

import ctypes
import os
from ctypes import wintypes

PREFIX = "CreditsTray"
CRED_TYPE_GENERIC = 1
CRED_PERSIST_LOCAL_MACHINE = 2


class CREDENTIAL(ctypes.Structure):
    _fields_ = [
        ("Flags", wintypes.DWORD),
        ("Type", wintypes.DWORD),
        ("TargetName", wintypes.LPWSTR),
        ("Comment", wintypes.LPWSTR),
        ("LastWritten", wintypes.FILETIME),
        ("CredentialBlobSize", wintypes.DWORD),
        ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
        ("Persist", wintypes.DWORD),
        ("AttributeCount", wintypes.DWORD),
        ("Attributes", ctypes.c_void_p),
        ("TargetAlias", wintypes.LPWSTR),
        ("UserName", wintypes.LPWSTR),
    ]


_advapi = ctypes.WinDLL("advapi32", use_last_error=True)
_advapi.CredWriteW.argtypes = [ctypes.POINTER(CREDENTIAL), wintypes.DWORD]
_advapi.CredWriteW.restype = wintypes.BOOL
_advapi.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(ctypes.POINTER(CREDENTIAL))]
_advapi.CredReadW.restype = wintypes.BOOL
_advapi.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
_advapi.CredDeleteW.restype = wintypes.BOOL
_advapi.CredFree.argtypes = [ctypes.c_void_p]


def _target(service_id: str, key: str) -> str:
    return f"{PREFIX}/{service_id}/{key}"


def set_secret(service_id: str, key: str, value: str) -> None:
    blob = value.encode("utf-16-le")
    buf = (ctypes.c_ubyte * len(blob)).from_buffer_copy(blob)
    cred = CREDENTIAL()
    cred.Type = CRED_TYPE_GENERIC
    cred.TargetName = _target(service_id, key)
    cred.Comment = "Credits Tray: read-only balance check"
    cred.CredentialBlobSize = len(blob)
    cred.CredentialBlob = ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte))
    cred.Persist = CRED_PERSIST_LOCAL_MACHINE
    cred.UserName = key
    if not _advapi.CredWriteW(ctypes.byref(cred), 0):
        raise OSError(ctypes.get_last_error(), "Could not save to Windows Credential Manager")


def get_secret(service_id: str, key: str, env: str = "") -> str:
    ptr = ctypes.POINTER(CREDENTIAL)()
    if _advapi.CredReadW(_target(service_id, key), CRED_TYPE_GENERIC, 0, ctypes.byref(ptr)):
        try:
            c = ptr.contents
            return bytes(c.CredentialBlob[: c.CredentialBlobSize]).decode("utf-16-le")
        finally:
            _advapi.CredFree(ptr)
    return os.environ.get(env, "") if env else ""


def delete_secret(service_id: str, key: str) -> None:
    _advapi.CredDeleteW(_target(service_id, key), CRED_TYPE_GENERIC, 0)


def values_for(spec: dict) -> dict[str, str]:
    return {f["key"]: get_secret(spec["id"], f["key"], f.get("env", "")) for f in spec.get("fields", [])}


def missing_fields(spec: dict) -> list[dict]:
    vals = values_for(spec)
    return [f for f in spec.get("fields", []) if not vals.get(f["key"])]
