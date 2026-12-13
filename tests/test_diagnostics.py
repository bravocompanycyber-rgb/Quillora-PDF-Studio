from pathlib import Path

import core.diagnostics as diagnostics


def test_temp_cleanup_removes_only_app_owned_temp_contents(tmp_path, monkeypatch):
    temp = tmp_path / "quillora-temp"
    temp.mkdir()
    (temp / "stale.tmp").write_text("temporary")
    nested = temp / "job"
    nested.mkdir()
    (nested / "output.tmp").write_text("temporary")
    monkeypatch.setattr(diagnostics, "TEMP_DIR", temp)

    result = diagnostics.cleanup_application_temp()

    assert result["removed"] == 2
    assert result["failures"] == []
    assert list(temp.iterdir()) == []


def test_frozen_build_checks_only_bundled_resources(monkeypatch):
    monkeypatch.setattr(diagnostics.sys, "frozen", True, raising=False)
    monkeypatch.setattr(diagnostics.sys, "_MEIPASS", "/bundle", raising=False)
    assert diagnostics._required_application_files() == (
        "assets/logo.ico", "docs/FAQ.md",
        "vendor/tesseract/tesseract.exe",
        "vendor/ghostscript/bin/gswin64c.exe", "vendor/ghostscript/iccprofiles/default_rgb.icc",
        "vendor/libreoffice/program/soffice.exe",
        "vendor/java/bin/java.exe", "vendor/fynepdf-pdfa/fynepdf-pdfa.exe",
    )
    assert diagnostics._application_root() == Path("/bundle")


def test_source_build_checks_developer_entry_files(monkeypatch):
    monkeypatch.delattr(diagnostics.sys, "frozen", raising=False)
    assert diagnostics._required_application_files() == (
        "main.py", "requirements.txt", "start.bat", "assets/logo.ico"
    )



def test_bundled_verapdf_cli_is_discovered_in_nested_installation(tmp_path, monkeypatch):
    from core import bundled_tools
    root = tmp_path / "vendor"
    nested = root / "verapdf" / "app" / "bin"
    nested.mkdir(parents=True)
    launcher = nested / "verapdf.bat"
    launcher.write_text("@echo off")
    monkeypatch.setattr(bundled_tools, "VENDOR_DIR", root)
    assert Path(bundled_tools.bundled_verapdf_cli()) == launcher
