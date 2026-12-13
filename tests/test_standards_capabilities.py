import json
from pathlib import Path
from types import SimpleNamespace

import pymupdf as fitz

from core.standards import convert_to_pdfa, pdfa_conversion_capabilities


def _disable_system_pdf_tools(monkeypatch):
    monkeypatch.setattr("core.standards.bundled_executable", lambda *parts: None)
    monkeypatch.setattr("core.standards.shutil.which", lambda name: None)


def test_pdfa_capabilities_prefer_fynepdf(monkeypatch):
    monkeypatch.setattr("core.bundled_tools.bundled_fynepdf_cli", lambda: "fynepdf-pdfa.exe")
    _disable_system_pdf_tools(monkeypatch)
    result = pdfa_conversion_capabilities()
    assert result["converter"] == "FynePDF (MIT)"
    assert result["conversion_profiles"] == ["1b", "2b", "3b"]
    assert "4" in result["not_yet_convertible"]


def test_pdfa_capabilities_fall_back_to_ghostscript(monkeypatch):
    monkeypatch.setattr("core.bundled_tools.bundled_fynepdf_cli", lambda: None)
    monkeypatch.setattr("core.standards.bundled_executable", lambda *parts: "gswin64c.exe")
    monkeypatch.setattr("core.standards.shutil.which", lambda name: None)
    result = pdfa_conversion_capabilities()
    assert result["converter"] == "Ghostscript"
    assert result["conversion_profiles"] == ["1b", "2b", "3b"]


def test_pdfa_capabilities_report_missing_converter(monkeypatch):
    monkeypatch.setattr("core.bundled_tools.bundled_fynepdf_cli", lambda: None)
    _disable_system_pdf_tools(monkeypatch)
    result = pdfa_conversion_capabilities()
    assert result["converter_available"] is False
    assert result["conversion_profiles"] == []


def test_fynepdf_conversion_adapter_runs_without_icc(tmp_path, monkeypatch):
    source = tmp_path / "source.pdf"
    output = tmp_path / "converted.pdf"
    document = fitz.open()
    document.new_page()
    document.save(source)
    document.close()

    monkeypatch.setattr("core.bundled_tools.bundled_fynepdf_cli", lambda: "fynepdf-pdfa.exe")
    _disable_system_pdf_tools(monkeypatch)

    def fake_converter(command, **kwargs):
        Path(command[2]).write_bytes(b"%PDF-1.7 test output")
        return SimpleNamespace(
            returncode=0,
            stdout=json.dumps({"ok": True, "conforms": True, "problems": []}),
            stderr="",
        )

    monkeypatch.setattr("core.standards.subprocess.run", fake_converter)
    monkeypatch.setattr(
        "core.standards._validate_pdfa_output",
        lambda destination, profile, engine_conforms, engine_result=None: {
            "path": destination, "profile": profile,
            "conformant": engine_conforms, "engine_result": engine_result,
        },
    )
    result = convert_to_pdfa(source, output, None, "2b")
    assert result["conformant"] is True
    assert output.read_bytes().startswith(b"%PDF")
    assert result["engine_result"]["conforms"] is True


def test_fynepdf_conversion_rejects_unreadable_engine_report(tmp_path, monkeypatch):
    source = tmp_path / "source.pdf"
    document = fitz.open()
    document.new_page()
    document.save(source)
    document.close()
    monkeypatch.setattr("core.bundled_tools.bundled_fynepdf_cli", lambda: "fynepdf-pdfa.exe")
    monkeypatch.setattr(
        "core.standards.subprocess.run",
        lambda command, **kwargs: SimpleNamespace(returncode=0, stdout="not-json", stderr=""),
    )
    import pytest
    with pytest.raises(RuntimeError, match="unreadable conversion report"):
        convert_to_pdfa(source, tmp_path / "converted.pdf", None, "2b")


def test_pdfa_conversion_rejects_unsupported_profiles(tmp_path):
    import pytest
    source = tmp_path / "source.pdf"
    document = fitz.open()
    document.new_page()
    document.save(source)
    document.close()
    with pytest.raises(ValueError, match="Supported conversion targets"):
        convert_to_pdfa(source, tmp_path / "output.pdf", None, "4")
