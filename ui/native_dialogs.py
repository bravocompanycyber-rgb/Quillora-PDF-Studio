"""Force real Windows Explorer file dialogs (Quick Access, This PC, drives)."""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QWidget


def _start(start_dir: str | None) -> str:
    if start_dir and Path(start_dir).is_dir():
        return str(Path(start_dir))
    docs = Path.home() / "Documents"
    return str(docs if docs.is_dir() else Path.home())


def open_file(parent: QWidget | None, title: str, start_dir: str | None, name_filter: str) -> str:
    if sys.platform == "win32":
        path = _win_open_file(title, _start(start_dir), name_filter)
        if path is not None:
            return path
    path, _ = QFileDialog.getOpenFileName(parent, title, _start(start_dir), name_filter)
    return path or ""


def open_files(parent: QWidget | None, title: str, start_dir: str | None, name_filter: str) -> list[str]:
    if sys.platform == "win32":
        paths = _win_open_files(title, _start(start_dir), name_filter)
        if paths is not None:
            return paths
    paths, _ = QFileDialog.getOpenFileNames(parent, title, _start(start_dir), name_filter)
    return list(paths or [])


def save_file(parent: QWidget | None, title: str, start_dir: str | None, name_filter: str, default_name: str = "") -> str:
    start = _start(start_dir)
    if default_name:
        start = str(Path(start) / default_name)
    if sys.platform == "win32":
        path = _win_save_file(title, start, name_filter)
        if path is not None:
            return path
    path, _ = QFileDialog.getSaveFileName(parent, title, start, name_filter)
    return path or ""


def choose_folder(parent: QWidget | None, title: str, start_dir: str | None) -> str:
    path = QFileDialog.getExistingDirectory(parent, title, _start(start_dir))
    return path or ""


def _parse_filter(name_filter: str) -> str:
    parts = [p.strip() for p in name_filter.split(";;") if p.strip()]
    pairs = []
    for part in parts:
        if "(" in part and ")" in part:
            label = part
            pattern = part[part.rfind("(") + 1 : part.rfind(")")].strip()
        else:
            label, pattern = part, "*.*"
        pairs.extend([label, pattern])
    return "\0".join(pairs) + "\0\0"


def _win_open_file(title: str, start_dir: str, name_filter: str) -> str | None:
    try:
        import ctypes
        from ctypes import wintypes

        class OPENFILENAMEW(ctypes.Structure):
            _fields_ = [
                ("lStructSize", wintypes.DWORD), ("hwndOwner", wintypes.HWND),
                ("hInstance", wintypes.HINSTANCE), ("lpstrFilter", wintypes.LPCWSTR),
                ("lpstrCustomFilter", wintypes.LPWSTR), ("nMaxCustFilter", wintypes.DWORD),
                ("nFilterIndex", wintypes.DWORD), ("lpstrFile", wintypes.LPWSTR),
                ("nMaxFile", wintypes.DWORD), ("lpstrFileTitle", wintypes.LPWSTR),
                ("nMaxFileTitle", wintypes.DWORD), ("lpstrInitialDir", wintypes.LPCWSTR),
                ("lpstrTitle", wintypes.LPCWSTR), ("Flags", wintypes.DWORD),
                ("nFileOffset", wintypes.WORD), ("nFileExtension", wintypes.WORD),
                ("lpstrDefExt", wintypes.LPCWSTR), ("lCustData", wintypes.LPARAM),
                ("lpfnHook", wintypes.LPVOID), ("lpTemplateName", wintypes.LPCWSTR),
                ("pvReserved", wintypes.LPVOID), ("dwReserved", wintypes.DWORD),
                ("FlagsEx", wintypes.DWORD),
            ]

        OFN_EXPLORER = 0x00080000
        OFN_FILEMUSTEXIST = 0x00001000
        OFN_PATHMUSTEXIST = 0x00000800
        OFN_HIDEREADONLY = 0x00000004

        buf = ctypes.create_unicode_buffer(32768)
        ofn = OPENFILENAMEW()
        ofn.lStructSize = ctypes.sizeof(OPENFILENAMEW)
        ofn.lpstrFilter = _parse_filter(name_filter)
        ofn.nFilterIndex = 1
        ofn.lpstrFile = ctypes.cast(buf, wintypes.LPWSTR)
        ofn.nMaxFile = 32768
        ofn.lpstrInitialDir = start_dir
        ofn.lpstrTitle = title
        ofn.Flags = OFN_EXPLORER | OFN_FILEMUSTEXIST | OFN_PATHMUSTEXIST | OFN_HIDEREADONLY
        ok = ctypes.WinDLL("comdlg32", use_last_error=True).GetOpenFileNameW(ctypes.byref(ofn))
        return buf.value if ok else ""
    except Exception:
        return None


def _win_open_files(title: str, start_dir: str, name_filter: str) -> list[str] | None:
    try:
        import ctypes
        from ctypes import wintypes

        class OPENFILENAMEW(ctypes.Structure):
            _fields_ = [
                ("lStructSize", wintypes.DWORD), ("hwndOwner", wintypes.HWND),
                ("hInstance", wintypes.HINSTANCE), ("lpstrFilter", wintypes.LPCWSTR),
                ("lpstrCustomFilter", wintypes.LPWSTR), ("nMaxCustFilter", wintypes.DWORD),
                ("nFilterIndex", wintypes.DWORD), ("lpstrFile", wintypes.LPWSTR),
                ("nMaxFile", wintypes.DWORD), ("lpstrFileTitle", wintypes.LPWSTR),
                ("nMaxFileTitle", wintypes.DWORD), ("lpstrInitialDir", wintypes.LPCWSTR),
                ("lpstrTitle", wintypes.LPCWSTR), ("Flags", wintypes.DWORD),
                ("nFileOffset", wintypes.WORD), ("nFileExtension", wintypes.WORD),
                ("lpstrDefExt", wintypes.LPCWSTR), ("lCustData", wintypes.LPARAM),
                ("lpfnHook", wintypes.LPVOID), ("lpTemplateName", wintypes.LPCWSTR),
                ("pvReserved", wintypes.LPVOID), ("dwReserved", wintypes.DWORD),
                ("FlagsEx", wintypes.DWORD),
            ]

        OFN_EXPLORER = 0x00080000
        OFN_ALLOWMULTISELECT = 0x00000200
        OFN_FILEMUSTEXIST = 0x00001000
        OFN_PATHMUSTEXIST = 0x00000800
        OFN_HIDEREADONLY = 0x00000004

        buf = ctypes.create_unicode_buffer(64 * 1024)
        ofn = OPENFILENAMEW()
        ofn.lStructSize = ctypes.sizeof(OPENFILENAMEW)
        ofn.lpstrFilter = _parse_filter(name_filter)
        ofn.nFilterIndex = 1
        ofn.lpstrFile = ctypes.cast(buf, wintypes.LPWSTR)
        ofn.nMaxFile = 64 * 1024
        ofn.lpstrInitialDir = start_dir
        ofn.lpstrTitle = title
        ofn.Flags = OFN_EXPLORER | OFN_ALLOWMULTISELECT | OFN_FILEMUSTEXIST | OFN_PATHMUSTEXIST | OFN_HIDEREADONLY
        ok = ctypes.WinDLL("comdlg32", use_last_error=True).GetOpenFileNameW(ctypes.byref(ofn))
        if not ok:
            return []
        parts, current = [], []
        for ch in buf[: ofn.nMaxFile]:
            if ch == "\0":
                if current:
                    parts.append("".join(current))
                    current = []
                else:
                    break
            else:
                current.append(ch)
        if not parts:
            return []
        if len(parts) == 1:
            return parts
        folder = parts[0]
        return [str(Path(folder) / name) for name in parts[1:]]
    except Exception:
        return None


def _win_save_file(title: str, start: str, name_filter: str) -> str | None:
    try:
        import ctypes
        from ctypes import wintypes

        class OPENFILENAMEW(ctypes.Structure):
            _fields_ = [
                ("lStructSize", wintypes.DWORD), ("hwndOwner", wintypes.HWND),
                ("hInstance", wintypes.HINSTANCE), ("lpstrFilter", wintypes.LPCWSTR),
                ("lpstrCustomFilter", wintypes.LPWSTR), ("nMaxCustFilter", wintypes.DWORD),
                ("nFilterIndex", wintypes.DWORD), ("lpstrFile", wintypes.LPWSTR),
                ("nMaxFile", wintypes.DWORD), ("lpstrFileTitle", wintypes.LPWSTR),
                ("nMaxFileTitle", wintypes.DWORD), ("lpstrInitialDir", wintypes.LPCWSTR),
                ("lpstrTitle", wintypes.LPCWSTR), ("Flags", wintypes.DWORD),
                ("nFileOffset", wintypes.WORD), ("nFileExtension", wintypes.WORD),
                ("lpstrDefExt", wintypes.LPCWSTR), ("lCustData", wintypes.LPARAM),
                ("lpfnHook", wintypes.LPVOID), ("lpTemplateName", wintypes.LPCWSTR),
                ("pvReserved", wintypes.LPVOID), ("dwReserved", wintypes.DWORD),
                ("FlagsEx", wintypes.DWORD),
            ]

        OFN_EXPLORER = 0x00080000
        OFN_OVERWRITEPROMPT = 0x00000002
        OFN_PATHMUSTEXIST = 0x00000800
        OFN_HIDEREADONLY = 0x00000004

        initial = Path(start)
        directory = str(initial.parent if initial.suffix else initial) if start else str(Path.home())
        filename = initial.name if initial.suffix else ""
        buf = ctypes.create_unicode_buffer(filename, 32768)
        ofn = OPENFILENAMEW()
        ofn.lStructSize = ctypes.sizeof(OPENFILENAMEW)
        ofn.lpstrFilter = _parse_filter(name_filter)
        ofn.nFilterIndex = 1
        ofn.lpstrFile = ctypes.cast(buf, wintypes.LPWSTR)
        ofn.nMaxFile = 32768
        ofn.lpstrInitialDir = directory
        ofn.lpstrTitle = title
        ofn.lpstrDefExt = "pdf"
        ofn.Flags = OFN_EXPLORER | OFN_OVERWRITEPROMPT | OFN_PATHMUSTEXIST | OFN_HIDEREADONLY
        ok = ctypes.WinDLL("comdlg32", use_last_error=True).GetSaveFileNameW(ctypes.byref(ofn))
        return buf.value if ok else ""
    except Exception:
        return None
