import os

import core.bundled_tools as bundled
import pytesseract


def test_bundled_tool_configuration_sets_process_local_paths(tmp_path, monkeypatch):
    vendor = tmp_path / "vendor"
    files = [
        "tesseract/tesseract.exe",
        "tesseract/tessdata/eng.traineddata",
        "ghostscript/bin/gswin64c.exe",
        "ghostscript/lib/gs_init.ps",
        "ghostscript/Resource/Init/gs_init.ps",
        "libreoffice/program/soffice.exe",
        "libreoffice/URE/bin/uno.exe",
        "libreoffice/URE/lib/uno.dll",
        "java/bin/java.exe",
        "java/bin/server/jvm.dll",
        "verapdf/bin/verapdf.bat",
    ]
    for relative in files:
        path = vendor / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("test", encoding="utf-8")

    monkeypatch.setattr(bundled, "VENDOR_DIR", vendor)
    monkeypatch.setattr(pytesseract.pytesseract, "tesseract_cmd", pytesseract.pytesseract.tesseract_cmd)
    monkeypatch.setenv("PATH", "original-path")
    result = bundled.configure_bundled_tools()

    assert result["bundled"] is True
    assert result["tools"]["tesseract"] == str(vendor / "tesseract/tesseract.exe")
    assert result["tools"]["ghostscript"] == str(vendor / "ghostscript/bin/gswin64c.exe")
    assert result["tools"]["libreoffice"] == str(vendor / "libreoffice/program/soffice.exe")
    assert result["tools"]["java"] == str(vendor / "java/bin/java.exe")
    assert result["tools"]["verapdf"] == str(vendor / "verapdf/bin/verapdf.bat")
    assert str(vendor / "tesseract") in os.environ["PATH"]
    assert os.environ["TESSDATA_PREFIX"] == str(vendor / "tesseract/tessdata")
    assert os.environ["JAVA_HOME"] == str(vendor / "java")
    assert str(vendor / "ghostscript/lib") in os.environ["GS_LIB"]


def test_missing_vendor_folder_keeps_system_environment(monkeypatch, tmp_path):
    monkeypatch.setattr(bundled, "VENDOR_DIR", tmp_path / "missing")
    monkeypatch.setenv("PATH", "unchanged")
    assert bundled.configure_bundled_tools() == {"bundled": False, "tools": {}}
    assert os.environ["PATH"] == "unchanged"
